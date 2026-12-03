"""Two authenticated laboratory domains, durable exclusive decisions and jointly authorized native vaults."""

from contextlib import closing, contextmanager
from pathlib import Path
from sqlite3 import connect
from time import monotonic_ns

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory


PLAN = Path(__file__).with_name("stellar-domain-escrow-plan.json")
PROFILE = "stellar.domain-escrow-authority.v1"
TRACE = "stellar.domain-escrow-trace.v1"
GROW = "stellar.domain-escrow-enable.v1"
SOURCE, DEST = "earth", "relay"
QUEUE_LIMIT = 64
C = 299_792_458


def check(value, error):
    if not value:
        raise ValueError(error)


def pin(kind, value):
    return digest("stellar-domain-escrow-" + kind, value)


def message(kind, body):
    return canonical(["stellar-domain-escrow-signature.v1", kind, body])


def policy_check(backend, policy, signatures, material):
    expected = set(ledger.PQ_ONLY_ALGORITHMS)
    check(
        set(policy["keys"]) == expected
        and policy["threshold"] == len(expected)
        and set(signatures) == expected,
        "both enrolled post-quantum signature families are required",
    )
    for algorithm in expected:
        check(
            backend.verify(algorithm, policy["keys"][algorithm], signatures[algorithm], material),
            "invalid authority signature",
        )


def term(authority, op):
    matches = [row for row in authority["operations"] if row["id"] == op]
    check(len(matches) == 1, "unregistered allocation")
    return matches[0]


def validate_authority(authority, expected, genesis, source):
    check(
        pin("authority", authority) == expected
        and set(authority) == {"schema", "source", "plan", "chain_id", "domains", "operations"}
        and authority["schema"] == PROFILE
        and authority["source"] == source
        and "financial_authority" not in genesis
        and authority["chain_id"] == digest("genesis", genesis),
        "untrusted native genesis or domain authority",
    )
    plan = wallet.read_json(PLAN)
    ops = [{k: v for k, v in x.items() if k != "outcome"} for x in plan["operations"]]
    check(
        authority["operations"] == ops
        and authority["plan"] == pin("prospective-plan", plan)
        and set(authority["domains"]) == {SOURCE, DEST}
        and len({x["vault"] for x in ops}) == len(ops)
        and all(genesis["accounts"][x["vault"]]["balance"] == 0 for x in ops),
        "authority expands frozen rights",
    )
    policies = [
        *authority["domains"].values(),
        *genesis["validators"].values(),
        *genesis["governors"].values(),
        *(account["policy"] for account in genesis["accounts"].values()),
    ]
    keys = []
    for policy in policies:
        check(
            policy["threshold"] == 2
            and policy["version"] == 1
            and set(policy["keys"]) == set(ledger.PQ_ONLY_ALGORITHMS),
            "unrecognized enrolled signing policy",
        )
        keys.extend(policy["keys"].values())
    check(len(set(keys)) == len(keys), "domain, vault or native role signing keys overlap")


def epoch_body(authority):
    return {
        "schema": GROW,
        "authority": pin("authority", authority),
        "chain_id": authority["chain_id"],
        "from": 1,
        "to": 2,
        "domains": [SOURCE, DEST],
        "retain_version_1": True,
        "rules": pin("v2-rules", "Explicit governed epoch pin; same exclusive principal and recipients."),
    }


def verify_epoch(backend, genesis, authority, certificate):
    check(
        set(certificate) == {"body", "approvals"} and certificate["body"] == epoch_body(authority),
        "wrong domain upgrade",
    )
    approvals = certificate["approvals"]
    governors = genesis["governors"]
    check(
        set(approvals).issubset(governors) and len(approvals) >= 2 * len(governors) // 3 + 1,
        "domain upgrade lacks governor quorum",
    )
    for name, signatures in approvals.items():
        policy_check(backend, governors[name], signatures, message("enable", certificate["body"]))
    return pin("epoch", certificate["body"])


def grant_body(authority, terms, funding, epoch):
    body = {
        "schema": f"stellar.domain-grant.v{terms['version']}",
        "authority": pin("authority", authority),
        "terms": terms,
        "funding": funding,
    }
    if terms["version"] == 2:
        body["epoch"] = epoch
    return body


