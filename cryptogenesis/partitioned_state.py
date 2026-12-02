"""Disk-partitioned observer state. These roots grant no native spending authority."""

from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
import re
import sqlite3

from .codec import canonical, loads
from .sparse_store import SparseStore

PROFILE = "sov.partitioned-records.valueless.v1"
SECTIONS = {"accounts", "contracts", "jobs", "grants", "receipts", "evm", "commissions"}
MAX_ROWS = 128
MAX_RECORD_BYTES = 512 * 1024
OPEN_SHARDS = 8
_PREFIX = (PROFILE + "\0").encode("ascii")
_HEX = re.compile("[0-9a-f]{64}")


def _hash(data):
    return sha256(_PREFIX + data).digest()


def branch(left, right):
    return _hash(b"B" + left + right)


EMPTY = [_hash(b"E")]
for _ in range(256):
    EMPTY.append(branch(EMPTY[-1], EMPTY[-1]))


def _key(section, identity):
    if section not in SECTIONS or type(identity) is not str or not 1 <= len(identity) <= 128:
        raise ValueError("invalid partitioned record identity")
    return _hash(b"K" + canonical([section, identity]))


def _leaf(key, encoded):
    return _hash(b"L" + key + encoded)


def verify(packet, trusted_root, section, identity):
    """Verify presence or absence against an externally retained projection root."""
    if (type(packet) is not dict or set(packet) != {"profile", "section", "identity", "value", "path"}
            or (packet["profile"], packet["section"], packet["identity"]) != (PROFILE, section, identity)):
        raise ValueError("unexpected partitioned proof or identity")
    key = _key(section, identity)
    position = int.from_bytes(key, "big")
    value, path = packet["value"], packet["path"]
    if value is not None and type(value) is not dict:
        raise ValueError("invalid record value")
    if type(path) is not list or len(path) > 256:
        raise ValueError("invalid sparse proof length")
    levels = {}
    previous = -1
    for row in path:
        if type(row) is not list or len(row) != 2:
            raise ValueError("invalid sparse sibling")
        level, sibling = row
        if (type(level) is not int or not previous < level < 256 or type(sibling) is not str
                or not _HEX.fullmatch(sibling) or sibling == EMPTY[level].hex()):
            raise ValueError("invalid sparse sibling order or digest")
        levels[level] = bytes.fromhex(sibling)
        previous = level
    digest = EMPTY[0] if value is None else _leaf(key, canonical(value))
    for level in range(256):
        sibling = levels.get(level, EMPTY[level])
        digest = branch(sibling, digest) if position >> level & 1 else branch(digest, sibling)
    if digest.hex() != trusted_root:
        raise ValueError("partitioned proof differs from retained root")
    return value


