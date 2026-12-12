"""Single-host rotating TEST Job control and public native-certificate replay.

Use --archive OUTPUT.zip on an installed build. A different machine can run
--replay OUTPUT.zip --sha256 PIN. No credentials, site admission or live credit.
"""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns
from zipfile import ZipFile, ZIP_DEFLATED

from cryptogenesis import codec, ledger, linked_federation as linked, native_federation as fed, wallet
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from cryptogenesis.linked_receipt import read_many
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification import federation_rehearsal as drill
from qualification.federation_history_feed import FederationHistoryFeed
from qualification.validation_transcendence import require
from sovereign_compute import native

if __package__:
    from . import useful_pool as u
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import useful_pool as u


def file_digest(path):
    from hashlib import file_digest as stream_digest
    with path.open("rb") as stream:
        return stream_digest(stream, "sha256").hexdigest()


def signed(p, actor, kind, payload):
    body = p.chain.transaction(kind, actor, payload)
    return ledger.envelope(body, wallet.sign_message(p.crypto, p.keys[actor], ledger.tx_message(body)))


def load(p, height):
    directory = p.archive / "seals" / f"{height:08d}"
    anchor = wallet.read_json(directory / "manifest.json")["anchor"]
    return c.proof_components.load(directory, "seal", anchor)["seal"]["native_block"]


def seal(p, tx, stages, action):
    if p.chain.height == p.last:
        p.plan.tips.append(ledger.block_id(p.chain.prepare_block([tx])))
    before, cpu = monotonic_ns(), process_time_ns()
    p.collect(tx, action)
    elapsed, cost = monotonic_ns() - before, process_time_ns() - cpu
    block = load(p, p.chain.height)
    stages.append(dict(pool=fed.slot(p.chain), action=action, height=p.chain.height, tip=p.chain.tip,
                       certificate_wall_ns=elapsed, certificate_cpu_ns=cost,
                       signed_block_bytes=len(codec.canonical(block))))
    return block


def start(root, library, profile):
    public = root / "public"
    public.mkdir()
    peers = [u.provision(root, public, library, profile, slot) for slot in range(2)]
    require(schedule.unique_members(schedule.membership(p.roles, p.policies, p.records, p.evidence)
                                    for p in peers) == profile.members * 2, "duplicate membership")
    for p in peers:
        p.raw[linked.FIELD] = linked.PROFILE
    registry, geneses = fed.partition([p.raw for p in peers], rotating=True)
    for slot, p in enumerate(peers):
        p.chain = c.StandardNativeLedger(geneses[slot], p.crypto)
        p.feed = p.archive / "verified-feed"
        wallet.write_json(p.archive / "genesis.json", geneses[slot])
        for i, genesis in enumerate(geneses):
            wallet.write_json(p.feed / f"genesis-{i}.json", genesis)
        p.index = FederationHistoryFeed(p.feed, p.chain, receipt_budget=4)
        p.plan, p.enrolled = c.preflight(p, p.policies, p.evidence, p.records, p.registry,
            profile.epochs, profile.first_draw, True, profile.committee)
        p.draw = wallet.read_json(p.archive / "rotation-preflight.json")
        require(schedule.check_draw(profile, slot, p.draw) == (profile.members, True), "invalid rotation")
        p.last = p.draw["rotations"][-1]["height"]
        p.start = p.draw["rotations"][2]["height"] - 2
        while p.chain.height < p.last:
            p.collect(p.plan.intent(p.chain), "governed enrollment and handoffs")
        require(p.duties == profile.count and p.votes == set(p.roles), "incomplete rotating duties")
    return peers, registry


def evidence(identity):
    values = [sha256(f"{identity}/{i}".encode()).hexdigest() for i in range(128)]
    task = dict(job=identity, spec=codec.digest("test-ascending-v1", values))
    delivery = dict(**task, evidence=codec.digest("test-sorted-v1", sorted(values)))
    return dict(**delivery, verdict=codec.digest("test-sort-review-v1", delivery))


