"""Offline-only signed TEST microbenchmark, #184. Never starts or admits operators."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import sysconfig
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns, sleep
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis import ledger, native_federation as fed, wallet
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification import federation_pool, federation_rehearsal as drill
from qualification.validation_transcendence import require

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rehearsal_control import Control

BASE = "dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1"
WHEEL = "c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9"
PROVIDER = "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"
CONTROL = "4b54338e0d9bdd324f67ef939816c5cb45b6f8a7b477c8444aba0cada71a9ce9"
SEEDS = ("joint184-v1-A", "joint184-v1-B", "joint184-v1-C")
SIZES = (32, 49, 64, 80, 100)
SINGLES = [(1, m) for m in (*SIZES, 48, 96)]
GROUPS = [(4, 49), (3, 64), (2, 100), (4, 48), (2, 96)]
SIGNED = SINGLES + GROUPS + [(2, 49), (8, 49)]
SECOND = 10**9
FLOOR = 256 << 20


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(obj):
    return sha256(encode(obj)).hexdigest()


def verify_install(wheel, lib):
    require(digest(wheel) == WHEEL and digest(lib) == PROVIDER and
            digest(HERE / "rehearsal_control.py") == CONTROL, "unmatched wheel, provider or control")
    root = Path(sysconfig.get_path("purelib")).resolve()
    require(sys.flags.isolated and Path(c.__file__).resolve().is_relative_to(root), "use installed Python -I")
    with ZipFile(wheel) as package:
        files = [p for p in package.namelist() if ".dist-info/" not in p and not p.endswith("/")]
        require(len(files) == len(set(files)) == 922 and
                all((root/p).read_bytes() == package.read(p) for p in files), "installed byte drift")


@dataclass(frozen=True)
class Screen:
    """Separate shape so non-ladder counts cannot enter live admission."""
    pools: int
    members: int
    epochs: int = 24
    founders: int = 4
    first_draw: int = 5
    committee: int = 5

    def __post_init__(self):
        require(type(self.pools) is type(self.members) is int and self.pools > 0 and self.members >= 9
                and (self.founders, self.first_draw, self.committee) == (4, 5, 5)
                and self.epochs in (24, 160), "unsupported diagnostic shape")
        c.configured_duty_size(self.members, self.committee, self.epochs)

    count = schedule.Profile.count
    roles = schedule.Profile.roles


def entropy(seed, slot, epoch):
    return pin([seed, "draw", slot, epoch])


def workload(pools, seed):
    # The fixed per-link pattern balances debits. Input times never depend on completions.
    windows = [("local", 4, 0, 1)]
    if pools > 1:
        windows += [("mostly_local", 8, 2, 1), ("mixed", 8, 4, 1), ("heavy", 8, 6, 1)]
    windows += [(f"sweep_{rate}", 4 if pools > 1 else 2, 2 if pools > 1 else 0, rate)
                for rate in (0.5, 2, 4)]
    counters = [0, 0]
    for name, n, crosses, rate in windows:
        jobs = []
        for i in sorted(range(n), key=lambda k: pin([seed, name, k])):
            cross = int(i < crosses)
            jobs.append(["cross" if cross else "local", counters[cross] % pools])
            counters[cross] += 1
        yield dict(name=name, period_ns=int(SECOND/rate), jobs=jobs)


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return process_time_ns() + round(SECOND * (usage.ru_utime + usage.ru_stime))


def sizes(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def progress(*items):
    print(*items, file=sys.stderr, flush=True)


def preflight(peer, slot, spec, genesis, seed):
    peer.chain = c.StandardNativeLedger(genesis, peer.crypto)
    wallet.write_json(peer.archive / "genesis.json", genesis)
    draws = [entropy(seed, slot, e) for e in range(1, spec.epochs+1)]
    # Only public disposable election entropy. Never seed key generation or signatures.
    with patch.object(c, "token_hex", side_effect=draws) as draw:
        peer.plan, _ = c.preflight(
            peer, peer.policies, peer.evidence, peer.records, peer.registry,
            spec.epochs, spec.first_draw, True, spec.committee,
            before_rotations=(lambda parent: schedule.reservation(parent, peer.keys)) if spec.pools > 1 else None,
            after_rotations=drill.prepare_exit(peer, peer.policies, peer.evidence))
        require(draw.call_args_list == [((32,), {})] * spec.epochs, "unexpected entropy calls")
    path = peer.archive / "rotation-preflight.json"
    peer.draw = wallet.read_json(path)
    require(schedule.check_draw(spec, slot, peer.draw) == (spec.members, True), "incomplete plan")
    peer.last = peer.draw["rotations"][-1]["height"]
    peer.start = peer.draw["rotations"][2]["height"] - 2
    require(peer.last-peer.start == 2*(spec.epochs-2), "wrong duty interval")
    return digest(path)


class Relay:
    """One in-process, causal history verifier. Count serialized bytes, never call them WAN."""
    def __init__(self, peers, geneses, replay=False):
        self.peers, self.order, self.wire = peers, [], 0
        self.history = None
        if len(peers) > 1:
            receiver = c.StandardNativeLedger(geneses[0]) if replay else peers[0].chain
            self.history = RotatingFederationHistory(receiver, receipt_budget=1024)
            for p, genesis in zip(peers, geneses, strict=True):
                self.history.add_source(genesis)
                if not replay:
                    self.history.bind(p.chain)

    def update(self, slot, height):
        if self.history is None:
            return
        peer = self.peers[slot]
        path = peer.archive / "seals" / f"{height:08d}"
        anchor = c.proof_components.anchor(self.history._sources[slot])
        block = c.proof_components.load(path, "seal", anchor)["seal"]["native_block"]
        self.wire += len(encode({"slot": slot, "block": block}))+1
        self.history.append(slot, block)
        self.order.append([slot, height])


def check_totals(peers, registry, settled):
    if len(peers) == 1:
        units = sum(a["balance"] for a in peers[0].chain._state["accounts"].values())
        require(units == c.SUPPLY, "single-chain imbalance")
        return dict(supply=units, spendable=units)
    total = fed.reconcile([p.chain for p in peers], registry)
    require(total["supply"] == total["spendable"] == len(peers)*c.SUPPLY and
            total["in_transit"] == total["application_escrow"] == 0 and
            total["entitlements"] == dict(settled=settled, refunded=len(peers), pending=0, claimed=0, cancelled=0),
            "incorrect count or terminal supply")
    return total


def lifecycle(peers, spec, registry, relay):
    for slot, p in enumerate(peers):
        while p.chain.height < p.last:
            p.collect(p.plan.intent(p.chain), "isolated native TEST")
        require(p.duties == spec.count and p.votes == set(p.roles), "missing signed duties")
        progress("duty", slot, p.last, p.duties, len(p.votes))
    result = {}
    if spec.pools > 1:
        result = fed.reconcile([p.chain for p in peers], registry)
        require(result["in_transit"] == 20*spec.pools and result["entitlements"]["pending"] == 2*spec.pools
                and not relay.order, "unverified outage")
        for i, p in enumerate(peers):
            source = peers[i-1]
            reserve = source.actions["domain_reserve"]
            body = reserve["body"]["transactions"][0]["body"]
            require(fed._outputs(body) == schedule.outputs((i-1) % spec.pools, spec.pools), "wrong amounts")
            payload = dict(output=0, entitlement=fed.entitlement(body, 0), receipt=fed.receipt(source.chain, reserve))
            refusal = p.submit(schedule.sign(p.chain, p.keys, "domain_claim", payload))
            require(not refusal["accepted"] and "awaits its verified source checkpoint" in refusal["reason"],
                    "premature settlement")
    for i, p in enumerate(peers):
        p.collect(p.plan.intent(p.chain), "paid departure")
        role = p.draw["exit"]["role"]
        require(drill.permanently_exited(p.chain, role) and p.tls.endpoints[role].pin not in p.tls.allowed_at(p.chain)
                and p.chain._state["accounts"][c.payee(role)]["balance"] > 0, "unfenced exit")
        for h in range(1, p.chain.height+1):
            relay.update(i, h)
    if spec.pools > 1:
        for i, p in enumerate(peers):
            federation_pool.decide(p, peers[i-1].actions["domain_reserve"], None, True)
            for h in (p.last+2, p.last+3):
                relay.update(i, h)
        for i, p in enumerate(peers):
            dest = peers[(i+1) % spec.pools]
            federation_pool.decide(p, p.actions["domain_reserve"],
                                   [dest.actions["domain_claim"], dest.actions["domain_cancel"]], False)
            require(len(set(p.refused)) == 4, "missing duplicate refusal")
            for h in (p.last+4, p.last+5):
                relay.update(i, h)
    return result, check_totals(peers, registry, spec.pools)


def serve(peers, relay, kind, source):
    finality = []
    def commit(i, tx):
        p = peers[i]
        t = monotonic_ns()
        p.collect(tx, "load")
        finality.append(monotonic_ns()-t)
        relay.update(i, p.chain.height)
        return p.actions.get(tx["body"]["kind"])

    p = peers[source]
    if kind == "local":
        before = p.chain._state["accounts"]["bob"]["balance"]
        commit(source, c.payment(p.chain, p.keys, 1))
        require(p.chain._state["accounts"]["bob"]["balance"] == before+1, "unpaid")
    else:
        target = (source+1) % len(peers)
        q = peers[target]
        payload = fed.reservation_payload([dict(to=target, recipient="alice", amount=1)])
        block = commit(source, schedule.sign(p.chain, p.keys, "domain_reserve", payload))
        eid = fed.entitlement(block["body"]["transactions"][0]["body"], 0)
        claim = dict(output=0, entitlement=eid, receipt=fed.receipt(p.chain, block))
        decision = commit(target, schedule.sign(q.chain, q.keys, "domain_claim", claim))
        close = dict(entitlement=eid, receipt=fed.receipt(q.chain, decision))
        commit(source, schedule.sign(p.chain, p.keys, "domain_settle", close))
        require(p.chain._state[fed.FIELD]["outgoing"][eid]["status"] == "settled" and
                q.chain._state[fed.FIELD]["incoming"][eid]["status"] == "claimed", "incomplete payment")
    return finality


def window(plan, peers, relay):
    samples = []
    start_cpu, start = cpu(), monotonic_ns()
    duration = len(plan["jobs"])*plan["period_ns"]
    for i, (kind, slot) in enumerate(plan["jobs"]):
        due = i*plan["period_ns"]
        sleep(max(0, (start+due-monotonic_ns()) / SECOND))
        begin, cost, wire = monotonic_ns()-start, cpu(), relay.wire
        blocks = serve(peers, relay, kind, slot)
        samples.append(dict(begin_ns=begin, end_ns=monotonic_ns()-start, cpu_ns=cpu()-cost,
                            relay_bytes=relay.wire-wire, finality_ns=blocks))
    sleep(max(0, (start+duration-monotonic_ns()) / SECOND))
    return dict(name=plan["name"], samples=samples, wall_ns=monotonic_ns()-start, cpu_ns=cpu()-start_cpu)


def standalone(profile, slot, private, library):
    """Single-chain qualification has its own coverage domain, never enroll a phantom second pool."""
    require(profile.pools == 1 and slot == 0, "not a standalone diagnostic")
    roles = profile.roles(slot)
    tls = c.lab_transport(private / "transport", c.reserve(roles))
    crypto = c.ComponentCrypto(library)
    data = c.fixture(crypto, tls, roles[:profile.founders], incremental_payees=True,
                     committee_size=profile.committee, eligibility_rules=c.election.SINGLE_POOL_COVERAGE)
    return tls, crypto, data


def run(root, lib, plan):
    spec = Screen(**plan["shape"])
    start, start_cpu = monotonic_ns(), cpu()
    if spec.pools == 1:
        with patch.object(schedule, "fixture", standalone):
            peers = [Control(root, lib, spec, 0)]
    else:
        peers = [Control(root, lib, spec, i) for i in range(spec.pools)]
    require(schedule.unique_members(schedule.membership(p.roles, p.policies, p.records, p.evidence)
                                     for p in peers) == spec.pools*spec.members, "fixture identity collision")
    geneses = [p.raw for p in peers]
    registry = None
    if spec.pools > 1:
        registry, geneses = fed.partition(geneses, rotating=True)
    draws = []
    for slot, peer in enumerate(peers):
        draws.append(preflight(peer, slot, spec, geneses[slot], plan["seed"]))
        progress("plan", slot, draws[-1])
    relay = Relay(peers, geneses)
    isolated, opening = lifecycle(peers, spec, registry, relay)
    before = sizes(root)
    outputs, count = [], spec.pools
    for w in plan["workloads"]:
        outputs.append(window(w, peers, relay))
        count += sum(j[0] == "cross" for j in w["jobs"])
        terminal = check_totals(peers, registry, count)
        progress(w["name"], outputs[-1]["wall_ns"]/SECOND)
    after = sizes(root)
    # Reconstruct from genesis, public component archives and causal order, using fresh verifiers.
    recovered_at = monotonic_ns()
    new = Relay(peers, geneses, replay=True)
    for slot, height in relay.order:
        new.update(slot, height)
    proofs = []
    for i, p in enumerate(peers):
        expected = c.checkpoint(p.chain)
        if spec.pools == 1:
            recovered = c.readback(p.archive, expected)
        else:
            recovered = new.history._sources[i]
        require(c.checkpoint(recovered) == expected and p.chain.state == recovered.state, "replay drift")
        proofs.append(dict(checkpoint=expected, duties=p.duties, voters=len(p.votes), included=len(p.included),
                           votes_sha256=p.cut.hexdigest(), exit=p.draw["exit"]["role"], refused=p.refused))
    recovery_ns = monotonic_ns()-recovered_at
    archive = sha256()
    for p in peers:
        for path in sorted(p.archive.rglob("*")):
            if path.is_file():
                archive.update(encode([path.relative_to(root).as_posix(), digest(path)]))
    archive.update(encode(relay.order))
    return dict(draws=draws, isolated=isolated, opening=opening, terminal=terminal, windows=outputs,
                proofs=proofs, public_inventory_sha256=archive.hexdigest(), recovery_ns=recovery_ns,
                workspace_bytes=after, load_growth_bytes=after-before, campaign_cpu_ns=cpu()-start_cpu,
                campaign_ns=monotonic_ns()-start, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("pools", type=int)
    parser.add_argument("members", type=int)
    parser.add_argument("--seed", choices=SEEDS, default=SEEDS[0])
    args = parser.parse_args()
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    verify_install(args.wheel, lib)
    affinity = list(os.sched_getaffinity(0))
    require(len(affinity) == 1 and (args.pools, args.members) in SIGNED, "one pinned CPU and declared case required")
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    shape = Screen(args.pools, args.members)
    plan = dict(scope="single-admin offline TEST", seed=args.seed, shape=vars(shape),
                base=BASE, wheel=WHEEL, libcrypto=PROVIDER, harness=digest(__file__), cpu=affinity,
                workloads=list(workload(shape.pools, args.seed)), operator_starts=0, live_credit=0, rankable=False)
    args.out.mkdir(mode=0o700, parents=True)
    (args.out/"plan.json").write_bytes(encode(plan))
    progress("pin", pin(plan))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        require(shutil.disk_usage(root).free > FLOOR, "temporary space")
        result = run(root, lib, plan)
        (args.out/"receipt.json").write_bytes(encode(dict(plan_sha256=pin(plan), **result)))


if __name__ == "__main__":
    main()
