"""IP-free local grant reservation. Bind only after native ownership verification.
Single measured owner host. Restore the same directory across protected windows.
"""
import os
import sqlite3
import time
from contextlib import closing
from hashlib import sha256
from community_h5_policy import check, validate_head, pin
from community_owner_pipe import parse


class GrantGate:
    def __init__(self, directory, *, initialize=False, clock=time.time):
        check(directory.resolve(strict=True)==directory and directory.is_dir()
              and directory.stat().st_uid==os.getuid() and not directory.stat().st_mode & 0o077)
        path=directory/"public-00001.sqlite"
        if initialize:
            os.close(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600))
        check(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1
              and path.stat().st_uid==os.getuid() and not path.stat().st_mode & 0o077)
        self.uri=path.as_uri()+"?mode=rw"
        self.clock=clock
        if initialize:
            with closing(self.connect()) as db:
                db.execute("""CREATE TABLE reservations (
                    nonce INTEGER PRIMARY KEY CHECK(nonce BETWEEN 2 AND 101),
                    account TEXT UNIQUE NOT NULL, request TEXT UNIQUE NOT NULL,
                    accepted INTEGER NOT NULL)""")

    def connect(self):
        db=sqlite3.connect(self.uri,uri=True,timeout=0)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def reconcile(self, head, entries):
        validate_head(head)
        with closing(self.connect()) as db:
            check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
            rows=db.execute("SELECT nonce,account FROM reservations ORDER BY nonce").fetchall()
        check([n for n,_ in rows]==[n for n,_ in entries]==list(range(2,head.state["accounts"]["sponsor"]["nonce"])))
        check(all(a in head.state["accounts"] for _,a in rows))

    def reserve(self, head, wire, verify):
        check(type(wire) is bytes and 0<len(wire)<=131072 and validate_head(head)>0)
        request=parse(wire)
        body=request["body"]
        p=body["payload"]
        acct=p["account"]
        nonce=head.state["accounts"]["sponsor"]["nonce"]
        check(set(request)=={"body","proof"} and body["actor"]=="sponsor"
              and body["chain_id"]==head.chain_id and body["kind"]=="sponsor_account"
              and body["nonce"]==nonce and p["amount"]==25 and p["fee"]==14
              and acct=="wallet-"+pin(p["policy"])[:40] and acct not in head.state["accounts"])
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            count,last=db.execute("SELECT count(*),max(accepted) FROM reservations").fetchone()
            check(count==nonce-2 and (last is None or self.clock()>=last+1))
            check(not db.execute("SELECT 1 FROM reservations WHERE account=? OR nonce=?",(acct,nonce)).fetchone())
            check(verify(head,wire) is True)
            db.execute("INSERT INTO reservations VALUES (?,?,?,?)",
                       (nonce,acct,sha256(wire).hexdigest(),int(self.clock())))
        return True
