"""Loopback-only TEST rehearsal. Run as a module with an exact source commit and new output directory."""
from contextlib import closing, ExitStack
from hashlib import sha256
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic, sleep, time

from cryptogenesis import archive, state_pages, delayed_settlement as delayed, evolution_archive, evolution_constitution
from cryptogenesis import evolution_registry as registry, evolution_transitions as transitions
from cryptogenesis import history, history_renewal, ledger, native_federation as federation, upgrade_review as review, wallet
from cryptogenesis.codec import canonical, digest
from qualification import versioned_seals
from qualification.distributed_peer import leader
from qualification.live_admission import LiveNode, submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import INTERRUPTED
from qualification.round_transcript import _Signer
from qualification.unified_rules import Routes, StandardNativeLedger
from sovereign_compute import batch_campaign as jobs, native, wasm_memory

SUITES = ledger.PQ_ONLY_ALGORITHMS
pins = delayed.pins
ORIGINAL = ("governor-0", "governor-1", "governor-2")
CURRENT = ("governor-1", "governor-2", "governor-4")
EDGES = {8: "storage", 10: review.COMPONENT, 11: "wasm"}
CHECKPOINTS = (5, 7, 8, 10, 11, 19)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def descriptor(name, revision):
    path = {
        transitions.STORAGE_V2: "qualification/versioned_seals.py",
        review.ORIGINAL: "cryptogenesis/upgrade_review.py",
        review.BOUND: "cryptogenesis/upgrade_review.py",
        wasm_memory.COMPONENT: "sovereign_compute/wasm_memory.py",
    }.get(name, "cryptogenesis/evolution_registry.py")
    source = Path(__file__).resolve().parents[1] / path
    blob = sha256(source.read_bytes()).hexdigest()
    evidence = digest("federated-installed-adapter-v1", [path, blob, revision])
    spec = digest("federated-baseline-v1", name)
    dependency = digest("federated-installed-source-v1", [revision, path, blob])
    if name in (review.ORIGINAL, review.BOUND):
        spec = review.specification(name)
    elif name == transitions.STORAGE_V2:
        check(blob == transitions.ADAPTER_SHA256["storage"], "storage adapter mismatch")
        spec = transitions.specification("storage")
    elif name == wasm_memory.COMPONENT:
        spec, dependency = wasm_memory.specification(), wasm_memory.dependencies()
    return registry.descriptor(name, revision, dependency, spec, evidence)


def proposal(chain, component, revision):
    successor = {"storage": transitions.STORAGE_V2, review.COMPONENT: review.BOUND, "wasm": wasm_memory.COMPONENT}
    return dict(component=component, previous=digest("evolution-capability-v1", registry.active(chain.state, component)),
                successor=descriptor(successor[component], revision), constitution=evolution_constitution.pin(),
                parent=chain.tip, state_root=chain.state_commitment(), height=chain.height + 1)


def material(revision):
    backend, seats, keys, base = jobs.material()
    for row in base["accounts"].values():
        row["balance"] //= 2
    components = {**registry.BASE, review.COMPONENT: review.ORIGINAL}
    roles = {k: wallet.new_keys(backend, SUITES) for k in components}
    keys["governor-4"] = wallet.new_keys(backend, SUITES)
    cfg = dict(constitution=evolution_constitution.pin(), history=evolution_archive.PROFILE,
               active={k: descriptor(name, revision) for k, name in components.items()},
               reviewers={k: ledger.make_policy(pair.values()) for k, pair in roles.items()})
    genesis = dict(base, native_asset=dict(symbol="TEST", decimals=0), evolution_registry=cfg,
                   native_compute=dict(
                       profile=native.STRICT_PROFILE, base_fee=3, fuel_price=1, compile_byte_fee=1,
                       batch=dict(actions=4, bytes=ledger.MAX_NATIVE_BATCH_BYTES, fuel=native.MAX_FUEL, collect_ms=0),
                       storage=dict(pages=state_pages.APP_PAGE_ENVELOPE, reserved_bytes=state_pages.APP_BYTE_ENVELOPE)))
    return backend, seats, keys, roles, genesis


def govern(chain, keys, role, payload, people, kind=registry.KIND):
    body = chain.transaction(kind, "governance", payload, valid_for=1)
    approvals = {k: wallet.sign_message(chain.crypto, keys[k], ledger.tx_message(body)) for k in people}
    proof = wallet.sign_message(chain.crypto, role, ledger.proof_message(body))
    return ledger.envelope(body, approvals=approvals, proof=proof)


def signed(chain, keys, actor, kind, payload):
    body = chain.transaction(kind, actor, payload)
    return ledger.envelope(body, wallet.sign_message(chain.crypto, keys[actor], ledger.tx_message(body)))