class PartitionedState:
    """A content-keyed store with a bounded directory and atomic shard commits.

    Changing the physical partition count during a rebuild preserves every proof
    and the logical root. SQLite's multi-file rollback journal covers both shard
    writes and the directory/progress update under the same writer transaction.
    """

    def __init__(self, directory, *, bits=None):
        self.directory = Path(directory)
        if bits is not None:
            if type(bits) is not int or not 0 <= bits <= 8:
                raise ValueError("partition prefix width must be 0 through 8")
            self.directory.mkdir(parents=True, exist_ok=True)
        index = self.directory / "directory.sqlite3"
        if index.is_symlink():
            raise ValueError("choose a regular physical partition directory")
        if bits is None and not index.is_file():
            raise ValueError("partition directory does not exist")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE" if bits is not None else "BEGIN")
            self._check_tables(db, "main", {"config", "roots", "imports"}, allow_empty=bits is not None)
            db.execute("CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY CHECK(id=1), bits INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS roots (slot INTEGER PRIMARY KEY, digest BLOB NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS imports (id INTEGER PRIMARY KEY CHECK(id=1), cursor BLOB NOT NULL)")
            if bits is not None:
                db.execute("INSERT OR IGNORE INTO config VALUES(1,?)", (bits,))
            selected = db.execute("SELECT bits FROM config WHERE id=1").fetchone()
            if selected is None or type(selected[0]) is not int or not 0 <= selected[0] <= 8:
                raise ValueError("partition directory has no valid geometry")
            self.bits = selected[0]
            if bits is not None and bits != self.bits:
                raise ValueError("partition layout differs from existing directory")

    def _connect(self):
        db = sqlite3.connect(self.directory / "directory.sqlite3", isolation_level=None, timeout=30)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            self._journal(db, "main")
        except BaseException:
            db.close()
            raise
        return db

    @staticmethod
    def _journal(db, schema):
        # Multi-file atomic commit requires rollback journaling and durable sync
        # for every participant, including the non-temporary main database.
        if db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0] != "delete":
            raise ValueError("partitioned state requires rollback journals")
        db.execute(f"PRAGMA {schema}.synchronous=FULL")

    @staticmethod
    def _check_tables(db, schema, wanted, *, allow_empty):
        # Reject foreign stores, triggers and partial schemas before any write.
        items = db.execute(f"SELECT type,name FROM {schema}.sqlite_master WHERE name NOT GLOB 'sqlite_*' LIMIT 4")
        objects = set(items)
        if objects != {("table", name) for name in wanted} and not (allow_empty and not objects):
            raise ValueError("unexpected partition database schema")
        return bool(objects)

    def _slot(self, key):
        return key[0] >> (8 - self.bits)

    def _directory_levels(self, db):
        roots = [EMPTY[256 - self.bits]] * (1 << self.bits)
        for slot, digest in db.execute("SELECT slot,digest FROM roots"):
            if not 0 <= slot < len(roots) or type(digest) is not bytes or len(digest) != 32:
                raise ValueError("corrupt partition directory entry")
            roots[slot] = digest
        levels = [roots]
        while len(roots) > 1:
            roots = [branch(roots[i], roots[i + 1]) for i in range(0, len(roots), 2)]
            levels.append(roots)
        return levels

    @contextmanager
    def _session(self, slots, *, write):
        if len(slots) > OPEN_SHARDS:
            raise ValueError("too many distinct shards in one operation")
        with closing(self._connect()) as db:
            stores, attached = {}, {}
            for index, slot in enumerate(sorted(slots)):
                schema = f"shard{index}"
                file = self.directory / f"records-{slot:02x}.sqlite3"
                if file.is_symlink():
                    raise ValueError("partition files must be regular local files")
                if not write and not file.is_file():
                    continue
                db.execute(f"ATTACH DATABASE ? AS {schema}", (str(file),))
                self._journal(db, schema)
                attached[slot] = schema
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                for slot, schema in attached.items():
                    populated = self._check_tables(db, schema, {"sparse_nodes", "sparse_head", "names"}, allow_empty=True)
                    if not write and not populated:
                        # A rolled-back first insert may leave an empty SQLite file.
                        # The directory commitment below must independently agree.
                        continue
                    stores[slot] = SparseStore(db, branch, EMPTY, schema=schema, initialize=write)
                    if write:
                        db.execute(f"""CREATE TABLE IF NOT EXISTS {schema}.names (
                            section TEXT NOT NULL, identity TEXT NOT NULL, key BLOB NOT NULL,
                            PRIMARY KEY(section, identity)) WITHOUT ROWID""")
                levels = self._directory_levels(db)
                for slot in slots:
                    actual = stores[slot].subtree(256 - self.bits) if slot in stores else EMPTY[256 - self.bits]
                    if actual != levels[0][slot]:
                        raise ValueError("physical shard differs from directory commitment")
                yield db, stores, levels
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def root(self):
        with self._session([], write=False) as (_, _, levels):
            return levels[-1][0].hex()

    def cursor(self):
        with self._session([], write=False) as (db, _, _):
            row = db.execute("SELECT cursor FROM imports WHERE id=1").fetchone()
            return loads(row[0]) if row else None

    def append(self, rows, expected_root, *, cursor=None, next_cursor=None):
        """Insert one bounded batch in a qualification store. Always reject overwrites."""
        if type(rows) is not list or len(rows) > MAX_ROWS:
            raise ValueError("partitioned write exceeds record budget")
        keyed = []
        total = 0
        for section, identity, value in rows:
            if type(value) is not dict:
                raise ValueError("partitioned values must be objects")
            key, encoded = _key(section, identity), canonical(value)
            if len(encoded) > MAX_RECORD_BYTES:
                raise ValueError("record exceeds the portable proof byte budget")
            total += len(encoded)
            if total > 2 * 1024 * 1024:
                raise ValueError("partitioned write exceeds byte budget")
            keyed.append((self._slot(key), key, encoded, section, identity))
        with self._session({row[0] for row in keyed}, write=True) as (db, stores, levels):
            if levels[-1][0].hex() != expected_root:
                raise ValueError("stale partitioned root")
            row = db.execute("SELECT cursor FROM imports WHERE id=1").fetchone()
            saved = loads(row[0]) if row else None
            if saved != cursor or (saved is not None and saved["complete"]):
                raise ValueError("stale import cursor or sealed projection")
            schemas = {slot: f"shard{i}" for i, slot in enumerate(sorted(stores))}
            for slot, key, encoded, section, identity in keyed:
                stores[slot].put(key, encoded, _leaf(key, encoded))
                db.execute(f"INSERT INTO {schemas[slot]}.names VALUES(?,?,?)", (section, identity, key))
            for slot, store in stores.items():
                db.execute("INSERT OR REPLACE INTO roots VALUES(?,?)", (slot, store.subtree(256 - self.bits)))
            if next_cursor is not None:
                db.execute("INSERT OR REPLACE INTO imports VALUES(1,?)", (canonical(next_cursor),))
            return self._directory_levels(db)[-1][0].hex()

    def proof(self, section, identity, trusted_root):
        key = _key(section, identity)
        slot = self._slot(key)
        with self._session([slot], write=False) as (_, stores, levels):
            if levels[-1][0].hex() != trusted_root:
                raise ValueError("stale partitioned root")
            store = stores.get(slot)
            encoded = store.get(key) if store else None
            path = store.path(key) if store else []
            for offset, level in enumerate(levels[:-1]):
                sibling = level[(slot >> offset) ^ 1]
                depth = 256 - self.bits + offset
                if sibling != EMPTY[depth]:
                    path.append([depth, sibling.hex()])
            packet = {"profile": PROFILE, "section": section, "identity": identity,
                      "value": loads(encoded) if encoded is not None else None, "path": path}
            verify(packet, trusted_root, section, identity)
            return packet

    def discover(self, section, trusted_root, *, slot=0, after="", limit=32):
        """List candidate identities from one physical partition at a retained root.

        The cursor visits a single shard per call, including empty shards.
        Discovery is an index service; proof() authenticates an individual result.
        """
        if (section not in SECTIONS or type(slot) is not int or not 0 <= slot < (1 << self.bits)
                or type(after) is not str or len(after) > 128 or not after.isascii()
                or type(limit) is not int or not 1 <= limit <= 32):
            raise ValueError("invalid partition discovery cursor")
        with self._session([slot], write=False) as (db, stores, levels):
            if levels[-1][0].hex() != trusted_root:
                raise ValueError("stale partitioned root")
            rows = []
            if slot in stores:
                rows = db.execute("""SELECT identity,key FROM shard0.names WHERE section=? AND identity>?
                                  ORDER BY identity LIMIT ?""", (section, after, limit + 1)).fetchall()
            identities = []
            for identity, key in rows[:limit]:
                if _key(section, identity) != key or self._slot(key) != slot:
                    raise ValueError("physical discovery index contains a mismatched identity")
                identities.append(identity)
            if len(rows) > limit:
                next_cursor = {"slot": slot, "after": identities[-1]}
            elif slot + 1 < (1 << self.bits):
                next_cursor = {"slot": slot + 1, "after": ""}
            else:
                next_cursor = None
            return {"root": trusted_root, "section": section, "identities": identities, "next": next_cursor}
