"""Signed, in-process TEST regression. Zero operators, live results or authority.

This exercises the actual proposal, payment, handoff, exit, component seals,
rotating receipts, causal feed and keyless backup paths. No site is imitated.
"""
from argparse import ArgumentParser
import json
import resource
import sys
from concurrent.futures import ThreadPoolExecutor
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, process_time
from types import SimpleNamespace

from cryptogenesis import codec, ledger, native_federation as fed, wallet
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification import federation_pool as pool, federation_rehearsal as drill
from qualification.federation_history_feed import FederationHistoryFeed
from qualification.federation_window import verify_votes
from qualification.validation_transcendence import require
from qualification.wallet_journey import SealingFixture


class Control:
    def __init__(self, path, library, profile, slot):
        private = path / f"private-{slot}"
        self.archive = path / f"public-{slot}"
        self.archive.mkdir()
        self.roles = profile.roles(slot)
        self.founding = self.roles[:profile.founders]
        self.private = private
        transport, self.crypto, data = schedule.fixture(profile, slot, private, library)
        self.tls = c.CommitteeTestTransport(transport.endpoints, transport.allowed_clients)
        self.raw, self.keys, self.policies, self.evidence, self.records, self.registry = data
        self.proof_cache = self.capture_duties = True
        self.position = 0
        self.feed_bytes = self.public_bytes = 0
        self.cut = sha256(b"disposable-TEST-control-v1\x00")
        self.actions, self.refused = {}, []
        self.votes, self.included, self.duties = set(), set(), 0

    def bind(self, profile, geneses, slot):
        self.chain = c.StandardNativeLedger(geneses[slot], self.crypto)
        self.feed = self.archive / "verified-feed"
        wallet.write_json(self.archive / "genesis.json", geneses[slot])
        for i, genesis in enumerate(geneses):
            wallet.write_json(self.feed / f"genesis-{i}.json", genesis)
        self.index = FederationHistoryFeed(self.feed, self.chain, receipt_budget=6)
        self.plan, _ = c.preflight(self, self.policies, self.evidence, self.records, self.registry,
            profile.epochs, profile.first_draw, True, profile.committee,
            before_rotations=lambda parent: schedule.reservation(parent, self.keys),
            after_rotations=drill.prepare_exit(self, self.policies, self.evidence))
        self.draw = wallet.read_json(self.archive / "rotation-preflight.json")
        require(schedule.check_draw(profile, slot, self.draw) == (profile.members, True), "bad fixture draw")
        self.last = self.draw["rotations"][-1]["height"]
        self.start = self.draw["rotations"][2]["height"]-2

    def collect(self, item, label):
        parent = self.chain
        if parent.height % 25 == 0:
            require(shutil.disk_usage(self.archive).free > 268435456, "insufficient temporary disk")
        voters = sorted(parent._state["validators"])
        signed = SealingFixture(parent, tuple(voters), self.keys)
        signed.include(item)
        seal = signed.seals[0]
        block = seal["native_block"]
        height = parent.height+1
        self.public_bytes += len(codec.canonical(block))+1
        if height == self.draw["rotations"][0]["height"]+1:
            short = dict(list(block["certificate"].items())[:-1])
            before = c.checkpoint(parent)
            try:
                parent.commit(dict(block, certificate=short))
            except ledger.LedgerError:
                require(c.checkpoint(parent) == before, "short quorum changed history")
            else:
                raise ValueError("accepted subquorum certificate")
        if self.start < height <= self.last:
            remaining = {r: wallet.sign_message(self.crypto, self.keys[r], parent.finality_message(block["body"]))
                         for r in voters if r not in block["certificate"]}
            row = dict(height=height, parent=parent.tip, proposal=ledger.block_id(block["body"]),
                       scheduled=voters, included=sorted(block["certificate"]), performed_outbox=remaining,
                       without_matching_application_duty=[])
            votes, included = verify_votes(parent, seal, row)
            self.cut.update(sha256(codec.canonical(row)).digest())
            self.votes.update(votes)
            self.included.update(included)
            self.duties += len(votes)
        prepared = c.proof_components.prepare({"source": "peer-sync", "seal": seal}, "seal",
                                              c.proof_components.anchor(parent))
        c.proof_components.publish(self.archive / "seals" / f"{height:08d}", prepared)
        self.chain = signed.ledger
        if height <= self.last+1:
            self.plan.check(self.chain)
        if item["body"]["kind"].startswith("domain_"):
            self.actions[item["body"]["kind"]] = block

    def submit(self, tx):
        try:
            self.chain.prepare_block([tx])
        except ledger.LedgerError as error:
            return dict(accepted=False, reason=str(error))
        return dict(accepted=True)

    def record_refusal(self, label, reason):
        self.refused.append(label)

    def relay(self, other, first, last):
        slot = fed.slot(other.chain)
        for height in range(first, last+1):
            directory = other.archive / "seals" / f"{height:08d}"
            anchor = c.proof_components.anchor(self.index.history._sources[slot])
            block = c.proof_components.load(directory, "seal", anchor)["seal"]["native_block"]
            self.position += 1
            wallet.write_json(self.feed / f"{self.position:012d}.json", dict(slot=slot, block=block))
            self.feed_bytes += (self.feed / f"{self.position:012d}.json").stat().st_size
            require(self.index.refresh() == self.position and not self.index.blocked, "causal feed blocked")