def contract(memory=False):
    from sovereign_compute.runtime import compile_contract
    extra = "(memory 1 1)" if memory else ""
    return compile_contract(f"""(module {extra}
        (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) (i64.const 7))
        (func (export "query") (param i64 i64 i64 i64 i64) (result i64) (i64.const 7)))""")


class Cut(LiveNode):
    """The only live hook adds a fail-stop after the installed writer returns."""

    def _persist_seal(self, height, record):
        super()._persist_seal(height, record)
        if height in (8, 10) and self.identity == "validator-3":
            before = dict(certified_height=height, tip=ledger.block_id(record["seal"]["native_block"]["body"]),
                          before_apply=self.store.ledger.height)
            wallet.write_json(self.node / f"interrupted-{height}.json", before)
            os._exit(INTERRUPTED)


def votes(net, seat, height):
    path = net.root / seat / f"round-{height}.sqlite3"
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT count(*) FROM sqlite_master WHERE name='votes'").fetchone()[0]:
            return []
        return sorted(sha256(bytes(row[0])).hexdigest() for row in db.execute("SELECT signatures FROM votes"))


def fenced(net, seat, h, block, retained):
    """Reopen the stopped signer's actual database without keys, challenge a second valid candidate."""
    rules = Routes(net.ledger, [block, net.ledger.prepare_block([])], prepared_timeouts=True)
    first, other = rules.proposals
    with closing(sqlite3.connect(net.root / seat / f"round-{h}.sqlite3")) as db:
        signer = _Signer(db, rules, seat, {})
        previous = signer.vote(0, "prevote", first)
        check(sha256(canonical(previous)).hexdigest() in retained, "lost original vote")
        try:
            signer.vote(0, "prevote", other)
        except ledger.LedgerError as error:
            if str(error) != "the phase already has a durable vote":
                raise
            return dict(prevote=previous, refused=other, reason=str(error))
        raise ValueError("signer accepted a conflicting proposal")


def pre_cut(net, seats, envelope, h):
    who = leader(sorted(seats), 0, h)
    pair = [who, next(v for v in seats if v != who)]
    missing = [v for v in seats if v not in pair]
    for v in missing:
        net.stop(v)
    before = pins(net.ledger)
    block = net.ledger.prepare_block([envelope])
    check(submit(net.root / who, envelope, standard=True)["accepted"], "rejected upgrade")
    net._wait(lambda: all(votes(net, v, h) for v in pair), "signed minority")
    old = {v: votes(net, v, h) for v in pair}
    observed = 0
    started = monotonic()
    while monotonic() - started < 2:
        for v in pair:
            status = net.status(v, h-1)
            check(status["height"] == status["store_height"] == h-1 and status["tip"] == before["tip"]
                  and net.fetch(v, f"/certified/{h}") is None, "minority progressed")
        observed += 1
        sleep(.12)
    elapsed = monotonic() - started
    pids = {v: net.stop(v) for v in pair}
    fences = {v: fenced(net, v, h, block, old[v]) for v in pair}
    net.start(pair)
    for v in pair:
        check(net.status(v, h-1)["pid"] != pids[v] and set(old[v]) <= set(votes(net, v, h)),
              "signer journal restart")
    net.start(missing)
    return dict(height=h, parent=before, minority=pair, quorum=net.ledger.quorum, fences=fences,
                minority_ns=round(elapsed*10**9), checks=observed, retained_vote_hashes=old,
                minority_restarted_with_same_votes=True)


def post_cut(net, h, record):
    victim = "validator-3"
    child = net.members[victim]
    child.join(timeout=55)
    check(child.exitcode == INTERRUPTED, "no post-certification interruption")
    old = net.stop(victim)
    before = wallet.read_json(net.root / victim / f"interrupted-{h}.json")
    check(before["before_apply"] == h-1 and before["certified_height"] == h, "wrong cut")
    started = monotonic()
    net.start([victim])
    restored = net.status(victim, h)
    check(restored["pid"] != old and restored["height"] == restored["store_height"] == h
          and restored["tip"] == before["tip"], "post-seal restart")
    record.update(recovery_ns=round((monotonic()-started)*10**9), cut=before,
                  recovered=restored["store_height"], new_process=True)


