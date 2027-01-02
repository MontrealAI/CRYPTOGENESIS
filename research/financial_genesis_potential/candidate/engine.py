"""Single issue-on-acceptance TEST profile, built on the merged public review.
No network or production mode. No new authority is supplied by a local checkpoint.
"""
from pathlib import Path
import sys,hashlib,sqlite3
if not __debug__:raise RuntimeError('Assertions required')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'native'));sys.path.insert(0,str(HERE))
from rehearse import *
from cryptogenesis import node,archive,wallet
from gate import coverage
from basis import source
from enumerate_book import confirm
def identity():
 raw=(HERE/'MANIFEST.json').read_bytes()
 for n,h in loads(raw).items():require(sha((HERE/n).read_bytes())==h,'build mismatch')
 return sha(raw)
ID=identity()
DRAFT=['3e70c2b77367a4502cdfbb4af7a2ea78facebb601e4e748e73645cc953c24063',
'ffedfaeffe76c80df2a8651781e16c90b5b4fca0a59bf450a77248a20124185f',
'729fd9a1bf40c231a3c251d104a4edffb8d8124d4a950be6d0c75e69e02d22e2',
'769d2843e68682bbdf833a004c065003f803929e0aad73ea69b8bc6e10ec7155']
PRIOR=['F','B','Owner']+R+WS
def service(income=0):
 # Independent, synthetic clearing points. No Founder or issued balances.
 return [[3,7,income,5,5] for _ in range(4)]
def charter(public):
 return dict(candidate=ID,lineage=DRAFT,source='887d8c29b1c8d9f888e774a86a843561b1a965dc',
  validFor='one-TEST-only',route='unbound-synthetic-predecessor',mode='common',
  quorum=[3,4],witnesses=[2,3],governors=[],foundingThrough=LIMIT,real=False,
  cofunding={'RISK':146},service=service(),spendable=45,earmarked='service-only',
  market='fixed-offers-only',permissions=['SEC','RISK','ECO','TR','AB'],
  parties=public,orders=profile()['eligible'],conflicts=[],openClaims=[],challenged=False)
def mark(b,n):
 require(type(n) is int and n>=0,'invalid view')
 return dict(view=n,proposal=checkpoint(b))
def quorum(l,proof,phase,statement):
 require(isinstance(proof,dict) and set(proof)<=set(VS),'validator scope')
 l._check(proof,phase,statement,[],[(VS,3)])
def paired(l,b,proof):
 L._object(proof,{'view','prepare','confirm'})
 t=mark(b,proof['view'])
 quorum(l,proof['prepare'],'prepare-c1',t)
 quorum(l,proof['confirm'],'confirm-c1',t)
def mandate(x):
 require(canonical(x)==canonical(charter(x['parties'])),'prior terms or funding changed')
 require(coverage([x['service']])<=x['spendable'] and not x['challenged'],'uncovered service')
class Chain(Potential):
 def __init__(self,genesis,crypto):
  L._object(genesis,{'prior','authority','terms','assent'})
  p=genesis['prior'];mandate(p)
  L._wire(genesis)
  self.public=deepcopy(p['parties'])
  require(set(self.public)==set(VS+OWNERS+ROLES),'unknown participant')
  require(canonical(genesis['terms'])==canonical(instrument(self.public)),'unrecognized opening')
  L.Ledger.__init__(self,genesis['terms']['genesis'],crypto)
  seen=set()
  for policy in self.public.values():
   self._policy(policy,self._state['retired_families'],1,admitted=L.PQ_ONLY_ALGORITHMS)
   self._unique_genesis_keys(policy,seen)
  self._state['potential']=newstate('common')
  reconcile(self._state)
  require(canonical(self.public)==canonical(p['parties']),'wrong participants')
  require(genesis['terms']['terms']['market']==p['mode'],'wrong publication')
  self._check(genesis['authority'],'prior-c1',p,PRIOR)
  self._check(genesis['assent'],'open-c1',binding(genesis),SEAL)
  self._chain_id=self._tip=digest('one-test-c1',binding(genesis))
  # A chain identity includes the selected source, prior act and the four document digests.
  self._state['mandate']=digest('prior-c1',p)
 def _apply(self,s,item,h):
  b=item['body'];a=b.get('action')
  require(a!='migrate','outside C1 revision')
  if a=='reserve':
   t=b['payload'];r=t['ref'];require(r in ['SEC','RISK','ECO','TR','AB'],'no mandate')
   if r=='RISK':
    require(confirm(t['publication'],'common',canonical,digest)==t['winner'],'unverified winner')
    require(t['publication']['certificate']['outlay']+7<=146,'coverage')
   if r!='RISK':require(choose(menu(r)) is not None,'outside option')
  # The opening includes the finite service envelope and the closed TEST offers.
  # A new book requires a new qualification. No statement about any outside market.
  super()._apply(s,item,h)
 def commit(self,frame):
  L._object(frame,{'body','certificate','witnesses','rounds'})
  b=frame['body']
  paired(self,b,frame['rounds'])
  return super().commit(dict(block=dict(body=b,certificate=frame['certificate']),witnesses=frame['witnesses']))
def binding(seal):
 return dict(prior=digest('prior-c1',seal['prior']),instrument=seal['terms'],release=ID)
