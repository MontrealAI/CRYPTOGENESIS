"""Run and cold-verify a disrupted two-domain laboratory with real native escrow custody."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from pathlib import Path
from shutil import copyfile
from sqlite3 import connect, sqlite_version
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_account_expansion import _source
from qualification.stellar_domain_escrow import (
    C,
    DEST,
    PLAN,
    PROFILE,
    QUEUE_LIMIT,
    SOURCE,
    TRACE,
    DomainProcess,
    audit_copy,
    check,
    epoch_body,
    message,
    pin,
    signed,
    validate_authority,
)
from qualification.stellar_domain_transport import Wire
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign


FILES = (
    "qualification/stellar-domain-escrow-plan.json",
    "qualification/stellar_domain_escrow.py",
    "qualification/stellar_domain_campaign.py",
    "qualification/stellar_domain_transport.py",
    "qualification/native_history.py",
    "qualification/wallet_journey.py",
    "qualification/checkpoint_sync.py",
    "qualification/native_account_expansion.py",
    "sovereign_compute/batch_campaign.py",
    "cryptogenesis/sdk.py",
    "qualification/unified_rules.py",
    "qualification/unified_network.py",
    "cryptogenesis/ledger.py",
    "cryptogenesis/wallet.py",
    "cryptogenesis/crypto.py",
)
FROZEN = "bdc9641bc3a317ec79b7c5103510e2c1c2e12623"
FINAL = {"use": "pay", "return": "refund"}


def physical(chain, operations):
    balances = {k: v["balance"] for k, v in chain._state["accounts"].items()}
    vaults = {r["id"]: balances.pop(r["vault"]) for r in operations}
    return {"accounts": balances, "vaults": vaults, "supply": sdk.native_supply(chain)}


def reconcile(state, phases, operations):
    categories = {
        "unassigned": 0,
        "remote_available": 0,
        "used_awaiting_payout": 0,
        "returned_awaiting_refund": 0,
        "release_fee_reserve": 0,
        "nonvault_accounts": sum(state["accounts"].values()),
    }
    buckets = {
        "fund": "unassigned",
        "grant": "remote_available",
        "use": "used_awaiting_payout",
        "return": "returned_awaiting_refund",
    }
    for t in operations:
        phase = phases.get(t["id"])
        expected = 0
        if phase in buckets:
            expected = t["principal"] + t["fee"]
            categories[buckets[phase]] += t["principal"]
            categories["release_fee_reserve"] += t["fee"]
        check(state["vaults"][t["id"]] == expected, "native backing does not match exclusive allocation")
    native_total = int(state["supply"]["total"])
    check(
        sum(categories.values())
        == native_total
        == sum(state["accounts"].values()) + sum(state["vaults"].values())
        and int(state["supply"]["accounts"]) == native_total,
        "duplicated or lost principal/fee backing",
    )
    return {"native": state, "exclusive": categories}


def next_phase(phases, action, op):
    predecessors = {
        "fund": None,
        "grant": "fund",
        "use": "grant",
        "return": "grant",
        "pay": "use",
        "refund": "return",
    }
    check(
        action in predecessors and phases.get(op) == predecessors[action],
        "out-of-order or duplicate economic effect",
    )
    phases[op] = action


def reference(directory, operations):
    start = perf_counter_ns()
    with closing(connect(directory / "central.sqlite")) as db, db:
        db.execute(
            "CREATE TABLE lot(id TEXT PRIMARY KEY, amount INT NOT NULL, decision TEXT, beneficiary TEXT NOT NULL)"
        )
        for op in operations:
            db.execute("INSERT INTO lot VALUES(?,?,NULL,?)", (op["id"], op["principal"], op["beneficiary"]))
        for op, choice in (("lot-a", "use"), ("lot-b", "return")):
            check(
                db.execute("UPDATE lot SET decision=? WHERE id=? AND decision IS NULL", (choice, op)).rowcount
                == 1,
                "central decision missed a committed lot",
            )
            check(
                db.execute("UPDATE lot SET decision='return' WHERE id=? AND decision IS NULL", (op,)).rowcount
                == 0,
                "central decision was reversible",
            )
        rows = {
            op: decision or "held" for op, decision in db.execute("SELECT id,decision FROM lot ORDER BY id")
        }
    return {
        "engine": "SQLite " + sqlite_version,
        "decisions": rows,
        "elapsed_ns": perf_counter_ns() - start,
        "database_bytes": (directory / "central.sqlite").stat().st_size,
        "scope": "Single always-connected online writer; no inter-domain quorum, network or native finality cost.",
    }


def make_fixture(directory, private, source, backend):
    _, seats, keys, genesis = batch_campaign.material(backend)
    plan = wallet.read_json(PLAN)
    ops = [{k: v for k, v in r.items() if k != "outcome"} for r in plan["operations"]]
    auth = {}
    for role in (SOURCE, DEST):
        folder = private / role
        folder.mkdir(mode=0o700)
        identity = wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
        wallet.save_wallet(folder / "identity.json", identity)
        auth[role] = ledger.make_policy(identity.values())
    for op in ops:
        joint = {}
        for role, algorithm in zip((SOURCE, DEST), ledger.PQ_ONLY_ALGORITHMS, strict=True):
            half = wallet.new_keys(backend, (algorithm,))
            wallet.save_wallet(private / role / (op["vault"] + ".json"), half)
            joint[algorithm] = half[algorithm].public_key
        genesis["accounts"][op["vault"]] = {"balance": 0, "policy": ledger.make_policy(joint)}
    fixture = SealingFixture(StandardNativeLedger(genesis, backend), seats, keys)
    authority = {
        "schema": PROFILE,
        "source": source,
        "plan": pin("prospective-plan", plan),
        "chain_id": fixture.ledger.chain_id,
        "domains": auth,
        "operations": ops,
    }
    trusted = pin("authority", authority)
    validate_authority(authority, trusted, genesis, source)
    wallet.write_json(directory / "genesis.json", genesis)
    wallet.write_json(directory / "authority.json", authority)
    wallet.write_json(directory / "authority-pin.json", trusted)
    body = epoch_body(authority)
    certificate = {
        "body": body,
        "approvals": {
            n: wallet.sign_message(backend, keys[n], message("enable", body))
            for n in sorted(genesis["governors"])[: fixture.ledger.quorum]
        },
    }
    wallet.write_json(directory / "enable-v2.json", certificate)
    return fixture, authority, certificate


def capture(directory, crypto_path):
    source, files = _source(FILES)
    directory.mkdir(mode=0o700)
    started = perf_counter_ns()
    backend = StandardCrypto(memory_library=str(crypto_path))
    with TemporaryDirectory(prefix="private-domain-stores-") as tmp, ExitStack() as ctx:
        private = Path(tmp)
        fixture, authority, upgrade = make_fixture(directory, private, source, backend)
        genesis, ops = fixture.ledger.genesis, authority["operations"]
        roles = {}
        for who in (SOURCE, DEST):
            proc = DomainProcess(
                private / who,
                who,
                authority,
                genesis,
                wallet.read_json(directory / "authority-pin.json"),
                source,
                str(crypto_path),
            )
            roles[who] = proc
            ctx.callback(proc.close)
        src, dst = roles[SOURCE], roles[DEST]
        records, grants, decisions, attempts, faults = [], {}, {}, {}, {}
        states, funding, prefixes = {}, {}, {}
        seals = []

        def note(action, op=None, **fields):
            records.append({"seq": len(records) + 1, "action": action, "op": op, **fields})

        def economic(action, op, **fields):
            next_phase(states, action, op)
            note(
                action,
                op,
                native_height=fixture.ledger.height,
                reconciliation=reconcile(physical(fixture.ledger, ops), states, ops),
                **fields,
            )

        def refuse(label, command):
            try:
                command()
            except (ValueError, KeyError) as exc:
                attempts[label] = str(exc)
                note("refusal", case=label, reason=str(exc))
                return
            raise ValueError(label + " unexpectedly succeeded")

        def include(tx):
            fixture.include(tx)
            block = fixture.seals.pop()
            seals.append(block)
            chain = fixture.ledger
            wallet.write_json(directory / "seals" / f"{chain.height:08d}.json", block)
            return {"head": state_head(chain), "transaction": transaction_id(tx)}

        def transfer(account, to, amount):
            chain = fixture.ledger
            body = chain.transaction("transfer", account, {"to": to, "amount": amount}, valid_for=1)
            return ledger.envelope(
                body, wallet.sign_message(backend, fixture.keys[account], ledger.tx_message(body))
            )

        for t in ops:
            key = t["id"]
            ref = include(transfer(t["sponsor"], t["vault"], t["principal"] + t["fee"]))
            funding[key] = ref
            prefixes[key] = list(seals)
            economic("fund", key, native_transaction=ref["transaction"])

        def issue(op):
            packet = src.call("issue", {"op": op, "funding": funding[op], "seals": prefixes[op]})
            wallet.write_json(directory / "messages" / (op + "-grant.json"), packet)
            grants[op] = packet
            note("issue", op, commitment=pin("grant", packet["body"]))

        issue("lot-a")
        issue("lot-b")
        refuse(
            "origin-before-upgrade",
            lambda: src.call(
                "issue", {"op": "lot-c", "funding": funding["lot-c"], "seals": prefixes["lot-c"]}
            ),
        )
        weak = {"body": upgrade["body"], "approvals": dict(list(upgrade["approvals"].items())[:2])}
        refuse("insufficient-governors", lambda: src.call("enable", {"certificate": weak}))
        src.call("enable", {"certificate": upgrade})
        note("enable", domain=SOURCE, version=2)
        issue("lot-c")
        wire = Wire(private / "transport.sqlite", note)
        ctx.callback(wire.close)
        wire.advance(0, isolated=True)
        packets = {op: canonical({"packet": packet, "seals": prefixes[op]}) for op, packet in grants.items()}
        sizes = {op: len(raw) for op, raw in packets.items()}
        wire.send("ga-lost", packets["lot-a"], distance=384400000, loss=True)
        wire.send("ga", packets["lot-a"], distance=225000000000, jitter=7)
        wire.send("gb", packets["lot-b"], distance=384400000, jitter=4)
        wire.send("gb-copy", packets["lot-b"], distance=384400000, jitter=6)
        wire.send("gc-early", packets["lot-c"], distance=300000000, jitter=2)
        wire.advance(7200, isolated=True)
        check(not wire.deliveries(), "lost partition isolation")
        transport_recovery = wire.reopen()
        note("transport_restore", **transport_recovery)
        note("timeout", elapsed_s=7200, disposition="hold")
        t = ops[0]
        wrong = fixture.ledger.transaction(
            "transfer", t["vault"], {"to": t["sponsor"], "amount": t["principal"]}, valid_for=1
        )
        refuse("timeout-origin-refund", lambda: src.call("cosign", {"op": t["id"], "body": wrong}))
        copyfile(private / DEST / "journal.sqlite", private / "old.sqlite")
        wire.advance(7200)

        def receive_grant(op, delivered):
            before = dst.call("state", {})
            dst.call("receive_grant", delivered)
            if op not in before["lots"]:
                economic("grant", op, message_pin=pin("grant", grants[op]["body"]))
            else:
                note("idempotent_grant", op)

        for name, delivered in wire.deliveries():
            if name == "gc-early":
                refuse("destination-before-upgrade", lambda: receive_grant("lot-c", delivered))
            else:
                receive_grant("lot-a" if name == "ga" else "lot-b", delivered)
        # Same cryptographic families, unrelated attestation authority.
        wrong_keys = wallet.load_wallet(private / DEST / "identity.json", backend)
        bad = signed(backend, wrong_keys, "grant", grants["lot-a"]["body"])
        wallet.write_json(directory / "controls" / "wrong-origin.json", bad)
        refuse(
            "unauthorized-origin",
            lambda: dst.call("receive_grant", {"packet": bad, "seals": prefixes["lot-a"]}),
        )
        refuse(
            "substituted-funding",
            lambda: dst.call("receive_grant", {"packet": grants["lot-a"], "seals": prefixes["lot-b"]}),
        )
        wire.advance(7201, isolated=True)

        def choose(op, decision, crash=False):
            cmd = {"op": op, "choice": decision}
            if crash:
                faults["destination"] = dst.call("choose", cmd, crash=True)
            packet = dst.call("choose", cmd)
            check(packet == dst.call("choose", cmd), "retry changed the durable signed decision")
            decisions[op] = packet
            wallet.write_json(directory / "messages" / (op + "-decision.json"), packet)
            economic(decision, op, message_pin=pin("decision", packet["body"]))
            if crash:
                note("crash", op, domain=DEST, signal="SIGKILL", exit_code=-9)

        choose("lot-a", "use", True)
        choose("lot-b", "return")
        refuse("contradict-use", lambda: dst.call("choose", {"op": "lot-a", "choice": "return"}))
        refuse("contradict-return", lambda: dst.call("choose", {"op": "lot-b", "choice": "use"}))
        refuse(
            "stale-signer-copy",
            lambda: audit_copy(private / "old.sqlite", dst.call("state", {})["journal_pin"]),
        )
        wire.send("da-lost", canonical({"packet": decisions["lot-a"]}), distance=384400000, loss=True)
        wire.send("da", canonical({"packet": decisions["lot-a"]}), distance=225000000000, jitter=3)
        wire.send("db", canonical({"packet": decisions["lot-b"]}), distance=384400000)
        wire.send("db-copy", canonical({"packet": decisions["lot-b"]}), distance=300000000, jitter=3)
        wire.advance(8060, isolated=True)
        check(not wire.deliveries(), "source learned a partitioned decision")
        refuse("local-use-before-origin-learns", lambda: src.call("cosign", {"op": "lot-a", "body": wrong}))
        wire.advance(8060)
        for name, data in wire.deliveries():
            op = "lot-a" if name == "da" else "lot-b"
            if name == "db":
                faults["source"] = src.call("receive_decision", data, crash=True)
                note("crash", op, domain=SOURCE, signal="SIGKILL", exit_code=-9)
            src.call("receive_decision", data)
            note(
                "decide_seen",
                op,
                domain=SOURCE,
                retry=name.endswith("copy"),
                message_pin=pin("decision", decisions[op]["body"]),
            )

        def close_native(t):
            op = t["id"]
            choice = decisions[op]["body"]["choice"]
            recipient = t["beneficiary"] if choice == "use" else t["sponsor"]
            body = fixture.ledger.transaction(
                "transfer", t["vault"], {"to": recipient, "amount": t["principal"]}, valid_for=100
            )
            false_body = {
                **body,
                "payload": {**body["payload"], "to": t["sponsor"] if choice == "use" else t["beneficiary"]},
            }
            refuse("wrong-recipient-" + op, lambda: dst.call("cosign", {"op": op, "body": false_body}))
            parts = {r: roles[r].call("cosign", {"op": op, "body": body}) for r in (SOURCE, DEST)}
            refuse(
                "unilateral-" + op,
                lambda: fixture.ledger.prepare_block([ledger.envelope(body, parts[SOURCE])]),
            )
            tx = ledger.envelope(body, parts[SOURCE] | parts[DEST])
            ref = include(tx)
            economic(FINAL[choice], op, native_transaction=ref["transaction"])
            refuse("repeated-native-" + op, lambda: fixture.ledger.prepare_block([tx]))

        close_native(ops[0])
        close_native(ops[1])
        dst.call("enable", {"certificate": upgrade})
        note("enable", domain=DEST, version=2)
        wire.send("gc-retry", packets["lot-c"], distance=225000000000, jitter=4)
        wire.advance(10000)
        retry = wire.deliveries()
        check([name for name, _ in retry] == ["gc-retry"], "upgrade retry was lost")
        receive_grant("lot-c", retry[0][1])
        wire.advance(10000 + 4 * 365 * 86400, isolated=True)
        t = ops[2]
        stale = fixture.ledger.transaction(
            "transfer", t["vault"], {"to": t["sponsor"], "amount": t["principal"]}, valid_for=1
        )
        refuse("unreachable-facility-held", lambda: src.call("cosign", {"op": "lot-c", "body": stale}))
        note("safe_halt", "lot-c", reason="destination unreachable, no authenticated terminal decision")
        # Fill an isolated transport buffer with diagnostic retries that can never authorize native effects.
        raw = packets["lot-c"]
        for _ in range(QUEUE_LIMIT):
            wire.send("isolation-retry", raw, distance=C * 4 * 365 * 86400)
        refuse("queue-bound", lambda: wire.send("overflow", raw, distance=C))
        final_states = {r: roles[r].call("state", {}) for r in roles}
        for r in roles:
            (directory / "snapshots").mkdir(exist_ok=True)
            backup = directory / "snapshots" / (r + ".sqlite")
            copyfile(private / r / "journal.sqlite", backup)
            check(
                audit_copy(backup, final_states[r]["journal_pin"]) == final_states[r],
                "keyless current restore differs",
            )
        central = reference(private, ops)
        check(
            central["decisions"] == {"lot-a": "use", "lot-b": "return", "lot-c": "held"},
            "central disposition diverged",
        )
        terminal = state_head(fixture.ledger)
        wallet.write_json(directory / "head.json", terminal)
        trace = {
            "schema": TRACE,
            "source": source,
            "prospective_commit": FROZEN,
            "source_files": files,
            "authority": pin("authority", authority),
            "operations": ops,
            "events": records,
            "head": terminal,
            "local_final": final_states,
            "process_faults": faults,
            "durable_bytes": {r: (private / r / "journal.sqlite").stat().st_size for r in roles},
            "controls": attempts,
            "centralized_reference": central,
            "peak_queued_messages": wire.status()[3],
            "spool_terminal": wire.snapshot(),
            "spool_database_bytes": wire.path.stat().st_size,
            "transport_recovery": transport_recovery,
            "public_wire_bytes": {k: sizes[k] for k in sorted(sizes)},
            "elapsed_ns": perf_counter_ns() - started,
        }
        wallet.write_json(directory / "trace.json", trace)
        wallet.write_json(directory / "trace-pin.json", pin("execution-trace", trace))
    return trace


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    producer = sub.add_parser(
        "certify", help="run new private lab services and publish signed public evidence"
    )
    reader = sub.add_parser("verify", help="replay public evidence from independently selected trust pins")
    for part in (producer, reader):
        part.add_argument("directory", type=Path)
        part.add_argument("--libcrypto", required=True, type=Path)
    reader.add_argument("--head", type=Path, required=True)
    reader.add_argument("--authority-pin", type=Path, required=True)
    reader.add_argument("--trace-pin", type=Path, required=True)
    reader.add_argument("--source", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "certify":
            trace = capture(args.directory, args.libcrypto)
            answer = {
                "schema": TRACE,
                "source": trace["source"],
                "head": trace["head"],
                "authority": trace["authority"],
            }
        else:
            from qualification.stellar_domain_reader import verify

            answer = verify(
                args.directory,
                wallet.read_json(args.head),
                wallet.read_json(args.authority_pin),
                wallet.read_json(args.trace_pin),
                args.source,
                args.libcrypto,
            )
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(answer).decode())


if __name__ == "__main__":
    main()
