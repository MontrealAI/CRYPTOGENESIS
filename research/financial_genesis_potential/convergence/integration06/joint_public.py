"""Public-safe Integration 06 joint-store laboratory reproducibility runner.
Adapted from the original local fixture: only disposable TEST keys, one
controller; no operating accounts or physical independence. Requires the
exact separately rebuilt public #464 derivative (see README). Fresh
temporary stores are removed automatically; only safe aggregates emitted.
"""
from pathlib import Path
import sys,tempfile,subprocess,json,hashlib,os,itertools,argparse
from concurrent.futures import ThreadPoolExecutor
if not __debug__:raise RuntimeError('assertions required')
def check(ok,label):
 if not ok: raise RuntimeError(label)
def matrix():
    # Assign exactly five exercises per protected seat. No preference between eligible survivors.
    triples=[''.join(t) for t in itertools.combinations('1234567',3)]
    slots={}
    def insert(t,seen):
        for a in t:
            if a>'7':continue
            for j in range(5):
                u=a,j
                if u in seen:continue
                seen.add(u)
                if u not in slots or insert(slots[u],seen):slots[u]=t;return True
        return False
    for t in triples:check(insert(t,set()),'no assignment')
    return dict(sorted((t,'V'+a) for (a,j),t in slots.items()))
EXPECTED='5bfbf2c3af58c296c3b45b242a4344aa93d0199b2aec999a7179b696f955f741'
if len(sys.argv)==4 and sys.argv[1]=='--worker':
 sys.path.insert(0,sys.argv[2])
 from engine import *
 from capability import validate,execute
 def run(d,t):
  assert ID==EXPECTED
  s=matrix()[t];lost=['V'+v for v in t];keep=[v for v in VS if v not in lost]
  c=crypto()
  keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in OWNERS+ROLES+VS}
  pub={n:L.make_policy(k.values()) for n,k in keys.items()}
  def sign(names,data):return {n:wallet.sign_message(c,keys[n],data) for n in names}
  p=charter(pub)
  sealed=dict(prior=p,authority=sign(PRIOR,message('prior-c1',p)),terms=instrument(pub))
  sealed['assent']=sign(SEAL,message('open-c1',binding(sealed)))
  l=Chain(sealed,c);peers={};frames=[];refusals=[]
  def start(v):
   kw=dict(validator=v,keys=keys[v]) if v in VS else {}
   peers[v]=Replica(d/v,sealed,crypto=c,**kw)
   assert anchor(peers[v].ledger)==anchor(l)
  for v in VS+WS:start(v)
  def deny(label,fn):
   try:fn()
   except ValueError:refusals.append(label);return
   raise AssertionError(label)
  def commit(tx):
   b=l.prepare_block([tx]);h=b['height'];group=VS[:5] if h<3 else keep+[s]
   if h==3:
    pin=anchor(l);assert l.state['potential']['claims']['SEC']['status']=='earned'
    earlier=peers[s].prepare(b,0)
    for v in lost+[WS[0]]:
     (d/v/'STOP').touch();deny('STOP '+v,lambda:peers[v].prepare(b,0) if v in VS else peers[v].held(b,'witness',0,v,keys[v],'checkpoint',checkpoint(b)))
     peers.pop(v).close()
    a={v:peers[v].prepare(b,0) for v in keep}
    for v in keep:deny('only four '+v,lambda:peers[v].confirm(b,0,a))
    assert anchor(l)==pin and all(anchor(v.ledger)==pin for v in peers.values())
    # Test fixture consent only. Same local key and database, no claim of real exclusion.
    (d/s/'STOP').unlink();start(s)
    assert peers[s].prepare(b,0)==earlier
   a={v:peers[v].prepare(b,0) for v in group}
   q=dict(view=0,prepare=a,confirm={v:peers[v].confirm(b,0,a) for v in group})
   sigs={v:peers[v].vote(b,q)['signatures'] for v in group}
   w={v:peers[v].witness(b,q,sigs,v,keys[v]) for v in (WS[:2] if h<3 else WS[1:])}
   f=dict(body=b,rounds=q,certificate=sigs,witnesses=w)
   if h==3:deny('only one witness',lambda:l.fork().commit(dict(f,witnesses={WS[1]:w[WS[1]]})))
   l.commit(f);frames.append(f)
   for peer in peers.values():
    peer.commit(f);assert anchor(peer.ledger)==anchor(l)
   if h==3:
    peers.pop(s).close();start(s);assert peers[s].commit(f)['already_committed']
  for a,data,roles in [('reserve',terms('SEC'),BORDER),('earn',delivery('SEC'),VERIFY),('settle',settle('SEC'),EXEC)]:
   b=reqbody(l,a,data);commit(dict(body=b,approvals=sign(roles,message('act',b))))
  assert l.state['potential']['claims']['SEC']['status']=='paid'
  b=l.transaction('transfer','Supplier',dict(to='Buyer',amount=2300))
  tx=L.envelope(b,sign(['Supplier'],L.tx_message(b))['Supplier']);commit(tx)
  rid=digest('intent-c1',tx)
  receipt=recover(d/'wallet.db',sealed,frames,anchor(l),rid)
  assert receipt==recover(d/'restored.db',sealed,frames,anchor(l),rid) and receipt['amount']==2300
  def payload(i):return frames[i]['body']['transactions'][0]['body']['payload']
  m=payload(1);validate(payload(0)['grant'],m['recovery'],m['source'],m['prefix'])
  xs=list(map(int,t));out,back=execute(m['recovery'],xs)
  assert out==[sum(xs[:i+1]) for i in range(3)] and back==xs
  assert l.state['accounts']['Owner']['balance']==52200000*10**9 and len(refusals)==9
  for v in peers.values():v.close()
  print(json.dumps(dict(loss=t,returned=s,origin=anchor(l)['origin'],joint_receipt_atoms=receipt['amount'],
    joint_receipt_height=receipt['height'],joint_earned_height=2,joint_paid_height=3,joint_input=xs,
    joint_prefix=out,joint_refusals=len(refusals),physical='HOLD',custody='HOLD'),sort_keys=True))
 with tempfile.TemporaryDirectory() as tmp:run(Path(tmp),sys.argv[3])
else:
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('app',type=Path,help='freshly rebuilt exact public #464 derivative')
 parser.add_argument('--case',action='append',choices=list(matrix()))
 parser.add_argument('--workers',type=int,default=2)
 args=parser.parse_args()
 app=args.app.resolve()
 cases=args.case or list(matrix())
 if not app.is_dir() or len(set(cases))!=len(cases) or args.workers<1:
  raise ValueError('require distinct cases, rebuilt app and positive worker capacity')
 def test(case):
  raw=subprocess.check_output([sys.executable,'-IB',__file__,'--worker',str(app),case])
  return json.loads(raw)
 with ThreadPoolExecutor(args.workers) as pool:
  records=list(pool.map(test,cases))
 assert len(records)==len({v['origin'] for v in records})
 for row in records:
  row.pop('origin') # compare fresh origin uniqueness privately; no raw ledger records
 print(json.dumps(records,sort_keys=True,indent=2))