def decision_body(authority, grant, choice):
    check(choice in ("use", "return"), "unknown terminal domain decision")
    terms = grant["body"]["terms"]
    return {
        "schema": f"stellar.domain-decision.v{terms['version']}",
        "authority": pin("authority", authority),
        "grant": pin("grant", grant["body"]),
        "op": terms["id"],
        "choice": choice,
    }


def signed(backend, keys, kind, body):
    return {"body": body, "signatures": wallet.sign_message(backend, keys, message(kind, body))}


def authenticate(backend, authority, role, kind, packet):
    check(set(packet) == {"body", "signatures"}, "invalid domain message framing")
    policy_check(backend, authority["domains"][role], packet["signatures"], message(kind, packet["body"]))


def verify_funding(genesis, authority, terms, reference, seals, backend):
    check(
        set(reference) == {"head", "transaction"}
        and type(seals) is list
        and 1 <= len(seals) <= 3
        and len(seals) == reference["head"]["height"],
        "missing bounded certified funding prefix",
    )
    with closing(
        NativeHistory(
            genesis,
            authority["chain_id"],
            lambda height: seals[height - 1],
            retain_blocks=False,
            backend=backend,
        )
    ) as proof:
        proof.advance(len(seals), reference["head"]["block_id"])
        chain = proof.ledger
        check(state_head(chain) == reference["head"], "funding block or state root differs")
        (tx,) = proof.blocks[-1]["body"]["transactions"]
        body = tx["body"]
        vault = chain._state["accounts"][terms["vault"]]
        check(
            transaction_id(tx) == reference["transaction"]
            and body["kind"] == "transfer"
            and body["actor"] == terms["sponsor"]
            and body["payload"]
            == {"to": terms["vault"], "amount": terms["principal"] + terms["fee"], "fee": terms["fee"]}
            and vault["balance"] == terms["principal"] + terms["fee"]
            and vault["nonce"] == 0,
            "certified native funding does not exclusively back this allocation",
        )


def verify_grant(genesis, authority, packet, seals, epoch_enabled, backend):
    authenticate(backend, authority, SOURCE, "grant", packet)
    b = packet["body"]
    terms = term(authority, b["terms"]["id"])
    epoch = pin("epoch", epoch_body(authority))
    check(terms["version"] == 1 or epoch_enabled, "domain protocol version awaits governed activation")
    check(
        b == grant_body(authority, terms, b["funding"], epoch),
        "grant differs from the frozen allocation or epoch",
    )
    verify_funding(genesis, authority, terms, b["funding"], seals, backend)
    return terms["id"]


def verify_decision(authority, grant, packet, backend):
    authenticate(backend, authority, DEST, "decision", packet)
    b = packet["body"]
    check(
        b == decision_body(authority, grant, b["choice"]), "terminal decision does not bind the stored grant"
    )
    return b["choice"]


def verify_intent(authority, terms, choice, body):
    check(choice in ("use", "return"), "no authenticated destination decision; hold escrow")
    recipient = terms["beneficiary"] if choice == "use" else terms["sponsor"]
    check(
        body["chain_id"] == authority["chain_id"]
        and body["actor"] == terms["vault"]
        and body["kind"] == "transfer"
        and body["nonce"] == 0
        and body["policy_version"] == 1
        and body["payload"] == {"to": recipient, "amount": terms["principal"], "fee": terms["fee"]},
        "vault intent differs from the authorized destination or amount",
    )


