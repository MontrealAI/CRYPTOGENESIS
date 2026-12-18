"""Offline TEST sponsor precharge. No keys, transactions, network or signing."""
import re
import sqlite3

def reserve(db, account_hash, policy_hash, *, now):
    """Trusted sponsor supplies a single persistent DB and verified UTC seconds.
    Only RESERVED can enter the separate native signer. Never resubmit on PENDING.
    """
    if type(now) is not int or now<0 or not all(re.fullmatch('[0-9a-f]{64}',x)
                                                for x in [account_hash,policy_hash]):
        raise ValueError('invalid precharge')
    db.execute('BEGIN IMMEDIATE')
    try:
        count,last=db.execute('SELECT count(*), max(t) FROM grants').fetchone()
        if db.execute('SELECT 1 FROM grants WHERE account=? OR policy=?',
                      (account_hash,policy_hash)).fetchone():
            result='PENDING_RECONCILE'
        elif count>=80 or (last is not None and now<last+60):
            result='HOLD'
        elif db.execute('SELECT count(*) FROM grants WHERE t>?',(now-86400,)).fetchone()[0]>=10:
            result='HOLD'
        else:
            db.execute('INSERT INTO grants VALUES(?,?,?)',(account_hash,policy_hash,now))
            result='RESERVED'
        db.commit()
        return result
    except BaseException:
        db.rollback()
        raise

if __name__=='__main__':
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path=d+'/test.db'
        con=sqlite3.connect(path)
        con.execute('CREATE TABLE grants(account TEXT PRIMARY KEY,policy TEXT UNIQUE NOT NULL,t INTEGER NOT NULL)')
        def check(i,t,result,j=None):
            got=reserve(con,format(i,'064x'),format(500+(i if j is None else j),'064x'),now=t)
            if got!=result:
                raise RuntimeError(got)
        check(0,0,'RESERVED')
        con.close()
        con=sqlite3.connect('file:'+path+'?mode=rw',uri=True)
        check(0,60,'PENDING_RECONCILE')
        check(1,60,'PENDING_RECONCILE',0)
        check(1,59,'HOLD')
        for i in range(1,80):
            check(i,(i//10)*86400+(i%10)*60,'RESERVED')
            if i%10==9:
                check(i+1,(i//10)*86400+600,'HOLD')
        check(80,9*86400,'HOLD')
        print('PASS restart, duplicate, reused policy, spacing, rolling window, lifetime')
        con.close()
