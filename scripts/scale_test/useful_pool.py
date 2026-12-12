"""Offline rotating TEST control. Run under installed Python -I.

A payment and funded local Job close while one neighboring pool lacks quorum
and all foreign proofs are withheld. A separate decision on each link refunds
another entitlement. Optional retained archives contain only public inputs.
Common custody, serial execution, no live, throughput or admission credit.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns

from cryptogenesis import codec, ledger, native_federation as fed, wallet
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification import federation_pool, federation_rehearsal as drill
from qualification.federation_history_feed import FederationHistoryFeed
from qualification.validation_transcendence import require
from sovereign_compute import native

if __package__:
    from .rehearsal_control import Control
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rehearsal_control import Control


def layout(pools, members, committee, epochs):
    """Stay inside the installed governed limits. Three is an offline shape only."""
    require(type(pools) is int and pools in (2, 3, 4) and 9 <= members <= 100
            and 4 <= epochs <= 160, "outside the disposable diagnostic envelope")
    if pools == 3:
        if __package__:
            from .pool_bench import Screen
        else:
            from pool_bench import Screen
        profile = Screen(pools, members, epochs=epochs, committee=committee)
    else:
        profile = schedule.Profile(pools, members=members, epochs=epochs, committee=committee)
    require(profile.founders + (epochs - 3) * committee >= members,
            "insufficient scheduled seats to cover the pool")
    return profile


def provision(root, public, lib, profile, slot):
    p = Control(root, lib, profile, slot)
    # Private signer material stays under root. Only public outputs are redirected.
    p.archive = public / f"public-{slot}"
    p.archive.mkdir(mode=0o700)
    for account in ("inspector", "arbiter"):
        p.keys[account] = wallet.new_keys(p.crypto, ledger.PQ_ONLY_ALGORITHMS)
        p.raw["accounts"][account] = dict(policy=ledger.make_policy(p.keys[account].values()), balance=30)
        p.raw["accounts"]["alice"]["balance"] -= 30
    p.raw["native_compute"] = dict(profile=native.PROFILE, base_fee=3, fuel_price=1)
    return p


def prepare(p, profile, slot, geneses):
    p.chain = c.StandardNativeLedger(geneses[slot], p.crypto)
    p.feed = p.archive / "verified-feed"
    wallet.write_json(p.archive / "genesis.json", geneses[slot])
    for i, genesis in enumerate(geneses):
        wallet.write_json(p.feed / f"genesis-{i}.json", genesis)
    p.index = FederationHistoryFeed(p.feed, p.chain, receipt_budget=6)
    p.plan, p.enrolled = c.preflight(p, p.policies, p.evidence, p.records, p.registry,
        profile.epochs, profile.first_draw, True, profile.committee,
        before_rotations=lambda parent: schedule.reservation(parent, p.keys))
    p.draw = wallet.read_json(p.archive / "rotation-preflight.json")
    require(schedule.check_draw(profile, slot, p.draw) == (profile.members, True), "invalid TEST schedule")
    p.last = p.draw["rotations"][-1]["height"]
    p.start = p.draw["rotations"][2]["height"] - 2


def short_certificate(p, queued):
    chain = p.chain
    body = chain.prepare_block([queued])
    require(queued["body"]["kind"] == "transfer" and chain.quorum == 4, "wrong pause")
    signatures = {}
    for role in sorted(chain._state["validators"])[:chain.quorum - 1]:
        signatures[role] = wallet.sign_message(p.crypto, p.keys[role], chain.finality_message(body))
        chain.validate_vote(body, dict(block_id=ledger.block_id(body), validator=role, signatures=signatures[role]))
    before = c.checkpoint(chain)
    try:
        chain.commit(dict(body=body, certificate=signatures))
    except ledger.LedgerError as error:
        require("4 distinct validator approvals" in str(error) and c.checkpoint(chain) == before,
                "unexpected subquorum result")
        return dict(parent=before, proposal=ledger.block_id(body), valid_votes=len(signatures), quorum=chain.quorum)
    raise ledger.LedgerError("progressed below quorum")


def refusal(p, tx, reason):
    before = c.checkpoint(p.chain)
    outcome = p.submit(tx)
    require(not outcome["accepted"] and reason in outcome["reason"] and c.checkpoint(p.chain) == before,
            f"unexpected negative control result: {outcome}")


def command(p, actor, phase, data):
    body = p.chain.transaction("compute", actor, dict(action=phase, input=data))
    return ledger.envelope(body, wallet.sign_message(p.crypto, p.keys[actor], ledger.tx_message(body)))


def work(p, index, peers, registry):
    """One local Job pays for checking an actual handoff payment against its seal."""
    start, cpu = monotonic_ns(), process_time_ns()
    number = p.draw["rotations"][0]["height"] + 1
    job = dict(job=f"verify-payment-{index}")
    spec = dict(**job, spec=codec.digest("verify-certified-transfer-v1", [p.chain.chain_id, number, "alice", "bob", 13]))
    terms = dict(**spec, worker="bob", reviewer="inspector", arbiter="arbiter", amount=15, expires=p.chain.height + 12)
    funding = command(p, "alice", "job_commission", terms)
    if index == 0:
        # Like busy_192, retain all eligible operators for measurement. Commit
        # to the exact first post-rotation action before collecting its seal.
        p.plan.tips.append(ledger.block_id(p.chain.prepare_block([funding])))
    start_balance = p.chain._state["accounts"]["bob"]["balance"]
    p.collect(funding, "fund transfer verification")
    locked = fed.reconcile([q.chain for q in peers], registry)
    require(locked["application_escrow"] == 15 and locked["in_transit"] == 20 * len(peers), "escrow drift")
    refusal(p, command(p, "bob", "job_settle", job), "not eligible")
    directory = p.archive / "seals" / f"{number:08d}"
    anchor = wallet.read_json(directory / "manifest.json")["anchor"]
    block = c.proof_components.load(directory, "seal", anchor)["seal"]["native_block"]
    body = block["body"]
    tx, = body["transactions"]
    require(body["height"] == number and ledger.block_id(body) == p.plan.tips[number]
            and body["chain_id"] == p.chain.chain_id and tx["body"]["kind"] == "transfer"
            and tx["body"]["actor"] == "alice" and tx["body"]["payload"]["to"] == "bob"
            and tx["body"]["payload"]["amount"] == 13, "delivery differs from paid task")
    delivery = dict(**spec, evidence=codec.digest("certified-payment-evidence-v1", block))
    review = dict(**delivery, verdict=codec.digest("payment-check-v1", [delivery, p.plan.tips[number]]))
    for actor, action, data in (
        ("bob", "job_submit", delivery), ("inspector", "job_review", dict(**review, approve=True)),
        ("alice", "job_accept", review), ("bob", "job_settle", job)
    ):
        p.collect(command(p, actor, action, data), action)
    row = p.chain._state["compute"]["jobs"][job["job"]]
    require(row["status"] == "settled" and row["escrow"] == 0 and row["verdict"] == review["verdict"]
            and p.chain._state["accounts"]["bob"]["balance"] == start_balance + 15 - 6, "bad payment")
    refusal(p, command(p, "bob", "job_settle", job), "already resolved")
    return dict(**review, amount=15, fees=15, height=p.chain.height, locked=locked,
                cpu_ns=process_time_ns()-cpu, elapsed_ns=monotonic_ns()-start)


def finish_local(p, profile, peers, registry, jobs):
    while p.chain.height < p.last:
        p.collect(p.plan.intent(p.chain), "local work under isolation")
    require(p.duties == profile.count and p.votes == set(p.roles) and p.index.position == 0,
            "missing duties or foreign proofs during isolation")
    results = [work(p, i, peers, registry) for i in range(jobs)]
    retire = drill.prepare_exit(p, p.policies, p.evidence)
    # prepare_exit reads its original parent back. Replay the archived exit
    # on a separate ledger instead of inspecting the collector's stale parent.
    verifier = p.chain.fork(reuse_proposal=False)

    def certify(item):
        p.tls.check_intent(p.chain, item)
        p.collect(item, "paid exit")
        path = p.archive / "seals" / f"{p.chain.height:08d}"
        seal = c.proof_components.load(path, "seal", c.proof_components.anchor(verifier))["seal"]
        verifier.commit(seal["native_block"])
        require(c.checkpoint(verifier) == c.checkpoint(p.chain), "exit readback differs")

    exited = retire(verifier, p.enrolled, certify)
    role = exited["role"]
    reward = p.chain._state["accounts"][c.payee(role)]["balance"]
    require(role in p.votes and reward > 0 and drill.permanently_exited(p.chain, role)
            and p.tls.endpoints[role].pin not in p.tls.allowed_at(p.chain), "exit not fenced")
    return dict(jobs=results, duties=p.duties, performers=len(p.votes), included=len(p.included),
                duty_sha256=p.cut.hexdigest(), exit_role=role, exit_reward=reward, exit_height=p.chain.height)


def claim_for(source):
    reserve = source.actions["domain_reserve"]
    return dict(entitlement=fed.entitlement(reserve["body"]["transactions"][0]["body"], 0),
                output=0, receipt=fed.receipt(source.chain, reserve))


def reconnect(peers):
    """Relay only missing causal prefixes. Refuse substituted references and a wrong output."""
    for i, p in enumerate(peers):
        source = peers[i-1]
        claim = claim_for(source)
        for origin in (source, p):
            p.relay(origin, 1, origin.actions["domain_reserve"]["body"]["height"])
        for field, value in (("source", i), ("chain_id", p.chain.chain_id),
                             ("checkpoint", p.chain.tip), ("action", p.chain.tip)):
            altered = dict(claim, receipt={**claim["receipt"], field: value})
            reason = "wrong source domain" if field == "source" else "differs from the certified source"
            refusal(p, schedule.sign(p.chain, p.keys, "domain_claim", altered), reason)
        refusal(p, schedule.sign(p.chain, p.keys, "domain_claim", dict(claim, output=1)), "different entitlement")
        federation_pool.decide(p, source.actions["domain_reserve"], None, True)
    for i, p in enumerate(peers):
        other = peers[(i+1) % len(peers)]
        start = p.index.history._sources[fed.slot(other.chain)].height + 1
        decisions = [other.actions["domain_claim"], other.actions["domain_cancel"]]
        p.relay(other, start, decisions[-1]["body"]["height"])
        # A claim is never a cancellation, even with a valid proof.
        wrong = dict(entitlement=claim_for(p)["entitlement"], receipt=fed.receipt(other.chain, decisions[0]))
        refusal(p, schedule.sign(p.chain, p.keys, "domain_refund", wrong), "differs from the certified source")
        federation_pool.decide(p, p.actions["domain_reserve"], decisions, False)
        require(sorted(p.refused) == ["domain_cancel", "domain_claim", "domain_refund", "domain_settle"],
                "missing duplicate refusal")


def terminal(chains, registry, jobs):
    n = len(chains)
    result = fed.reconcile(chains, registry)
    require(result["supply"] == result["spendable"] == c.SUPPLY*n
            and result["application_escrow"] == result["in_transit"] == 0
            and result["entitlements"] == dict(claimed=0, cancelled=0, pending=0, settled=n, refunded=n),
            "unresolved TEST obligations")
    for chain in chains:
        state = chain._state
        rows = state["compute"]["jobs"]
        balances = {k: v["balance"] for k, v in state["accounts"].items()}
        require(len(rows) == jobs and all(r["status"] == "settled" and r["amount"] == 15 and r["escrow"] == 0
                                          for r in rows.values()), "missing funded Job")
        # 4 handoff transfers (13+17+11+7), 60 each. Job sponsor pays 15 + 6,
        # worker receives 15 less 6, inspector pays 3, per Job. Symmetric ring.
        require(balances["alice"] == c.SUPPLY - 60 - 48 - 240 - jobs*21
                and balances["bob"] == 48 + jobs*9 and balances["inspector"] == 30 - jobs*3
                and balances["arbiter"] == 30 and balances["fees"] == 0
                and sum(v for k, v in balances.items() if k.startswith("payee-")) == 240 + jobs*15,
                "owner, fee or payout mismatch")
    return result


def run(root, public, library, profile, jobs=1):
    require(type(jobs) is int and 1 <= jobs <= 8, "invalid number of Jobs")
    start, cpu = monotonic_ns(), process_time_ns()
    public.mkdir(mode=0o700)
    peers = [provision(root, public, library, profile, i) for i in range(profile.pools)]
    count = schedule.unique_members(schedule.membership(p.roles, p.policies, p.records, p.evidence) for p in peers)
    require(count == profile.members * profile.pools, "incomplete members")
    registry, geneses = fed.partition([p.raw for p in peers], rotating=True)
    for i, p in enumerate(peers):
        prepare(p, profile, i, geneses)
        while p.chain.height < p.draw["rotations"][0]["height"]:
            p.collect(p.plan.intent(p.chain), "enroll and reserve")
    stopped = peers[0]
    queued = stopped.plan.intent(stopped.chain)
    fault = short_certificate(stopped, queued)
    for i, p in enumerate(peers):
        tx = schedule.sign(p.chain, p.keys, "domain_claim", claim_for(peers[i-1]))
        refusal(p, tx, "awaits its verified source checkpoint")
    rows = [None] * len(peers)
    for i in range(1, len(peers)):
        rows[i] = finish_local(peers[i], profile, peers, registry, jobs)
    require(c.checkpoint(stopped.chain) == fault["parent"] and all(p.index.position == 0 for p in peers),
            "halted pool progressed or proof crossed the isolation boundary")
    fault["held_until"] = [c.checkpoint(p.chain) for p in peers[1:]]
    stopped.collect(queued, "resume identical proposal")
    require(stopped.chain.tip == fault["proposal"], "recovery changed the queued payment")
    rows[0] = finish_local(stopped, profile, peers, registry, jobs)
    isolated = fed.reconcile([p.chain for p in peers], registry)
    require(isolated["in_transit"] == 20*len(peers) and isolated["entitlements"]["pending"] == 2*len(peers)
            and isolated["application_escrow"] == 0, "missing pending claims")
    before, cpu_before = monotonic_ns(), process_time_ns()
    reconnect(peers)
    reconnect_cost = dict(elapsed_ns=monotonic_ns()-before, cpu_ns=process_time_ns()-cpu_before)
    result = terminal([p.chain for p in peers], registry, jobs)
    recovered = []
    for p, row in zip(peers, rows, strict=True):
        pin, checkpoint = drill.inventory(p.archive), c.checkpoint(p.chain)
        then = monotonic_ns()
        observer = drill.restore(p.archive, pin, checkpoint)
        require(observer.state == p.chain.state, "keyless recovery diverged")
        recovered.append(observer)
        row.update(pin=pin, checkpoint=checkpoint, duplicate_refusals=p.refused, feed_bytes=p.feed_bytes,
                   restore_ns=monotonic_ns()-then, public_block_bytes=p.public_bytes)
    require(terminal(recovered, registry, jobs) == result, "unreconciled keyless replay")
    return dict(scope="Single-process signed TEST control, simulated partition, no site or capacity credit",
                live_duties=0, operators_started=0, sites_authenticated=0, stage_pass=False, launch_authorized=False,
                profile=schedule.asdict(profile), registry=registry, pools=rows, fault=fault, isolated=isolated,
                terminal=result, reconnect=reconnect_cost, local_jobs=jobs*len(peers), cross_settlements=len(peers),
                cross_refunds=len(peers), altered_proofs_refused=6*len(peers),
                elapsed_ns=monotonic_ns()-start, cpu_ns=process_time_ns()-cpu,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                provider_sha256=sha256(library.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--retain-public", type=Path)
    parser.add_argument("--pools", type=int, default=2)
    parser.add_argument("--members", type=int, default=9)
    parser.add_argument("--committee", type=int, default=5)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--jobs-per-pool", type=int, default=1)
    args = parser.parse_args()
    spec = layout(args.pools, args.members, args.committee, args.epochs)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        report = run(root, args.retain_public or root / "public", args.libcrypto, spec, args.jobs_per_pool)
        print(json.dumps(report, sort_keys=True, indent=2))
