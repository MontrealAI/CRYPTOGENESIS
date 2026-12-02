"""Private local delivery of unsigned proposals to the wallet review screen."""

from argparse import ArgumentParser
from pathlib import Path
import sqlite3
import sys

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, MAX_TRANSACTIONS, _identifier, _integer, _object
from cryptogenesis.wallet_storage import private_directory

from . import native, native_sdk


TRANSPORT = "frontier.native-job-handoff.v1"
LIMIT = native_sdk.MAX_HANDOFF


def _envelope(value):
    if type(value) is dict and value.get("schema") == TRANSPORT:
        _object(value, {"schema", "document"}, "protected handoff")
        document = value["document"]
        if type(document) is not str or len(document) > LIMIT:
            raise LedgerError("protected handoff exceeds its byte limit")
        value = loads(document)
    request = _object(value, {"proposal", "simulation", "authority"}, "local unsigned handoff")
    proposal = _object(request["proposal"], {"schema", "chain_id", "actor", "payload"}, "unsigned proposal")
    head = _object(request["simulation"], {"head", "height", "chain_id", "input", "execution"}, "proposal preview")
    _object(proposal["payload"], {"action", "input", "fee"}, "unsigned Compute payload")
    if (request["authority"] != "unsigned-only" or proposal["schema"] != native_sdk.HANDOFF
            or head["chain_id"] != proposal["chain_id"]):
        raise LedgerError("handoff is outside the unsigned wallet scope")
    _identifier(proposal["actor"], "proposal principal")
    _identifier(proposal["payload"]["action"], "wallet proposal action")
    native.commitment(head["chain_id"])
    native.commitment(head["head"])
    _integer(head["height"], label="proposal height")
    if len(canonical(request)) > LIMIT:
        raise LedgerError("unsigned handoff exceeds its byte limit")
    return request


class Inbox:
    """An optional local inbox. Files here grant neither signing nor submission."""

    def __init__(self, folder):
        root = private_directory(folder, "handoff inbox requires an explicitly selected private directory")
        path = root / "handoff.sqlite3"
        if path.is_symlink():
            raise LedgerError("handoff database cannot be a symbolic link")
        self.db = sqlite3.connect(path)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("""CREATE TABLE IF NOT EXISTS proposals (
                id TEXT PRIMARY KEY, chain TEXT NOT NULL, tip TEXT NOT NULL,
                height INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, data BLOB NOT NULL
            )""")
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def deliver(self, value):
        value = _envelope(value)
        proposal, head = value["proposal"], value["simulation"]
        identity = digest("local-unsigned-wallet-handoff-v1", value)
        row = (identity, head["chain_id"], head["head"], head["height"], proposal["actor"],
               proposal["payload"]["action"], canonical(value))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            known = self.db.execute("SELECT data FROM proposals WHERE id=?", (identity,)).fetchone()
            if known is not None:
                if known[0] != row[-1]:
                    raise LedgerError("stored proposal differs from its fingerprint")
                return identity
            if self.db.execute("SELECT count(*) FROM proposals").fetchone()[0] >= MAX_TRANSACTIONS:
                raise LedgerError("the private proposal inbox is full")
            self.db.execute("INSERT INTO proposals VALUES (?,?,?,?,?,?,?)", row)
        return identity

    def list_current(self, ledger, actor):
        actor = _identifier(actor, "selected wallet account")
        with self.db:
            self.db.execute("DELETE FROM proposals WHERE chain=? AND height<?", (ledger.chain_id, ledger.height))
            records = self.db.execute("""SELECT id,action FROM proposals
                WHERE chain=? AND height=? AND actor=? AND tip=? ORDER BY id""",
                (ledger.chain_id, ledger.height, actor, ledger.tip)).fetchall()
        return [{"id": identity, "action": action} for identity, action in records]

    def proposal(self, ledger, actor, identity):
        row = self.db.execute("SELECT data FROM proposals WHERE id=?", (native.commitment(identity),)).fetchone()
        if row:
            value = _envelope(loads(row[0]))
            head, proposal = value["simulation"], value["proposal"]
            if (digest("local-unsigned-wallet-handoff-v1", value) == identity
                    and (head["chain_id"], head["head"], head["height"], proposal["actor"])
                    == (ledger.chain_id, ledger.tip, ledger.height, actor)):
                return proposal
        raise LedgerError("the inbox proposal is absent, stale, or for a different network or account")

    def dismiss(self, ledger, actor, identity):
        self.proposal(ledger, actor, identity)
        with self.db:
            self.db.execute("DELETE FROM proposals WHERE id=?", (identity,))


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--inbox", required=True, type=Path)
    parser.add_argument("input", metavar="PROPOSAL", help="unsigned handoff file or - for standard input")
    args = parser.parse_args(argv)
    if args.input == "-":
        raw = sys.stdin.buffer.read(LIMIT + 1)
    else:
        with Path(args.input).open("rb") as source:
            raw = source.read(LIMIT + 1)
    if len(raw) > LIMIT:
        parser.error("handoff exceeds the byte limit")
    with Inbox(args.inbox) as inbox:
        print(inbox.deliver(loads(raw)))


if __name__ == "__main__":
    main()