class Journal:
    """The private signer opens its existing durable database. Archive readers receive no keys."""

    def __init__(self, directory, role, authority, genesis, backend, *, create=False):
        self.directory, self.role, self.authority, self.genesis, self.backend = (
            directory,
            role,
            authority,
            genesis,
            backend,
        )
        self.db = connect(
            (directory / "journal.sqlite").resolve().as_uri() + ("?mode=rwc" if create else "?mode=rw"),
            uri=True,
            isolation_level=None,
        )
        self.db.execute("PRAGMA synchronous=FULL")
        if create:
            with self.transaction():
                self.db.execute(
                    "CREATE TABLE config(role TEXT PRIMARY KEY, authority TEXT NOT NULL, epoch INTEGER NOT NULL)"
                )
                self.db.execute("CREATE TABLE lot(id TEXT PRIMARY KEY, grant BLOB NOT NULL, decision BLOB)")
                self.db.execute("INSERT INTO config VALUES(?,?,1)", (role, pin("authority", authority)))
        check(
            self.db.execute("SELECT role,authority FROM config").fetchall()
            == [(role, pin("authority", authority))],
            "durable journal belongs to another role or authority",
        )

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def close(self):
        self.db.close()

    def enabled(self):
        return self.db.execute("SELECT epoch FROM config").fetchone()[0] == 2

    def row(self, op):
        record = self.db.execute("SELECT grant,decision FROM lot WHERE id=?", (op,)).fetchone()
        check(record is not None, "allocation has no authenticated durable grant")
        return loads(record[0]), None if record[1] is None else loads(record[1])

    def record_grant(self, op, grant):
        old = self.db.execute("SELECT grant FROM lot WHERE id=?", (op,)).fetchone()
        if old:
            existing = loads(old[0])
            check(existing["body"] == grant["body"], "conflicting allocation for an existing operation")
            return existing
        self.db.execute("INSERT INTO lot(id,grant) VALUES(?,?)", (op, canonical(grant)))
        return grant

    def store_decision(self, op, choice, decision):
        g, prior = self.row(op)
        if prior:
            check(
                prior["body"]["choice"] == choice and prior["body"] == decision["body"],
                "conflicting durable decision",
            )
            return prior
        check(
            decision["body"] == decision_body(self.authority, g, choice),
            "decision does not bind the allocation",
        )
        self.db.execute("UPDATE lot SET decision=? WHERE id=?", (canonical(decision), op))
        return decision

    def execute(self, command, data):
        if command == "state":
            return journal_state(self.db)
        if command == "enable":
            verify_epoch(self.backend, self.genesis, self.authority, data["certificate"])
            with self.transaction():
                self.db.execute("UPDATE config SET epoch=2")
            return True
        if command == "issue":
            check(self.role == SOURCE, "only the origin issues a grant")
            terms = term(self.authority, data["op"])
            check(terms["version"] == 1 or self.enabled(), "origin lacks governed version")
            verify_funding(self.genesis, self.authority, terms, data["funding"], data["seals"], self.backend)
            body = grant_body(
                self.authority, terms, data["funding"], pin("epoch", epoch_body(self.authority))
            )
            with self.transaction():
                check(self.role == terms["source"], "unsupported origin")
                keys = wallet.load_wallet(self.directory / "identity.json", self.backend)
                return self.record_grant(terms["id"], signed(self.backend, keys, "grant", body))
        if command == "receive_grant":
            check(self.role == DEST, "only the authorized destination receives a grant")
            op = verify_grant(
                self.genesis, self.authority, data["packet"], data["seals"], self.enabled(), self.backend
            )
            with self.transaction():
                return self.record_grant(op, data["packet"])
        if command == "choose":
            check(self.role == DEST, "only the destination decides local exclusive use or return")
            with self.transaction():
                g, prior = self.row(data["op"])
                b = decision_body(self.authority, g, data["choice"])
                if prior:
                    check(prior["body"] == b, "conflicting durable decision")
                    return prior
                keys = wallet.load_wallet(self.directory / "identity.json", self.backend)
                decision = signed(self.backend, keys, "decision", b)
                return self.store_decision(data["op"], data["choice"], decision)
        if command == "receive_decision":
            check(self.role == SOURCE, "only the origin consumes a destination decision")
            op = data["packet"]["body"]["op"]
            with self.transaction():
                g, _ = self.row(op)
                choice = verify_decision(self.authority, g, data["packet"], self.backend)
                return self.store_decision(op, choice, data["packet"])
        if command == "cosign":
            op = data["op"]
            g, d = self.row(op)
            check(d is not None, "no durable authenticated destination decision; hold escrow")
            choice = verify_decision(self.authority, g, d, self.backend)
            terms, body = term(self.authority, op), data["body"]
            verify_intent(self.authority, terms, choice, body)
            keys = wallet.load_wallet(self.directory / (terms["vault"] + ".json"), self.backend)
            return wallet.sign_message(self.backend, keys, ledger.tx_message(body))
        raise ValueError("unrecognized domain command")


