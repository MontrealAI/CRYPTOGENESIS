"""Durable disposable public proof CAS. No listener, private input or signing."""
from contextlib import closing
import sqlite3
from time import time

from cryptogenesis.codec import loads
from public_visitor_admission import digest, require
from public_visitor_application import CID, raw_cid
from public_visitor_snapshot import PublicVisitorSnapshot

COLLECTIONS = ("seals", "receipts", "checkpoints")


class PublicVisitorProofStore:
    """Writes only publicly scoped proofs accepted by the exact stock producer.

    An independently fresh capture must be verified before opening reads after
    each process restart. Archived roots are not current authority. They must
    replay on the certified lineage before an old CID is returned.
    """
    def __init__(self, path, *, producer, expected_scope_sha256, enabled=False):
        require(enabled is True and type(producer) is PublicVisitorSnapshot
                and digest(producer.scope) == expected_scope_sha256)
        self.path = path
        self.producer = producer
        self.scope = expected_scope_sha256
        self.current = None
        with closing(self._open()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS scope (id INTEGER PRIMARY KEY CHECK (id=1), pin TEXT NOT NULL)")
            db.execute("INSERT OR IGNORE INTO scope VALUES (1,?)", (self.scope,))
            self._check_scope(db)
            db.execute("CREATE TABLE IF NOT EXISTS objects (cid TEXT PRIMARY KEY, payload BLOB NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS generations (cid TEXT PRIMARY KEY, feed BLOB NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS members (generation TEXT NOT NULL, cid TEXT NOT NULL, PRIMARY KEY (generation,cid))")
            db.execute("CREATE INDEX IF NOT EXISTS members_cid ON members(cid)")
            db.execute("CREATE TABLE IF NOT EXISTS current (id INTEGER PRIMARY KEY CHECK (id=1), generation TEXT NOT NULL)")

    def _open(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _check_scope(self, db):
        require(digest(self.producer.scope) == self.scope
                and db.execute("SELECT pin FROM scope WHERE id=1").fetchone() == (self.scope,))

    def _blob(self, db, cid):
        require(type(cid) is str and CID.fullmatch(cid))
        row = db.execute("SELECT payload FROM objects WHERE cid=?", (cid,)).fetchone()
        require(row is not None and type(row[0]) is bytes and raw_cid(row[0]) == cid)
        return row[0]

    def _load_generation(self, db, generation, *, horizon):
        row = db.execute("SELECT feed FROM generations WHERE cid=?", (generation,)).fetchone()
        require(row is not None and type(row[0]) is bytes)
        feed = row[0]
        item, = loads(feed)["entries"]
        n = item["height"]
        require(item["cid"] == generation and type(n) is int and 0 < n <= len(horizon))
        addr, p = generation, None
        chunks = []
        for step in range(n, 0, -1):
            obj = loads(self._blob(db, addr))
            require(set(obj) == {"profile", "height", "previous", "schema", *COLLECTIONS}
                    and obj["schema"] == "node-native-chunk-1" and obj["height"] == step
                    and (p is None or p == obj["profile"]))
            addr, p = obj["previous"], obj["profile"]
            chunks.append(obj)
        require(addr is None)
        captured = {"profile": self._blob(db, p)}
        captured.update({k: tuple(self._blob(db, row[k]) for row in reversed(chunks))
                         for k in COLLECTIONS})
        expected, objects, meta = self.producer._verify_capture(captured, fresh=False)
        require(feed == expected and meta[0] == horizon[:n])
        return feed, objects, meta

    def publish_current(self):
        """Atomically commit independently captured and freshly verified public bytes."""
        feed, objects, meta = self.producer._verify_capture(self.producer.read_certified(), fresh=True)
        item, = loads(feed)["entries"]
        root = item["cid"]
        with closing(self._open()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._check_scope(db)
            current = db.execute("SELECT generation FROM current WHERE id=1").fetchone()
            if self.current is not None:
                require(current == (self.current[0],))
            if current is not None:
                _, _, old_meta = self._load_generation(db, current[0], horizon=meta[0])
                require(old_meta[1] <= meta[1])
            for cid, body in objects.items():
                db.execute("INSERT OR IGNORE INTO objects VALUES (?,?)", (cid, body))
                require(self._blob(db, cid) == body)
                db.execute("INSERT OR IGNORE INTO members VALUES (?,?)", (root, cid))
            db.execute("INSERT OR IGNORE INTO generations VALUES (?,?)", (root, feed))
            require(db.execute("SELECT feed FROM generations WHERE cid=?", (root,)).fetchone() == (feed,))
            db.execute("INSERT INTO current VALUES (1,?) ON CONFLICT(id) DO UPDATE SET generation=excluded.generation",
                       (root,))
        self.current = (root, feed, objects, meta)

    def _checked_current(self, db):
        self._check_scope(db)
        require(self.current is not None)
        root, feed, objects, meta = self.current
        require(int(time()) < meta[2]
                and db.execute("SELECT generation FROM current WHERE id=1").fetchone() == (root,)
                and db.execute("SELECT feed FROM generations WHERE cid=?", (root,)).fetchone() == (feed,))
        return root, feed, objects, meta

    def __call__(self):
        """Current feed/closure, callable at the existing application snapshot boundary."""
        with closing(self._open()) as db, db:
            db.execute("BEGIN")
            _, feed, verified, _ = self._checked_current(db)
            return feed, {cid: self._blob(db, cid) for cid in verified}

    def resolve_verified_cid(self, cid):
        """Return current or historical verified bytes; unknown or damaged CIDs fail closed."""
        with closing(self._open()) as db, db:
            db.execute("BEGIN")
            _, _, verified, meta = self._checked_current(db)
            blob = self._blob(db, cid)
            if cid in verified:
                return blob
            rows = db.execute("SELECT generation FROM members WHERE cid=?", (cid,))
            for (root,) in rows:
                _, objects, historical = self._load_generation(db, root, horizon=meta[0])
                require(historical[1] <= meta[1])
                if cid in objects:
                    return blob
            raise ValueError("no certified public generation contains object")
