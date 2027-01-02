"""Fresh isolated TEST role simulation; controller relays public proofs and never loads a role wallet."""
import os,sys,subprocess,json,time,hashlib,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'source'))
from cryptogenesis import codec,ledger as L,crypto,wallet_sdk
from qualification.chained_peer import verify_seal
ROLES=('v1','v2','v3','v4','alice','bob')
def need(ok,msg):
 if not ok:raise ValueError(msg)
def head(l):return dict(origin=l.chain_id,height=l.height,tip=l.tip,state=l.state_commitment())
def sha(v):return hashlib.sha256(codec.canonical(v)).hexdigest()
class Role:
 def __init__(self,root,name,mode='new'):
  self.name=name;self.data=root/name
  if mode=='new':self.data.mkdir(mode=0o700)
  self.stderr=(root/f'{name}-{time.time_ns()}.stderr').open('wb')
  cmd=['unshare','-Urnmupf','--kill-child','--mount-proc','bwrap','--unshare-uts','--unshare-pid','--die-with-parent','--hostname','test-'+name,
   '--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
   '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--ro-bind','/opt/codex/runtimes','/opt/codex/runtimes',
   '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(ROOT/'source'),'/code','--ro-bind',str(ROOT/'role_worker.py'),'/worker.py',
   '--bind',str(self.data),'/data','--chdir','/data','--',sys.executable,'-IB','/worker.py',name,mode]
  self.p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.stderr,env={'PATH':'/usr/bin:/bin','CRYPTOGENESIS_BUNDLED_LIBCRYPTO':'/usr/lib/x86_64-linux-gnu/libcrypto.so.3','CRYPTOGENESIS_LIBSODIUM':'/usr/lib/x86_64-linux-gnu/libsodium.so.23','LC_ALL':'C'})
  raw=self.p.stdout.readline();need(raw,'isolated role startup failed: '+name);self.meta=codec.loads(raw)
  need(self.meta['role']==name and self.meta['private_mode']=='0o600' and self.meta['sibling_paths_not_mounted'],'exclusive role mount or wallet mode')
 def call(self,op,expect=True,**kw):
  self.p.stdin.write(codec.canonical(dict(op=op,**kw))+b'\n');self.p.stdin.flush()
  raw=self.p.stdout.readline();need(raw,'role stopped: '+self.name+' '+op)
  answer=codec.loads(raw);need(answer['ok']==expect,str((self.name,op,answer.get('type'),answer.get('error'))))
  return answer.get('result') if expect else answer['error']
 def close(self):
  if self.p.poll() is None:
   self.p.stdin.close()
   try:self.p.wait(8)
   except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
  self.stderr.close()
