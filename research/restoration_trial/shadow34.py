"""Offline accounting oracle for disposable claims. No authority or external I/O.

Inputs to enroll, monitor and the evidence book are controlled by the TEST harness.
The book is an exact allow-list, never an oracle for actual external facts.
"""
from dataclasses import dataclass
from contextlib import closing
import sqlite3


def require(ok, why):
    if not ok:
        raise ValueError(why)


@dataclass(frozen=True)
class Event:
    origin: str
    sequence: int
    capability: str
    version: int
    delegate: str
    method: str
    owner: str
    units: int
    fee: int
    expiry: int


def open_book(path, origin, backing):
    require(type(backing) is int and backing > 0 and origin, "invalid fixture")
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE pool(origin TEXT PRIMARY KEY, free INTEGER CHECK(free>=0));
        CREATE TABLE scopes(name TEXT PRIMARY KEY, version INTEGER, owner TEXT, remaining INTEGER,
                            expiry INTEGER, active INTEGER);
        CREATE TABLE delegates(name TEXT, version INTEGER, delegate TEXT, PRIMARY KEY(name,version,delegate));
        CREATE TABLE claims(name TEXT, owner TEXT, units INTEGER CHECK(units>=0), PRIMARY KEY(name,owner));
        CREATE TABLE receipts(seq INTEGER PRIMARY KEY, name TEXT, version INTEGER, delta INTEGER, fee INTEGER);
        """)
        db.execute("INSERT INTO pool VALUES(?,?)", (origin, backing))


def enroll(db, name, version, owner, delegates, ceiling, expiry, evaluator):
    # No automatic renewal or budget reset. An upgrade can only narrow unspent exposure.
    require(evaluator and evaluator not in {*delegates, owner} and delegates, "evaluation")
    require(all(type(x) is int and x > 0 for x in (ceiling, version, expiry)), "terms")
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT version,owner,remaining,expiry FROM scopes WHERE name=?", (name,)).fetchone()
        if old:
            require(version == old[0]+1 and owner == old[1] and ceiling <= old[2] and expiry <= old[3],
                    "scope expansion")
        else:
            require(version == 1, "initial version")
        db.execute("INSERT OR REPLACE INTO scopes VALUES(?,?,?,?,?,1)", (name, version, owner, ceiling, expiry))
        db.executemany("INSERT INTO delegates VALUES(?,?,?)", [(name, version, d) for d in delegates])


def contain(db, name):
    with db:
        require(db.execute("UPDATE scopes SET active=0 WHERE name=?", (name,)).rowcount == 1, "scope")


def apply(db, event, height, evidence):
    e = event
    require(all(type(i) is int and i > 0 for i in
                (height, e.version, e.sequence, e.units, e.fee, e.expiry)), "amount or height")
    require(evidence.get(e.sequence) == e and e.method in ("issue", "redeem"), "evidence or method")
    with db:
        db.execute("BEGIN IMMEDIATE")
        origin, free = db.execute("SELECT origin,free FROM pool").fetchone()
        require(origin == e.origin and height <= e.expiry, "origin or stale")
        args = e.capability, e.version, e.delegate
        require(db.execute("SELECT 1 FROM delegates WHERE name=? AND version=? AND delegate=?", args).fetchone(),
                "delegate")
        gross = e.units + e.fee
        require(db.execute("""UPDATE scopes SET remaining=remaining-? WHERE name=? AND version=?
                       AND owner=? AND active=1 AND expiry>=? AND remaining>=?""",
                           (gross, e.capability, e.version, e.owner, height, gross)).rowcount == 1, "scope")
        delta = e.units if e.method == "issue" else -e.units
        require(free >= delta, "backing")
        db.execute("UPDATE pool SET free=free-?", (delta,))
        db.execute("INSERT OR IGNORE INTO claims VALUES(?,?,0)", (e.capability, e.owner))
        require(db.execute("UPDATE claims SET units=units+? WHERE name=? AND owner=? AND units>=?",
                           (delta, e.capability, e.owner, -delta)).rowcount == 1, "claim")
        db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)", (e.sequence, e.capability, e.version, delta, e.fee))