def exchange(root, peers, profile, registry):
    """Exercise the actual schedule barriers before signing any controlled block."""
    if profile.members != 49:
        return None
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_site_exchange import check
    from rehearsal import contract
    source, tree = c.source_identity()
    path = root / "forecast"
    rows = []
    for slot, p in enumerate(peers):
        dest = path / f"domain-{slot}"
        wallet.write_json(dest / "unbound.json", p.raw)
        wallet.write_json(dest / "members.json", schedule.membership(p.roles, p.policies, p.records, p.evidence))
        shutil.copyfile(p.archive / "rotation-preflight.json", dest / "rotation-preflight.json")
        rows.append(dict(slot=slot, chain_id=p.chain.chain_id, registry=registry, epochs=profile.epochs,
                         scheduled=profile.members, planned_duties=profile.count, second_disjoint=True,
                         members_sha256=sha256((dest / "members.json").read_bytes()).hexdigest(),
                         schedule_sha256=sha256((dest / "rotation-preflight.json").read_bytes()).hexdigest()))
    wallet.write_json(path / "forecast.json", dict(profile=schedule.asdict(profile), preflight_pass=True,
                      live_performers=0, launch_authorized=False, pools=rows))
    pin = sha256((path/"forecast.json").read_bytes()).hexdigest()
    result = check(path, source, tree, pin)
    result["contract"] = contract(profile)
    result["fixture_routing"] = [schedule.outputs(i, 2) for i in range(2)]
    print("PREDECLARED " + json.dumps(result, sort_keys=True), file=sys.stderr, flush=True)
    return result