def run(out, revision):
    out.mkdir()
    materials = [material(revision), material(revision)]
    allocation, geneses = federation.partition([m[-1] for m in materials])
    chains = [StandardNativeLedger(g, m[0]) for g, m in zip(geneses, materials)]
    backend, seats, keys, roles, _ = materials[0]
    witness, witness_keys = history_renewal._fixture_policy(chains[0].chain_id, 1, SUITES, backend)
    watcher = history.policy_digest(witness)
    wallet.write_json(out / "witness.json", witness)
    folders = [out / "seals", out / "remote"]
    observations, faults, negatives = [], [], {}
    with TemporaryDirectory() as temp, ExitStack() as stack:
        nets = []
        for index, (chain, folder) in enumerate(zip(chains, folders)):
            wallet.write_json(out / f"genesis-{index}.json", chain.genesis)
            folder.mkdir()
            net = stack.enter_context(LiveNetwork(Path(temp) / str(index), chain,
                                      {v: materials[index][2][v] for v in seats}, tls=True, governed=True))
            if index == 0:
                net.peer_type = Cut
            nets.append(net)
        origin, remote = nets
        origin.start(seats)

        def handoff(previous, following):
            # A disconnected domain retains its own certified history, keys and journals.
            for v in seats:
                previous.stop(v)
            following.start(seats)
            for v in seats:
                status = following.status(v, following.ledger.height)
                check(status["height"] == status["store_height"] == following.ledger.height
                      and status["tip"] == following.ledger.tip, "domain restart changed the certified head")

        def sign(actor, kind, payload, index=0):
            return signed(nets[index].ledger, materials[index][2], actor, kind, payload)

        def reject(name, item, index=0):
            net = nets[index]
            before = pins(net.ledger)
            reply = submit(net.root / seats[0], item, standard=True)
            check(reply["accepted"] is False and before == pins(net.ledger), "unexpected acceptance " + name)
            refusal = dict(before=before, index=index, item=item, reason=str(reply["reason"]))
            wallet.write_json(out / "refused" / (name + ".json"), refusal)
            negatives[name] = sha256(canonical(refusal)).hexdigest()

        def include(item, index=0):
            net = nets[index]
            h = net.ledger.height + 1
            if index == 0 and h in (8, 10):
                cut = pre_cut(net, seats, item, h)
                post_cut(net, h, cut)
                faults.append(cut)
            else:
                reply = submit(net.root / seats[0], item, standard=True)
                check(reply["accepted"], "refused " + str(reply))
            seal = net.collect(h, seats)
            block = seal["native_block"]
            check(block["body"]["transactions"] == [item], "wrong certified transaction")
            if index == 0 and h > 8:
                versioned_seals.write(folders[index], h, dict(source="local-quorum", seal=seal))
            else:
                wallet.write_json(folders[index] / f"{h:08}.json", seal)
            states = {v: net.status(v, h) for v in seats}
            check(all(s["height"] == s["store_height"] == h and s["tip"] == net.ledger.tip
                      for s in states.values()), "inconsistent peer recovery")
            amounts = federation.reconcile([n.ledger for n in nets], allocation)
            observations.append(dict(domain=index, heads=[pins(n.ledger) for n in nets], amounts=amounts,
                                     sources={v: s["sources"][str(h)] for v, s in states.items()}))
            wallet.write_json(out / "observations.json", dict(faults=faults, states=observations), replace=True)
            print(index, h, item["body"]["kind"], amounts["in_transit"], flush=True)
            if index == 0 and h in CHECKPOINTS:
                path = Path(temp) / f"archive-{h}.jsonl"
                archive.write_archive(path, geneses[0], [s["native_block"] for s in net.seals], crypto=backend)
                now = int(time())
                stmt = history.create_statement(path, witness, watcher, expected_tip=net.ledger.tip,
                                                issued_at=now, valid_until=now + 3600, backend=backend)
                parts = [history._sign(k, v, stmt, witness, backend) for k, v in list(witness_keys.items())[:2]]
                wallet.write_json(out / f"checkpoint-{h}.json", history.assemble(parts))
            return block

        def job(phase, i=0):
            if phase == "job_cancel":
                actor, data = f"worker-{i}", {"job": f"verification-{i}"}
            else:
                actor, data = jobs.commands(phase, i, geneses[0])
            return sign(actor, "compute", dict(action=phase, input=data))

        for phase in jobs.PHASES[:-1]:
            include(job(phase))
        include(job("job_commission", 1))
        payout = job("job_settle")
        transfer = sign("sponsor-2", "transfer", dict(to="worker-2", amount=17))
        wallet.write_json(out / "payment.json", delayed.pack(origin.ledger, transfer, keys["sponsor-2"]))
        wallet.write_json(out / "payout.json", payout)
        include(sign("sponsor-3", "compute", dict(action="deploy", input=dict(contract=1, module=contract()))))

        def reserve(*amounts):
            outputs = [dict(to=1, recipient="worker-3", amount=n) for n in amounts]
            packet = sign("sponsor-3", "domain_reserve", federation.reservation_payload(outputs))
            block = include(packet)
            return [dict(entitlement=federation.entitlement(packet["body"], i), output=i,
                         receipt=federation.receipt(origin.ledger, block)) for i in range(len(amounts))]

        claim, cancel = reserve(17, 11)
        # Commit the checkpoint and both original routes before either upgrade.
        before = dict(source=revision, allocation=allocation, heads=[pins(n.ledger) for n in nets],
                      original_checkpoint=sha256((out / "checkpoint-5.json").read_bytes()).hexdigest(),
                      witness=watcher, intents=[digest("held-intent", x) for x in (payout, transfer, claim, cancel)])
        wallet.write_json(out / "before.json", before)
        print("pre-cut", sha256(canonical(before)).hexdigest(), flush=True)
        for h, component in EDGES.items():
            c = origin.ledger
            people = ORIGINAL if h == 8 else CURRENT
            p = proposal(c, component, revision)
            def motion(payload, signers=people, role=roles[component]):
                return govern(c, keys, role, payload, signers)
            if h == 8:
                reject("wrong_reviewer", motion(p, role=roles["wasm"]))
                reject("minority", motion(p, people[:2]))
                reject("wrong_parent", motion(dict(p, parent=chains[0].tip)))
            if h == 10:
                reject("retired_governor", motion(p, ORIGINAL))
                reject("early_review", motion(dict(p, reviewed_governors=list(people))))
                reject("changed_constitution", motion(dict(p, constitution=digest("altered", 1))))
            if h == 11:
                reject("premature_runtime", sign("sponsor-3", "compute", dict(action="deploy", input=dict(
                    contract=2, runtime=wasm_memory.COMPONENT, module=contract(True)))))
                reject("obsolete_review", motion(p))
                p = review.bind(c, p, people)
                reject("different_quorum", motion(p, ("governor-1", "governor-2", "governor-3")))
                reject("wrong_domain", motion(p, role=roles[review.COMPONENT]))
            item = motion(p)
            include(item)
            reject(f"stale_{h}", item)
            if h == 8:
                rotate = dict(outgoing="governor-0", incoming="governor-4",
                              policy=ledger.make_policy(keys["governor-4"].values()))
                include(govern(origin.ledger, keys, keys["governor-4"], rotate, ORIGINAL, "replace_governor"))

        for label, item in (("payout", payout), ("transfer", transfer), ("refund", job("job_cancel", 1))):
            include(item)
            reject("duplicate_" + label, item)
        reject("fresh_payout", job("job_settle"))
        reject("fresh_refund", job("job_cancel", 1))
        # A remote peer also crosses an epoch before redeeming a pre-upgrade receipt.
        handoff(origin, remote)
        include(govern(remote.ledger, materials[1][2], materials[1][3][review.COMPONENT],
                       proposal(remote.ledger, review.COMPONENT, revision), ORIGINAL), 1)

        def decide(route, kind):
            decision = include(sign("worker-3", kind, route, 1), 1)
            reject("repeat_" + str(remote.ledger.height), sign("worker-3", kind, route, 1), 1)
            return dict(entitlement=route["entitlement"], receipt=federation.receipt(remote.ledger, decision))

        accepted = decide(claim, "domain_claim")
        returned = decide(cancel, "domain_cancel")
        handoff(remote, origin)
        reject("claim_as_refund", sign("sponsor-3", "domain_refund", accepted))
        reject("cancel_as_claim", sign("sponsor-3", "domain_settle", returned))
        for kind, proof in (("domain_settle", accepted), ("domain_refund", returned)):
            include(sign("sponsor-3", kind, proof))
            reject("repeat_" + kind, sign("sponsor-3", kind, proof))
        later, = reserve(7)
        handoff(origin, remote)
        last = decide(later, "domain_claim")
        handoff(remote, origin)
        include(sign("sponsor-3", "domain_settle", last))
        include(sign("sponsor-3", "compute", dict(action="deploy", input=dict(
            contract=2, runtime=wasm_memory.COMPONENT, module=contract(True)))))
        wallet.write_json(out / "refusals.json", negatives)
        head = dict(before=sha256(canonical(before)).hexdigest(), heads=[pins(n.ledger) for n in nets],
                    observations=sha256((out / "observations.json").read_bytes()).hexdigest(),
                    refusals=sha256((out / "refusals.json").read_bytes()).hexdigest())
        wallet.write_json(out / "pins.json", head)
        print("terminal", sha256((out / "pins.json").read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("revision")
    os.umask(0o077)
    args = parser.parse_args()
    run(args.output.resolve(), args.revision)
