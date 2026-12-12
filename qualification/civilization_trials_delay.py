"""Disconnected-domain research with bounded windows and durable toy grants.

The local SQLite files are the two authoritative model states, not network
credentials. Messages cannot be used on any native signing or payment route.
"""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import sha256


def _positive(value, *, minimum=1):
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValueError("invalid bounded quantity")
    return value


def contact(queued, *, opens_ms, closes_ms, bits_s, propagation_ms, storage_bytes):
    """Serialize FIFO messages wholly inside a directed contact window."""
    _positive(opens_ms, minimum=0)
    _positive(closes_ms, minimum=opens_ms + 1)
    _positive(propagation_ms, minimum=0)
    _positive(bits_s)
    _positive(storage_bytes)
    if type(queued) is not list or len(queued) > 4096 or sum(map(_positive, queued)) > storage_bytes:
        raise ValueError("contact queue exceeds the storage reservation")
    cursor = opens_ms
    sent = []
    for size in queued:
        finish = cursor + (size * 8000 + bits_s - 1) // bits_s
        if finish > closes_ms:
            break
        sent.append({"bytes": size, "start_ms": cursor, "arrival_ms": finish + propagation_ms})
        cursor = finish
    return {"sent": sent, "pending": queued[len(sent):], "capacity_bytes": (closes_ms - opens_ms) * bits_s // 8000}


def _label(value):
    if type(value) is not str or not 1 <= len(value) <= 64 or not value.isascii() or not value.isprintable():
        raise ValueError("invalid domain or obligation")
    return value


@contextmanager
def domain(path, name, supply, *, limit=1024):
    """One private lab database per domain. Configuration is fixed at creation."""
    _label(name)
    _positive(supply, minimum=0)
    if _positive(limit) > 100_000:
        raise ValueError("grant count outside the local operating envelope")
    with closing(sqlite3.connect(path, timeout=5)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=EXTRA")
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS domain (id INTEGER PRIMARY KEY CHECK(id=1), "
                       "name TEXT, supply INTEGER, capacity INTEGER)")
            db.execute("INSERT OR IGNORE INTO domain VALUES (1,?,?,?)", (name, supply, limit))
            if _config(db) != (name, supply, limit):
                raise ValueError("domain configuration changed")
            db.execute("CREATE TABLE IF NOT EXISTS grants (id TEXT PRIMARY KEY, amount INTEGER NOT NULL, "
                       "packet BLOB NOT NULL, closed BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS decisions (source TEXT, id TEXT, packet BLOB NOT NULL, "
                       "PRIMARY KEY(source,id))")
        yield db


def _config(db):
    return db.execute("SELECT name, supply, capacity FROM domain WHERE id=1").fetchone()


def balances(source):
    row = source.execute(
        "SELECT supply, COALESCE((SELECT SUM(amount) FROM grants WHERE closed IS NULL),0),"
        "COALESCE((SELECT SUM(amount) FROM grants WHERE closed='USE'),0) FROM domain WHERE id=1"
    ).fetchone()
    supply, held, paid = row
    if held + paid > supply:
        raise ValueError("toy principal mismatch")
    return {"source": supply - held - paid, "recipient": paid, "held": held}


def grant(source, target, identity, amount, *, profile=1):
    """The row is both the reserved principal and the durable outbound intent."""
    name, _, limit = _config(source)
    if _label(target) == name or _positive(profile) not in (1, 2):
        raise ValueError("unsupported domain or profile")
    key = _label(identity)
    packet = canonical({"source": name, "target": target, "id": key, "amount": _positive(amount),
                        "profile": profile, "asset": "toy"})
    with source:
        source.execute("BEGIN IMMEDIATE")
        prior = source.execute("SELECT packet FROM grants WHERE id=?", (key,)).fetchone()
        if prior is not None:
            if prior[0] != packet:
                raise ValueError("conflicting grant")
            return packet
        if source.execute("SELECT count(*) FROM grants").fetchone()[0] >= limit:
            raise ValueError("outbox full")
        if balances(source)["source"] < amount:
            raise ValueError("insufficient unreserved units")
        source.execute("INSERT INTO grants VALUES (?,?,?,NULL)", (key, amount, packet))
    return packet


def _read(db, query, args):
    row = db.execute(query, args).fetchone()
    if row is None:
        raise ValueError("missing prior disposition")
    return row[0]


def decide(destination, source, packet, choice):
    """Read a delivered grant against the source model. Persist one decision."""
    record = loads(packet)
    name, _, limit = _config(destination)
    if record["target"] != name or choice not in ("USE", "RETURN"):
        raise ValueError("wrong destination or action")
    key = (_config(source)[0], _label(record["id"]))
    if _read(source, "SELECT packet FROM grants WHERE id=?", key[1:]) != packet:
        raise ValueError("grant differs from original model intent")
    result = canonical({"grant": sha256(packet), "id": record["id"], "decision": choice,
                        "profile": record["profile"]})
    with destination:
        destination.execute("BEGIN IMMEDIATE")
        prior = destination.execute("SELECT packet FROM decisions WHERE source=? AND id=?", key).fetchone()
        if prior is not None:
            if prior[0] != result:
                raise ValueError("conflicting destination decision")
            return result
        if destination.execute("SELECT count(*) FROM decisions").fetchone()[0] >= limit:
            raise ValueError("inbox full")
        destination.execute("INSERT INTO decisions VALUES (?,?,?)", (*key, result))
    return result


def reconcile(source, destination, evidence, *, profiles=(1, 2)):
    """Apply a delivered decision exactly once, only against matching retained state."""
    record = loads(evidence)
    identity = _label(record["id"])
    source_name = _config(source)[0]
    target = _config(destination)[0]
    if _read(destination, "SELECT packet FROM decisions WHERE source=? AND id=?",
             (source_name, identity)) != evidence:
        raise ValueError("unrecognized decision")
    with source:
        source.execute("BEGIN IMMEDIATE")
        packet, closed = source.execute("SELECT packet,closed FROM grants WHERE id=?", (identity,)).fetchone() or (None, None)
        if packet is None or sha256(packet) != record["grant"] or loads(packet)["target"] != target:
            raise ValueError("unknown grant")
        if record["profile"] not in profiles or loads(packet)["profile"] != record["profile"]:
            raise ValueError("unsupported historical profile")
        if record["decision"] not in ("USE", "RETURN") or closed not in (None, record["decision"]):
            raise ValueError("incompatible closure")
        if closed is None:
            source.execute("UPDATE grants SET closed=? WHERE id=?", (record["decision"], identity))
        return balances(source)


def rehearse():
    with TemporaryDirectory() as tmp:
        origin, remote = Path(tmp) / "origin.db", Path(tmp) / "remote.db"
        with domain(origin, "origin", 100) as a, domain(remote, "remote", 0) as b:
            outgoing = grant(a, "remote", "job-1", 40)
            proof = decide(b, a, outgoing, "USE")
            pending = balances(a)
        with domain(origin, "origin", 100) as a, domain(remote, "remote", 0) as b:
            # Reconnect from durable outboxes and ensure retry is idempotent.
            recovered = _read(b, "SELECT packet FROM decisions WHERE source=? AND id=?", ("origin", "job-1"))
            settled = reconcile(a, b, recovered)
            if proof != recovered or reconcile(a, b, proof) != settled:
                raise ValueError("recovery replay differs")
    windows = [contact([65536, 65536], opens_ms=0, closes_ms=120_000, bits_s=8000,
                       propagation_ms=lag, storage_bytes=131072) for lag in (50, 500_000, 15_000_000)]
    return {"contact_windows": windows, "before_reconnect": pending, "after_replay": settled,
            "scope": "Separate simulated directed links and SQLite principal recovery, no financial effects"}
