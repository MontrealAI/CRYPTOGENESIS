"""Closed TEST accounting model on the existing shadow book. No signing or external authority."""
from dataclasses import dataclass
from contextlib import closing
import sqlite3

from shadow34 import open_book, require


@dataclass(frozen=True)
class Terms:
    work: str
    owner: str
    principal: int
    downstream: int
    fee: int
    through: int
    delegate: str
    version: int

    def gross(self):
        require(all(type(n) is int and n > 0 for n in
                    (self.principal, self.fee, self.through, self.version))
                and type(self.downstream) is int and self.downstream >= 0, "amount")
        return self.principal + self.downstream + self.fee


def create(path, origin, funds, limit):
    require(type(limit) is int and limit > 0, "limit")
    open_book(path, origin, funds)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE mandate(version INTEGER, active INTEGER, remaining INTEGER CHECK(remaining>=0),
                             height INTEGER);
        CREATE TABLE due(work TEXT PRIMARY KEY, owner TEXT, principal INTEGER, downstream INTEGER,
                         fee INTEGER, paid INTEGER, refunded INTEGER, version INTEGER,
                         status TEXT, priority INTEGER UNIQUE);
        """)
        db.execute("INSERT INTO mandate VALUES(1,1,?,0)", (limit,))


def reserve(path, origin, terms, height, approvals, interrupt=False):
    # TEST harness supplies the exact pre-reviewed work and roles, never delegate assertions.
    t = terms
    gross = t.gross()
    require(type(height) is int and height > 0 and height <= t.through, "expired")
    require(type(t) is Terms and approvals.get(t.work) == t and
            t.owner and t.work and t.delegate, "unapproved terms")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        require(db.execute("""UPDATE mandate SET remaining=remaining-?,height=? WHERE
                     active=1 AND version=? AND remaining>=? AND height<=?""",
                     (gross,height,t.version,gross,height)).rowcount, "mandate")
        require(db.execute("UPDATE pool SET free=free-? WHERE origin=? AND free>=?",
                           (gross,origin,gross)).rowcount, "unfunded")
        if interrupt:
            raise InterruptedError
        require(not db.execute("SELECT 1 FROM due WHERE work=?", (t.work,)).fetchone(), "duplicate")
        db.execute("""INSERT INTO due SELECT ?,?,?,?,?,0,0,?,'open',count(*)+1 FROM due""",
                   (t.work,t.owner,t.principal,t.downstream,t.fee,t.version))


def replace(path, predecessor):
    # Freeze new work without touching priority, accrued rights or funds.
    with closing(sqlite3.connect(path)) as db, db:
        require(db.execute("""UPDATE mandate SET version=version+1,active=0
                              WHERE version=? AND active=1""", (predecessor,)).rowcount, "predecessor")


def remedy(path, work, owner, earned, authority):
    # One exact, mutually acknowledged final accounting. The subcontractor and fee stay funded.
    require(type(earned) is int and earned >= 0 and authority.get(work) == (owner, earned),
            "unapproved remedy")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT principal,downstream,fee FROM due
                          WHERE work=? AND owner=? AND status='open'""", (work,owner)).fetchone()
        require(row and earned <= row[0], "invalid release")
        principal, downstream, fee = row
        refund = principal-earned
        db.execute("UPDATE pool SET free=free+?", (refund,))
        db.execute("UPDATE due SET paid=?,refunded=?,status='closed' WHERE work=?",
                   (earned+downstream+fee,refund,work))
        for who, n in ((owner,earned),("supplier",downstream),("collector",fee)):
            db.execute("INSERT INTO claims VALUES(?,?,?)", (work,who,n))
