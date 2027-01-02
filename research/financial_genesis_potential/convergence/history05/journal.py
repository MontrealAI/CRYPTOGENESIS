"""Private TEST host. One durable event stream per machine for voting and execution."""
from .native import *
import sqlite3,fcntl,os
class Journal:
    def __init__(self,path,g,name,crypto,minimum=None,create=False):
        self.directory=Path(path)
        self.lock=(self.directory/'writer').open('ab')
        fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.name=name
        self.l=Ledger(g,crypto)
        self.ballots={}
        self.records=[]
        self.n=0
        self.root=digest('journal-origin',[self.l.chain_id,name])
        self.roots=[self.root]
        db=self.directory/'events.sqlite'
        if create:
            check(not db.exists() and minimum is None,'already enrolled')
        else:
            check(db.is_file() and minimum is not None,'missing journal or floor')
        self.db=sqlite3.connect(db,isolation_level=None)
        self.db.execute('pragma synchronous=FULL')
        self.db.execute('pragma journal_mode=WAL')
        if create:
            self.db.executescript('create table meta(id text); create table e(n integer primary key, data blob, root text);')
            self.db.execute('insert into meta values (?)',(self.root,))
        check(self.db.execute('select id from meta').fetchall()==[(self.root,)],'journal binding')
        check(self.db.execute('pragma integrity_check').fetchone()[0]=='ok','store integrity')
        for n,raw,root in self.db.execute('select n,data,root from e order by n'):
            event=loads(raw)
            check(n==self.n+1 and root==digest('event',[self.root,event]),'event sequence')
            if event['op']=='commit':
                self.l.commit(event['record'])
                self.records.append(event['record'])
                self.ballots.clear()
            else:
                check(event['op']=='ballot' and name in self.l._state['validators'],'journal event')
                req=event['req']
                r,msg,slot,old=self.inspect(req)
                check(old is None,'journal duplicate')
                r.authorize(name,event['sig'],msg)
                self.ballots[slot]=event
            self.mark(root)
        if not create:
            n=minimum['n']
            check(type(n) is int and 0<=n<=self.n and self.roots[n]==minimum['root'],'rollback or divergence')
    def floor(self):return dict(n=self.n,root=self.root)
    def mark(self,root):
        self.n+=1
        self.root=root
        self.roots.append(root)
    def append(self,event,crash=None):
        root=digest('event',[self.root,event])
        self.db.execute('begin immediate')
        try:
            self.db.execute('insert into e values(?,?,?)',(self.n+1,canonical(event),root))
            if crash=='before':os._exit(71)
            self.db.execute('commit')
            if crash=='after':os._exit(72)
        except BaseException:
            self.db.rollback()
            raise
        self.mark(root)
    def inspect(self,req):
        check(set(req)=={'body','round','phase','proof'} and self.name in self.l._state['validators'],'vote request')
        body,n,phase,proof=(req[k] for k in ('body','round','phase','proof'))
        check(type(n) is int and n>=0 and phase in ('prevote','precommit'),'round or phase')
        slot=(n,int(phase=='precommit'))
        r=Context(self.l,body)
        if body['transactions'][0]['body'].get('kind')=='handoff':check(self.name!='V5','outgoing recused')
        value=L.block_id(body)
        msg=DOMAIN+canonical(r.body(n,phase,value))
        if slot in self.ballots:
            old=self.ballots[slot]
            check(canonical(old['req'])==canonical(req),'vote locked')
            return r,msg,slot,old
        check(not self.ballots or slot>max(self.ballots),'round regression')
        if proof is not None:r.proof(proof,'prevote')
        if phase=='precommit':
            check(proof is not None and proof['round']==n,'current prevote required')
        else:
            if proof is not None:check(proof['round']<n,'prior proof required')
            locked=[s for s in self.ballots if s[1]]
            if locked:
                last=max(locked)
                previous=L.block_id(self.ballots[last]['req']['body'])
                if previous!=value:
                    check(proof is not None and last[0]<proof['round']<n,'higher proof required')
        return r,msg,slot,None
    def vote(self,req,keys,crash=None):
        r,msg,slot,old=self.inspect(req)
        if old:return old['sig']
        sig=wallet.sign_message(self.l.crypto,keys,msg)
        r.authorize(self.name,sig,msg)
        e=dict(op='ballot',req=req,sig=sig)
        self.append(e,crash)
        self.ballots[slot]=e
        return sig
    def commit(self,b,crash=None):
        if b.get('body',{}).get('height')==self.l.height and self.records:
            check(canonical(b)==canonical(self.records[-1]),'nonidentical retry')
            return 'already'
        staged=self.l.fork()
        staged.commit(b)
        self.append(dict(op='commit',record=b),crash)
        self.records.append(b)
        self.ballots.clear()
        self.l=staged
        return 'advanced'
    def receipt(self,tx):
        return wallet_sdk.certify(self.records,tx)