def run(root):
 roles={};events=[];history=[];receipt_ids=[];namespace_records=[]
 try:
  for n in ROLES:roles[n]=Role(root,n);namespace_records.append(roles[n].meta)
  for k in ('user','pid','mnt','uts','net'):need(len({m['namespaces'][k] for m in namespace_records})==6,'role isolation '+k)
  pol={n:r.meta['policy'] for n,r in roles.items()};need(len({sha(p) for p in pol.values()})==6,'distinct authority policies')
  g=L.make_genesis({n:{'policy':pol[n],'balance':1000 if n=='alice' else 0} for n in ('alice','bob')},{n:pol[n] for n in ROLES[:4]},pq_only=True)
  l=L.Ledger(g,crypto=crypto.OpenSSLCrypto());h0=head(l)
  for n in ROLES[:4]:need(roles[n].call('attach',genesis=g,floor=h0)==h0,'role origin')
  need(roles['v1'].call('snapshot')==h0,'stale H0 role snapshot')
  need(roles['v2'].call('duplicate')['refused'],'duplicate signer')
  need(roles['v4'].call('wrong-role',role='v1')['refused'],'wrong role signer')
  def proposal(amount):
   intent=roles['alice'].call('intent',genesis=g,history=history,floor=head(l),to='bob',amount=amount)
   from cryptogenesis.submission import transaction_id
   receipt_ids.append(transaction_id(intent));return l.prepare_block([intent])
  def conduct(candidate,first,later,absent):
   floor=head(l);corpus={};active=list(first)
   for n in active:roles[n].call('start',candidate=candidate,floor=floor)
   def step():
    outcomes={}
    for n in active:outcomes[n]=roles[n].call('step',inbox=list(corpus.values()))
    for out in outcomes.values():
     for packet in out['messages']:corpus[codec.canonical(packet)]=packet
    return outcomes
   if later:
    # Two isolated role processes have real elapsed timeout, only each other's
    # signed traffic, and no privilege to fabricate a third vote.
    step();time.sleep(8.2);part=step()
    need(all(out['head']==floor and not out['completed'] for out in part.values()),'subquorum advanced')
    events.append({'test':'two-role partition HOLD','height':floor['height']+1,'available':len(first)})
    for n in later:roles[n].call('start',candidate=candidate,floor=floor);active.append(n)
   deadline=time.monotonic()+80
   while time.monotonic()<deadline:
    states=step()
    if all(out['completed'] for out in states.values()):
     seal=next(iter(states.values()))['seal']
     need(all(out['seal']['native_block']==seal['native_block'] for out in states.values()),'certificates disagree')
     updated=verify_seal(l,seal,[candidate]);need(all(out['head']==head(updated) for out in states.values()),'role head divergence')
     need(roles[absent].call('head')==floor,'excluded validator advanced')
     events.append({'test':'native role quorum verified','height':updated.height,'round':seal['precommits']['round'],
        'signers':sorted(seal['native_block']['certificate']),'phase_signers':sorted(seal['precommits']['signatures']),
        'timeout_quorums':len(seal['timeouts']),'seal_sha256':sha(seal),'excluded':absent})
     return updated,seal
    time.sleep(.25)
   raise RuntimeError('native phase timeout; retain exact partial state')
  l,s1=conduct(proposal(17),('v2','v3'),('v4',),'v1');history.append(s1);h1=head(l)
  need(roles['v1'].call('install',seal=s1,floor=h0)==h1,'missed validator catch-up')
  roles['v1'].close();roles['v1']=Role(root,'v1','resume')
  need(roles['v1'].meta['policy']==pol['v1'],'rejoin changed authority')
  err=roles['v1'].call('attach',expect=False,genesis=g,floor=h1,stale=True)
  need('external certified predecessor mismatch' in err,'stale journal did not refuse')
  need(roles['v1'].call('attach',genesis=g,floor=h1)==h1,'same-role same-Genesis restart failed')
  events.append({'test':'stale H0 journal refused, exact H1 authority rejoined after fresh namespace/process','height':1})
  l,s2=conduct(proposal(23),('v1','v2','v3'),(), 'v4');history.append(s2);h2=head(l)
  need('v1' in s2['native_block']['certificate'],'returning validator did not participate')
  need(roles['v4'].call('install',seal=s2,floor=h1)==h2,'second missed validator catch-up')
  need(all(roles[n].call('head')==h2 for n in ROLES[:4]),'all validator heads differ')
  receipts=[wallet_sdk.certify([x['native_block'] for x in history],i) for i in receipt_ids]
  need([r['height'] for r in receipts]==[1,2] and all(r['chain_id']==l.chain_id for r in receipts),'existing native receipts')
  balances={n:v['balance'] for n,v in l.state['accounts'].items()}
  need(balances=={'alice':960,'bob':40},'conservation')
  result={'scope':'fresh valueless basic PQ TEST origin on exact a93b2992 source; not Capacity v6 active profile; common physical host and administrator',
    'roles':6,'validators':4,'namespace_distinct_counts':{k:len({m['namespaces'][k] for m in namespace_records}) for k in ('user','pid','mnt','uts','net')},
    'child_role_wallet_mode0600':True,'sibling_paths_unmounted':True,'duplicate_signer_refused':True,'wrong_role_refused':True,
    'events':events,'final_height':2,'same_genesis':h0['origin']==h2['origin'],'all_heads_equal':True,'balances':balances,'receipt_heights':[1,2],
    'live_field':False,'independent_physical_control':False,'no_key_exports':True}
  (root/'aggregate.json').write_text(json.dumps(result,indent=2,sort_keys=True));print(json.dumps(result,sort_keys=True),flush=True)
 finally:
  for r in roles.values():r.close()
if __name__=='__main__':
 out=Path(sys.argv[1]).resolve();out.mkdir(mode=0o700);run(out)