def dispatch(source, dest, registry, stages, identity, amount):
    job = dict(job=identity)
    peer = linked.payee(dest.raw, "bob")
    review = evidence(identity)
    terms = dict(**job, worker="bob", reviewer="inspector", arbiter="arbiter", amount=amount,
                 expires=source.chain.height + 15, spec=review["spec"], route=dict(to=1, payee=peer))
    u.refusal(source, u.command(source, "alice", "job_commission",
              dict(terms, route=dict(to=1, payee=review["spec"]))), "worker policy")
    seal(source, u.command(source, "alice", "job_commission", terms), stages, "job_commission")
    row = source.chain._state["compute"]["jobs"][identity]
    funded = fed.reconcile([source.chain, dest.chain], registry)
    require(funded["application_escrow"] == amount and row["status"] == "open", "escrow absent")
    funding = row["route"]["funding"]
    delivery = dict(**job, spec=review["spec"], evidence=review["evidence"])
    u.refusal(source, u.command(source, "bob", "job_submit", delivery), "endorse")
    for actor, action, data in (
        ("bob", "job_submit", dict(**delivery, funding=funding)),
        ("inspector", "job_review", dict(**review, approve=True)),
        ("alice", "job_accept", review),
    ):
        seal(source, u.command(source, actor, action, data), stages, action)
    row = source.chain._state["compute"]["jobs"][identity]
    payout = linked.payout(identity, row)
    for wrong in (job, dict(payout, to=0), dict(payout, worker="alice"), dict(payout, amount=amount+1),
                  dict(payout, acceptance=funding), dict(payout, funding=review["verdict"])):
        u.refusal(source, u.command(source, "bob", "job_settle", wrong), "exact accepted payout")
    prior = source.chain._state["accounts"]["bob"]["balance"]
    block = seal(source, u.command(source, "bob", "job_settle", payout), stages, "job_settle")
    row = source.chain._state["compute"]["jobs"][identity]
    require(row["status"] == linked.TRANSIT and row["escrow"] == 0
            and source.chain._state["accounts"]["bob"]["balance"] == prior-3, "intermediate local payout")
    for action in ("job_cancel", "job_refund", "job_settle"):
        data = payout if action == "job_settle" else job
        reason = "exact accepted payout" if action == "job_settle" else "not eligible"
        u.refusal(source, u.command(source, "bob", action, data), reason)
    return dict(**job, funding=funding, output=0, receipt=fed.receipt(source.chain, block),
                entitlement=row["route"]["entitlement"]), funded


def verify(chains, registry):
    cut = fed.reconcile(chains, registry)
    require(cut == dict(domains=2, supply=2000, spendable=2000, application_escrow=0, in_transit=0,
                        entitlements=dict(pending=0, claimed=0, cancelled=0, settled=1, refunded=1)),
            "terminal ownership differs")
    balances = []
    for i, chain in enumerate(chains):
        native.validate_snapshot(chain, chain._state, chain.height)
        accounts = chain._state["accounts"]
        row = {name: accounts[name]["balance"] for name in ("alice", "bob", "fees", "inspector", "arbiter")}
        row["validator_fees"] = sum(v["balance"] for k, v in accounts.items() if k.startswith("payee-"))
        # Both pools execute the four handoff transfers plus one 1 TEST transfer.
        expected = dict(alice=940-49-300, bob=49, fees=0, inspector=30, arbiter=30, validator_fees=300)
        if i == 0:
            expected.update(alice=expected["alice"]-17-12, bob=49-12, inspector=24, validator_fees=330)
        else:
            expected["bob"] += 17
        require(row == expected, f"wrong principal, fee or escrow balance {row}")
        balances.append(row)
    jobs = chains[0]._state["compute"]["jobs"]
    require(set(jobs) == {"paid-sort", "declined-sort"} and not chains[1]._state["compute"]["jobs"],
            "wrong Job set")
    for name, status, amount in (("paid-sort", "settled", 17), ("declined-sort", "refunded", 7)):
        row = jobs[name]
        task = evidence(name)
        require(row["status"] == status and row["amount"] == amount and row["escrow"] == 0
                and all(row[k] == task[k] for k in ("spec", "evidence", "verdict")), "wrong Job outcome")
    return dict(terminal=cut, balances=balances, jobs=jobs, checkpoints=[c.checkpoint(chain) for chain in chains])


