"""Offline TEST qualification. Caller must authenticate history before reconciliation."""
import hashlib
import json
import re

def require(condition):
    if not condition:
        raise ValueError('Grant verification failed')

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def provision(db,chain):
    require(re.fullmatch(r'[0-9a-f]{96}:[0-9a-f]{96}',chain))
    with db:
        db.execute('CREATE TABLE control(id INTEGER PRIMARY KEY CHECK(id=1),chain TEXT NOT NULL,paused INTEGER NOT NULL CHECK(paused IN (0,1)))')
        db.execute('CREATE TABLE intents(account TEXT PRIMARY KEY,policy TEXT UNIQUE NOT NULL,tx TEXT UNIQUE NOT NULL,t INTEGER NOT NULL,height INTEGER)')
        db.execute('INSERT INTO control VALUES(1,?,1)',(chain,))

def pause(db,flag):
    require(type(flag) is bool)
    with db:
        require(db.execute('UPDATE control SET paused=? WHERE id=1',(int(flag),)).rowcount==1)

def stage(db,chain,body,tx,now):
    """Persist an already validated immutable transaction ID before any delivery."""
    require(type(now) is int and now>=0 and re.fullmatch(r'[0-9a-f]{64}',tx))
    p=body['payload']
    require(body['kind']=='sponsor_account' and body['actor']=='sponsor')
    require(p['amount']==100 and p['fee']==14 and body['chain_id']==chain)
    key=(p['account'],digest(p['policy']),tx)
    with db:
        db.execute('BEGIN IMMEDIATE')
        expected,paused=db.execute('SELECT chain,paused FROM control WHERE id=1').fetchone()
        require(chain==expected)
        old=db.execute('SELECT account,policy,tx,height FROM intents WHERE account=? OR policy=? OR tx=?',key).fetchall()
        if old:
            require(len(old)==1 and old[0][:3]==key)
            return 'PENDING' if old[0][3] is None else 'VERIFIED'
        count,last,day,pending=db.execute('SELECT count(*),max(t),sum(t>?),sum(height IS NULL) FROM intents',(now-86400,)).fetchone()
        if paused or pending or count>=80 or (day or 0)>=10 or (count and now-last<60):
            return 'HOLD'
        db.execute('INSERT INTO intents VALUES(?,?,?,?,NULL)',(*key,now))
        return 'STAGED'

def reconcile(db,chain,rows):
    """Rows must be a complete prefix returned by native replay under trusted pins."""
    with db:
        db.execute('BEGIN IMMEDIATE')
        require(db.execute('SELECT chain FROM control WHERE id=1').fetchone()==(chain,))
        hits={}
        for h,row in enumerate(rows,1):
            require(sum(a[0] for a in row['accounts'].values())==10000)
            for tx in row['ids']:
                require(tx not in hits)
                hits[tx]=h
        for tx,height in db.execute('SELECT tx,height FROM intents').fetchall():
            if height is not None:
                require(hits.get(tx)==height)
            elif tx in hits:
                db.execute('UPDATE intents SET height=? WHERE tx=?',(hits[tx],tx))