def run(root, library, profile):
    started, cpu = monotonic(), process_time()
    peers = [Control(root, library, profile, i) for i in range(2)]
    identities = schedule.unique_members(schedule.membership(p.roles, p.policies, p.records, p.evidence)
                                         for p in peers)
    require(identities == 2 * profile.members, "incomplete identities")
    registry, geneses = fed.partition([p.raw for p in peers], rotating=True)
    def schedule_pool(i):
        peers[i].bind(profile, geneses, i)

    def sign_fixture(p):
        while p.chain.height < p.last:
            p.collect(p.plan.intent(p.chain), "projected intent")
            if p.chain.height in (90, 96, 199, 299, 415):
                print("offline", fed.slot(p.chain), "height", p.chain.height, file=sys.stderr, flush=True)
        require(p.duties == profile.count and p.votes == set(p.roles), "incomplete control duties")

    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(schedule_pool, range(2)))
        locked = exchange(root, peers, profile, registry)
        list(workers.map(sign_fixture, peers))
    isolated = fed.reconcile([p.chain for p in peers], registry)
    require(isolated["in_transit"] == 40 and isolated["entitlements"]["pending"] == 4, "claims not pending")
    for p, other in zip(peers, reversed(peers)):
        reserve = other.actions["domain_reserve"]
        payload = dict(entitlement=fed.entitlement(reserve["body"]["transactions"][0]["body"], 0),
                       output=0, receipt=fed.receipt(other.chain, reserve))
        refusal = p.submit(schedule.sign(p.chain, p.keys, "domain_claim", payload))
        require(not refusal["accepted"] and "awaits its verified source checkpoint" in refusal["reason"],
                "missing foreign proof did not hold")
        p.collect(p.plan.intent(p.chain), "retirement")
        role = p.draw["exit"]["role"]
        require(drill.permanently_exited(p.chain, role) and
                p.tls.endpoints[role].pin not in p.tls.allowed_at(p.chain), "retired credentials unfenced")
    for p, other in zip(peers, reversed(peers)):
        for origin in peers:
            p.relay(origin, 1, origin.last+1)
        pool.decide(p, other.actions["domain_reserve"], None, True)
    backups = []
    for p, other in zip(peers, reversed(peers)):
        p.relay(other, other.last+2, other.last+3)
        pool.decide(p, p.actions["domain_reserve"],
                    [other.actions["domain_claim"], other.actions["domain_cancel"]], False)
        require(len(set(p.refused)) == 4, "duplicate control failed")
        backup = drill.backup_and_restore(p.archive, c.checkpoint(p.chain))
        backups.append(backup)
        print("verified offline restore", fed.slot(p.chain), backup["backup_sha256"], file=sys.stderr, flush=True)
    terminal = fed.reconcile([p.chain for p in peers], registry)
    require(terminal["supply"] == terminal["spendable"] == 2000
            and terminal["application_escrow"] == terminal["in_transit"] == 0
            and terminal["entitlements"] == dict(claimed=0, cancelled=0, pending=0, settled=2, refunded=2),
            "incorrect terminal supply or decision")
    return dict(scope="Offline signed TEST control, one process, no site or live credit",
                profile=schedule.asdict(profile), exchange=locked, isolated=isolated, terminal=terminal, backups=backups,
                fixture_scheduled=[len(set().union(*(d["outgoing"] for d in p.draw["rotations"][2:]))) for p in peers],
                live_scheduled=0, live_performers=0, live_included=0, live_duties=0, sites_authenticated=0,
                fixture_members=identities, fixture_performers=[len(p.votes) for p in peers],
                duty_transcript_sha256=[p.cut.hexdigest() for p in peers],
                public_block_bytes=[p.public_bytes for p in peers], feed_bytes=[p.feed_bytes for p in peers],
                scheduled_exit_height=[p.draw["exit"]["height"] for p in peers],
                schedule_sha256=[sha256((p.archive/"rotation-preflight.json").read_bytes()).hexdigest()
                                 for p in peers],
                cpu_ms=round(1000*(process_time()-cpu)), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                fixture_duties=[p.duties for p in peers], fixture_included=[len(p.included) for p in peers],
                duplicate_refusals=[p.refused for p in peers], elapsed_ms=c.elapsed_ms(started),
                operators_started=0, stage_pass=False, launch_authorized=False)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--libcrypto", type=Path, required=True)
    cli.add_argument("--full", action="store_true", help="2 x 49 offline only, full 160-epoch profile")
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        profile = schedule.Profile(2, members=49) if args.full else schedule.Profile(2, members=9, epochs=12)
        print(json.dumps(run(Path(folder), args.libcrypto, profile),
                         indent=2, sort_keys=True))