def pack(path, peers, order):
    with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=1) as writer:
        for i, p in enumerate(peers):
            writer.writestr(f"genesis-{i}.json", codec.canonical(p.chain.genesis))
        for n, (i, height) in enumerate(order):
            writer.writestr(f"{n:05d}-{i}.json", codec.canonical(load(peers[i], height)))


def replay(path, pin):
    require(path.stat().st_size < 256*1024*1024 and file_digest(path) == pin, "public Job archive pin mismatch")
    with ZipFile(path) as reader:
        entries = reader.infolist()
        require(2 < len(entries) <= 1100 and all(e.file_size <= codec.MAX_BYTES for e in entries),
                "public Job archive exceeds control limits")
        geneses = []
        for i in range(2):
            require(entries[i].filename == f"genesis-{i}.json", "wrong genesis order")
            geneses.append(codec.loads(reader.read(entries[i])))
        monitor = c.StandardNativeLedger(geneses[0])
        history = RotatingFederationHistory(monitor, receipt_budget=4)
        for genesis in geneses:
            history.add_source(genesis)
        cuts = []
        for n, entry in enumerate(entries[2:]):
            require(entry.filename in {f"{n:05d}-{i}.json" for i in range(2)}, "wrong block order")
            block = codec.loads(reader.read(entry))
            history.append(int(entry.filename[6]), block)
            intent = block["body"]["transactions"][0]["body"]
            if linked.is_dispatch(intent) or intent["kind"] in ("domain_claim", "domain_cancel"):
                rows = history._sources[0]._state["compute"]["jobs"]
                views = read_many(history, [(0, key, row["route"]["funding"]) for key, row in rows.items()])
                require(all(view["status"] == "pending" and view["payout_count"] == 0 for view in views),
                        "premature payout credit")
                cuts.append(dict(event=intent["kind"], height=block["body"]["height"],
                                 pending=len(views), payout_count=0,
                                 amounts=fed.reconcile(history._sources.values(), history.registry)))
        chains = [history._sources[i] for i in range(2)]
        result = verify(chains, history.registry)
        receipts = read_many(history, [(i, key, row["route"]["funding"]) for i, chain in enumerate(chains)
                                      for key, row in chain._state["compute"]["jobs"].items() if "route" in row])
        require(len(cuts) == 4 and sum(v["payout_count"] for v in receipts) == 1,
                "wrong decision history or payout count")
        return dict(**result, payout_receipts=receipts, pending_readbacks=cuts)


