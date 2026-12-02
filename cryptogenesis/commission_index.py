"""Durable, proof-compatible observer index for archived native commissions."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

from . import commission_archive as archive
from .codec import MAX_BYTES, canonical, loads
from .custody import _commitment
from .ledger import LedgerError, _identifier, _integer, _object, block_id
from .sparse_store import SparseStore

MAX_BLOCKS = 32
KINDS = ("job", "work", "receipt", "content")


def _digest(value):
    if type(value) is not str or not archive._HEX.fullmatch(value):
        raise LedgerError("expected a lowercase SHA-256 commitment")
    return value


def _key(kind, identity):
    if kind not in KINDS:
        raise LedgerError("unknown archive record kind")
    checked = _identifier(identity) if kind in ("job", "receipt") else _digest(identity)
    return archive.key(kind, checked)


def verify(packet, kind, identity, expected_root):
    _object(packet, {"kind", "identity", "exists", "value", "path"}, "archive lookup")
    path_key = _key(kind, identity)
    if (packet["kind"], packet["identity"]) != (kind, identity) or type(packet["exists"]) is not bool:
        raise LedgerError("archive lookup must name the requested record")
    value = packet["value"]
    if packet["exists"] != (value is not None):
        raise LedgerError("archive presence and value disagree")
    node = archive.leaf(path_key, value) if packet["exists"] else archive.EMPTY[0]
    if archive._root(path_key, node, archive._levels(packet["path"])) != _digest(expected_root):
        raise LedgerError("archive proof differs from the independently verified root")
    return value


class _Orders:
    def __init__(self, db):
        self.db = db
        db.execute("CREATE TABLE IF NOT EXISTS orders(job TEXT PRIMARY KEY, data BLOB NOT NULL) WITHOUT ROWID")

    def __getitem__(self, job):
        row = self.db.execute("SELECT data FROM orders WHERE job=?", (job,)).fetchone()
        if row is None:
            raise LedgerError("no matching archived commission")
        return loads(row[0])

    def __setitem__(self, job, order):
        self.db.execute("INSERT OR REPLACE INTO orders VALUES(?,?)", (job, canonical(order)))


class DiskIndex(archive.Materializer):
    def __init__(self, db):
        self.db = db
        self.tree = SparseStore(db, archive.branch, archive.EMPTY)
        self.orders = _Orders(db)
        db.execute("""CREATE TABLE IF NOT EXISTS commission_checkpoint(
            id INTEGER PRIMARY KEY CHECK(id=1), chain TEXT, height INTEGER, tip TEXT,
            state_root TEXT, archive_root TEXT)""")

    @property
    def root(self):
        return self.tree.root().hex()

    @contextmanager
    def staged(self):
        self.db.execute("SAVEPOINT preview_archive")
        try:
            yield self
        finally:
            self.db.execute("ROLLBACK TO preview_archive")
            self.db.execute("RELEASE preview_archive")

    def _write(self, records, preview=False):
        if preview:
            with self.staged():
                return self._write(records)
        if not self.db.in_transaction:
            raise LedgerError("archive writes require a transaction")
        paths = []
        for kind, identity, value in records:
            path_key = _key(kind, identity)
            paths.append(self.tree.path(path_key))
            self.tree.put(path_key, canonical(value), archive.leaf(path_key, value))
        return paths

    def prove(self, kind, identity, expected_root):
        self.db.execute("SAVEPOINT read_proof")
        try:
            if self.root != _digest(expected_root):
                raise LedgerError("index has a different archive root")
            path_key = _key(kind, identity)
            raw = self.tree.get(path_key)
            packet = {"kind": kind, "identity": identity, "exists": raw is not None,
                      "value": loads(raw) if raw is not None else None, "path": self.tree.path(path_key)}
            verify(packet, kind, identity, expected_root)
            return packet
        finally:
            self.db.execute("RELEASE read_proof")

    def extend(self, target, read_block):
        """Extend to an independently verified archive checkpoint in one atomic bounded write."""
        fields = ("chain_id", "height", "block_id", "state_root", "archive_root")
        _object(target, set(fields), "certified commission checkpoint")
        chain, height, tip, state, root = (target[k] for k in fields)
        for commitment in (chain, tip, state):
            _commitment(commitment, "native checkpoint")
        _digest(root)
        _integer(height, label="archive checkpoint height")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            last = self.db.execute(
                "SELECT chain,height,tip,state_root,archive_root FROM commission_checkpoint WHERE id=1"
            ).fetchone()
            if last:
                if last[0] != chain or self.root != last[4]:
                    raise LedgerError("checkpoint belongs to a different chain or index")
                if last == (chain, height, tip, state, root):
                    self.db.commit()
                    return
                start, parent = last[1:3]
            else:
                start, parent = 0, chain
                if self.root != archive.EMPTY[256].hex():
                    raise LedgerError("nonempty index lacks a checkpoint")
            if not 0 < height - start <= MAX_BLOCKS and not (last is None and height == 0):
                raise LedgerError("supply a forward checkpoint within the bounded sync window")
            for current in range(start + 1, height + 1):
                body = read_block(current)["body"]
                if (body["chain_id"], type(body["height"]), body["height"], body["parent_hash"]) != (
                        chain, int, current, parent):
                    raise LedgerError("commission block does not extend the retained history")
                parent = block_id(body)
                if current == height and body["state_root"] != state:
                    raise LedgerError("commission checkpoint has a different state root")
                for envelope in body["transactions"]:
                    self.record(envelope, current)
            if (parent, self.root) != (tip, root):
                raise LedgerError("projected history differs from the trusted tip or archive root")
            self.db.execute("INSERT OR REPLACE INTO commission_checkpoint VALUES(1,?,?,?,?,?)",
                            (chain, height, tip, state, root))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise


@contextmanager
def open_index(path):
    path = Path(path)
    if path.is_symlink():
        raise LedgerError("archive database must be a regular file")
    db = sqlite3.connect(path, isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES + 32768)
        yield DiskIndex(db)
    finally:
        db.close()


def checkpoints(folder, pins, output):
    """Stream certified native finality once and derive a sequence of bounded index checkpoints."""
    from qualification.native_history import NativeHistory, seal_reader
    from qualification.unified_network import verify_certified
    from tempfile import TemporaryDirectory
    from .wallet import read_json, write_json

    height = _integer(pins["height"], label="independently trusted height")
    if set(pins) == {"chain_id", "height", "tip", "root"}:
        tip, state = pins["tip"], pins["root"]
    else:
        _object(pins, {"chain_id", "height", "block_id", "state_root"}, "native checkpoint")
        tip, state = pins["block_id"], pins["state_root"]
    _commitment(tip, "terminal block")
    _commitment(state, "terminal state")
    genesis = read_json(folder / "genesis.json")
    if genesis.get(archive.FIELD) != archive.PROFILE:
        raise LedgerError("history did not enroll the commission archive")
    read = seal_reader(folder / "seals")
    chain = NativeHistory(genesis, pins["chain_id"], read, retain_blocks=False).ledger
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    with TemporaryDirectory(dir=output.parent) as temporary:
        ready = Path(temporary) / "checkpoints"
        ready.mkdir()
        for number in range(height + 1):
            if number:
                chain = verify_certified(chain, read(number))
            if number % MAX_BLOCKS == 0 or number == height:
                target = {"chain_id": chain.chain_id, "height": number, "block_id": chain.tip,
                          "state_root": chain.state_commitment(), "archive_root": chain.state["omega_reserve"]["archive"]["root"]}
                write_json(ready / f"{number:020d}.json", target)
        if (chain.tip, chain.state_commitment()) != (tip, state):
            raise LedgerError("certified history differs from the independently trusted checkpoint")
        ready.rename(output)