class Replica(node.Store):
 _ledger_type=Chain
 def __init__(self,path,opening,**kw):
  require('certified_base' not in kw,'full replay required')
  super().__init__(path,opening,**kw)
  self.db.execute('CREATE TABLE IF NOT EXISTS guards (height integer, kind text, view integer, id text, sig text, primary key(height,kind,view))')
 def lock(self,h):
  return self.db.execute("select view,id from guards where height=? and kind='confirm' order by view desc limit 1",(h,)).fetchone()
 def held(self,b,k,n,name,keys,domain,statement,evidence=None):
  with self.mutex:
   require(not (self.directory/'STOP').exists(),'stopped')
   assert self.db.execute('PRAGMA synchronous').fetchone()[0]==2
   h=b['height'];i=L.block_id(b)
   self.ledger.validate_proposal(b)
   row=self.db.execute('select id,sig from guards where height=? and kind=? and view=?',(h,k,n)).fetchone()
   if row:
    require(i==row[0],'already voted differently')
    pair=loads(row[1])
    self.ledger._check({name:pair},domain,statement,[name])
    return pair
   if k!='witness':
    top=self.db.execute('select max(view) from guards where height=?',(h,)).fetchone()[0]
    require(top is None or n>=top,'older round')
    lock=self.lock(h)
    if lock and lock[1]!=i:
     # A different earlier partial confirmation can only be superseded on direct
     # presentation of a strictly higher, independently validated prepare quorum.
     require(k=='confirm' and n>lock[0] and evidence is not None,'confirmed another proposal')
     quorum(self.ledger,evidence,'prepare-c1',mark(b,n))
   sig=wallet.sign_message(self.crypto,keys,message(domain,statement))
   self.db.execute('insert into guards values(?,?,?,?,?)',(h,k,n,i,canonical(sig).decode()))
   return sig
 def prepare(self,b,n):
  require(self.validator in VS,'no vote')
  return self.held(b,'prepare',n,self.validator,self.keys,'prepare-c1',mark(b,n))
 def confirm(self,b,n,proof):
  require(self.validator in VS,'no vote')
  quorum(self.ledger,proof,'prepare-c1',mark(b,n))
  return self.held(b,'confirm',n,self.validator,self.keys,'confirm-c1',mark(b,n),proof)
 def vote(self,body,proof=None):
  with self.mutex:
   require(not (self.directory/'STOP').exists(),'stopped')
   require(proof is not None,'two proofs required')
   paired(self.ledger,body,proof)
   lock=self.lock(body['height'])
   require(not lock or lock[1]==L.block_id(body),'confirmed another proposal')
   return super().vote(body)
 def witness(self,b,proof,signatures,n,keys):
  require(n in WS,'unrecognized witness')
  paired(self.ledger,b,proof)
  stage=self.ledger.fork()
  L.Ledger.commit(stage,dict(body=b,certificate=signatures))
  require(stage.tip==L.block_id(b),'wrong predecessor')
  return self.held(b,'witness',0,n,keys,'checkpoint',checkpoint(b))
def anchor(l):
 return dict(candidate=ID,origin=l.chain_id,height=l.height,root=l.state_commitment(),tip=l.tip)
def intake(home,opening,frames,pin,receipt_id):
 # A retained tip is a lower bound. Only report an exact certified payment on that pinned prefix.
 require(pin and pin['candidate']==ID,'independent pin required')
 require(not home.exists(),'use a fresh disposable directory')
 require(len(frames)==pin['height'],'height')
 if frames:
  b=frames[-1]['body']
  require(L.block_id(b)==pin['tip'] and b['state_root']==pin['root'],'other tip')
 node0=Replica(home,opening,crypto=crypto())
 try:
  require(node0.ledger.chain_id==pin['origin'],'other origin')
  require(len(frames)==pin['height'],'stale or unapproved extension')
  matches=[]
  for f in frames:
   node0.commit(f)
   body=f['body']; tx=body['transactions'][0]
   if digest('intent-c1',tx)==receipt_id:
    matches.append(dict(origin=node0.ledger.chain_id,height=body['height'],block=L.block_id(body),intent=receipt_id,amount=tx['body']['payload']['amount']))
  require(anchor(node0.ledger)==pin,'different certified state')
  require(len(matches)<=1,'effect repeated')
  return matches[0] if matches else None
 finally:node0.close()

def recover(journal,opening,frames,pin,receipt_id):
 """A local wallet high-water mark survives process loss, not total device rollback.
 Use an independent trusted anchor. A match establishes this prefix only.
 """
 import tempfile
 require(pin and pin['candidate']==ID,'missing authorized prefix')
 from contextlib import closing
 with closing(sqlite3.connect(journal,isolation_level=None)) as db:
  try:
   db.execute('pragma synchronous=FULL')
   db.execute('create table if not exists seen(slot integer primary key, state text)')
   db.execute('begin immediate')
   r=db.execute('select state from seen where slot=1').fetchone()
   if r:
    prev=loads(r[0])
    require(prev['origin']==pin['origin'] and prev['height']<=len(frames),'wrong or earlier archive')
    if prev['height']:
     require(L.block_id(frames[prev['height']-1]['body'])==prev['tip'],'other history')
   with tempfile.TemporaryDirectory() as tmp:
    found=intake(Path(tmp)/'read',opening,frames,pin,receipt_id)
   db.execute('insert or replace into seen values(1,?)',(canonical(pin).decode(),))
   db.commit()
   return found
  finally:
   if db.in_transaction:db.rollback()