def journal_state(db):
    role, authority, epoch = db.execute("SELECT role,authority,epoch FROM config").fetchone()
    rows = {}
    for op, grant, decision in db.execute("SELECT id,grant,decision FROM lot ORDER BY id"):
        rows[op] = {
            "grant": pin("grant", loads(grant)["body"]),
            "decision": None if decision is None else pin("decision", loads(decision)["body"]),
        }
    view = {"role": role, "authority": authority, "epoch": epoch, "lots": rows}
    return {**view, "journal_pin": pin("journal", view)}


def audit_copy(path, expected):
    with closing(connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as reader:
        reader.execute("PRAGMA trusted_schema=OFF")
        check(reader.execute("PRAGMA quick_check").fetchall() == [("ok",)], "invalid public SQLite snapshot")
        check(
            set(reader.execute("SELECT type,name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"))
            == {("table", "config"), ("table", "lot")},
            "unexpected public SQLite schema",
        )
        view = journal_state(reader)
    check(view["journal_pin"] == expected, "snapshot is stale or substituted; signing remains unavailable")
    return view


def worker(
    pipe, directory, role, authority, genesis, trusted_authority, producer_source, crypto_path, create
):
    from signal import pause
    from qualification.unified_network import StandardCrypto

    validate_authority(authority, trusted_authority, genesis, producer_source)
    store = Journal(
        directory, role, authority, genesis, StandardCrypto(memory_library=crypto_path), create=create
    )
    pipe.send(("ready", store.execute("state", {})))
    try:
        while True:
            cmd, data, barrier = pipe.recv()
            if cmd == "stop":
                return
            try:
                answer = store.execute(cmd, data)
            except (ValueError, KeyError, TypeError) as exc:
                pipe.send(("refused", str(exc)))
                continue
            if barrier:
                # Commit has completed. No outbound decision or signature is handed to the transport.
                pipe.send(("committed", store.execute("state", {})))
                while True:
                    pause()
            pipe.send(("ok", answer))
    finally:
        store.close()
        pipe.close()


class DomainProcess:
    def __init__(self, directory, role, authority, genesis, trusted_authority, producer_source, crypto_path):
        self.args = directory, role, authority, genesis, trusted_authority, producer_source, crypto_path
        self.proc = None
        self.start(create=True)

    def start(self, create=False):
        from multiprocessing import get_context

        ctx = get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.proc = ctx.Process(target=worker, args=(child, *self.args, create))
        self.proc.start()
        child.close()
        return self.receive("ready")

    def receive(self, code):
        check(self.pipe.poll(60), "domain worker failed to reply")
        kind, result = self.pipe.recv()
        if kind == "refused":
            raise ValueError(result)
        check(kind == code, "unexpected domain worker reply")
        return result

    def call(self, cmd, data, *, crash=False):
        from signal import SIGKILL

        self.pipe.send((cmd, data, crash))
        if not crash:
            return self.receive("ok")
        mark = self.receive("committed")
        begin = monotonic_ns()
        self.proc.kill()
        self.proc.join(10)
        check(self.proc.exitcode == -SIGKILL, "domain did not suffer actual SIGKILL")
        self.pipe.close()
        reopened = self.start()
        check(mark == reopened, "post-commit restart lost durable domain state")
        return {
            "signal": "SIGKILL",
            "exit_code": -int(SIGKILL),
            "before": mark,
            "reopened": reopened,
            "signal_to_verified_reopen_ns": monotonic_ns() - begin,
        }

    def close(self):
        if self.proc is not None and self.proc.is_alive():
            self.pipe.send(("stop", {}, False))
            self.proc.join(10)
            if self.proc.is_alive():
                self.proc.kill()
                self.proc.join()
        self.pipe.close()