def run(root, library, profile, path):
    before, cpu = monotonic_ns(), process_time_ns()
    peers, registry = start(root, library, profile)
    source, dest = peers
    stages = []
    order = [(i, h) for i, p in enumerate(peers) for h in range(1, p.last+1)]
    claims, locked = zip(*(dispatch(source, dest, registry, stages, name, amount)
                           for name, amount in (("paid-sort", 17), ("declined-sort", 7))))
    queued = c.payment(source.chain, source.keys, 1)
    fault = u.short_certificate(source, queued)
    for request in claims:
        u.refusal(dest, signed(dest, "bob", "domain_claim", request), "awaits its verified source checkpoint")
    seal(dest, c.payment(dest.chain, dest.keys, 1), stages, "healthy_local_transfer")
    fault["healthy_after"] = c.checkpoint(dest.chain)
    pending = fed.reconcile([p.chain for p in peers], registry)
    require(c.checkpoint(source.chain) == fault["parent"] and dest.index.position == 0
            and pending["in_transit"] == 24 and pending["application_escrow"] == 0
            and pending["entitlements"]["pending"] == 2, "wrong isolated cut")
    seal(source, queued, stages, "resume_same_transfer")
    require(source.chain.tip == fault["proposal"], "subquorum parent changed")
    relay = []
    for receiver, peer in ((dest, source), (source, source), (source, dest)):
        then, prior = monotonic_ns(), process_time_ns()
        old = receiver.feed_bytes
        receiver.relay(peer, 1, peer.chain.height)
        relay.append(dict(from_slot=fed.slot(peer.chain), to_slot=fed.slot(receiver.chain),
                          through=peer.chain.height, elapsed_ns=monotonic_ns()-then,
                          cpu_ns=process_time_ns()-prior, feed_bytes=receiver.feed_bytes-old))
        if receiver is dest:
            decisions = []
            for i, request in enumerate(claims):
                action = "domain_cancel" if i else "domain_claim"
                u.refusal(dest, signed(dest, "alice", action, request), "only the named recipient")
                for key in ("job", "funding", "receipt", "entitlement"):
                    wrong = {**request, key: claims[1-i][key]}
                    reason = "already has a certified decision" if i and key == "entitlement" else "wrong linked Job"
                    u.refusal(dest, signed(dest, "bob", action, wrong), reason)
                decision = seal(dest, signed(dest, "bob", action, request), stages, action)
                decisions.append(dict(entitlement=request["entitlement"], receipt=fed.receipt(dest.chain, decision)))
                for retry in ("domain_claim", "domain_cancel"):
                    u.refusal(dest, signed(dest, "bob", retry, request), "already has a certified decision")
            midway = fed.reconcile([p.chain for p in peers], registry)
            require(midway["in_transit"] == 7 and midway["entitlements"]["claimed"] == 1
                    and midway["entitlements"]["cancelled"] == 1, "destination claims counted twice")
            u.refusal(source, signed(source, "alice", "domain_settle", decisions[0]), "awaits its verified")
    for action, other, request in (("domain_settle", "domain_refund", decisions[0]),
                                   ("domain_refund", "domain_settle", decisions[1])):
        u.refusal(source, signed(source, "alice", other, request), "differs from the certified source")
        seal(source, signed(source, "alice", action, request), stages, action)
        for retry in (action, other):
            u.refusal(source, signed(source, "alice", retry, request), "no unresolved")
    result = verify([p.chain for p in peers], registry)
    restored, reports = [], []
    for p in peers:
        pin, tip = drill.inventory(p.archive), c.checkpoint(p.chain)
        then = monotonic_ns()
        restored.append(drill.restore(p.archive, pin, tip))
        require(restored[-1].state == p.chain.state, "keyless component replay diverged")
        reports.append(dict(**pin, restore_ns=monotonic_ns()-then, fixture_duties=p.duties,
                            fixture_performers=len(p.votes), public_block_bytes=p.public_bytes))
    require(verify(restored, registry) == result, "keyless accounting differs")
    order.extend((s["pool"], s["height"]) for s in stages)
    pack(path, peers, order)
    pin = file_digest(path)
    public_result = replay(path, pin)
    require(all(public_result[k] == v for k, v in result.items()), "portable native replay diverged")
    return dict(scope="Signed rotating TEST fixtures. Simulated isolation. No live or independent credit.",
                sites_authenticated=0, live_duties=0, launch_authorized=False, stage_pass=False,
                registry=registry, profile=schedule.asdict(profile), pools=reports, stages=stages, relay=relay,
                locked=locked, fault=fault, pending=pending, after_destination=midway, **public_result,
                archive_sha256=pin, archive_bytes=path.stat().st_size, provider_sha256=file_digest(library),
                elapsed_ns=monotonic_ns()-before, cpu_ns=process_time_ns()-cpu)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--archive", type=Path)
    mode.add_argument("--replay", type=Path)
    cli.add_argument("--sha256")
    cli.add_argument("--libcrypto", type=Path)
    cli.add_argument("--members", type=int, choices=(9, 49), default=9)
    cli.add_argument("--epochs", type=int)
    args = cli.parse_args()
    if args.replay:
        report = replay(args.replay, args.sha256)
    else:
        require(args.libcrypto is not None, "specify the pinned TEST provider")
        shape = u.layout(2, args.members, 5, args.epochs or (12 if args.members == 49 else 4))
        with TemporaryDirectory() as scratch:
            report = run(Path(scratch), args.libcrypto, shape, args.archive)
    print(json.dumps(report, sort_keys=True, indent=2))
