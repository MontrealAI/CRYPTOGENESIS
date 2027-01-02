"""Generate local valueless evidence, or verify the same signed data after transport.
Only the five sandbox account names exist. No connection, live keys or input spending instructions.
"""
from pathlib import Path
import sys,tempfile,os,hashlib,subprocess
if not __debug__:raise RuntimeError('assertions required')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine import *
def missing(ref='RISK'):
 return dict(ref=ref,unavailable=1,notice='both-parties-TEST',remedy='article-10',
             priority='exclusive-first',arrears=1000000,external='exclusive-F16')
def generate(dest):
 dest.mkdir()
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp);c=crypto()
  keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in OWNERS+ROLES+VS}
  pub={n:L.make_policy(k.values()) for n,k in keys.items()}
  def sign(names,data):
   return {n:wallet.sign_message(c,keys[n],data) for n in names}
  p=charter(pub);x=instrument(pub)
  sealed=dict(prior=p,authority=sign(PRIOR,message('prior-c1',p)),
              terms=x)
  sealed['assent']=sign(SEAL,message('open-c1',binding(sealed)))
  denied=[]
  def refuse(name,fn):
   try:fn()
   except (ValueError,KeyError,TypeError,AssertionError) as ex:denied.append([name,type(ex).__name__])
   else:raise RuntimeError('expected refusal '+name)
  for label,field,alt in [('actual','real',True),('no backing','spendable',44),('expired','foundingThrough',0),('conflict','challenged',True)]:
   wrong=deepcopy(sealed);wrong['prior'][field]=alt
   wrong['authority']=sign(PRIOR,message('prior-c1',wrong['prior']))
   wrong['assent']=sign(SEAL,message('open-c1',binding(wrong)))
   refuse(label,lambda: Chain(wrong,c))
  for component,who in [('authority','F'),('assent','Owner'),('authority','B')]:
   wrong=deepcopy(sealed);del wrong[component][who]
   refuse('missing '+who,lambda: Chain(wrong,c))
  ledger=Chain(sealed,c);states=[anchor(ledger)]
  stores={};frames=[]
  def reopen(n):
   if n in stores:stores[n].close()
   kw=dict(validator=n,keys=keys[n]) if n in VS else {}
   stores[n]=Replica(d/n,sealed,crypto=c,**kw)
   return stores[n]
  for n in VS+WS:reopen(n)
  signed={}
  def transfer(tag,s,to,amt):
   require(not (d/(tag+'.json')).exists() and tag not in signed,'intent already signed')
   b=ledger.transaction('transfer',s,dict(to=to,amount=amt))
   tx=L.envelope(b,sign([s],L.tx_message(b))[s])
   wallet.write_json(d/(tag+'.json'),tx)
   signed[tag]=digest('intent-c1',tx)
   return tx
  def action(a,v,roles):
   b=reqbody(ledger,a,v)
   return dict(body=b,approvals=sign(roles,message('act',b)))
  def no(label,a,v,roles):
   prior=anchor(ledger)
   refuse(label,lambda:ledger.prepare_block([action(a,v,roles)]))
   assert prior==anchor(ledger)
  def append(tx,other=None):
   b=ledger.prepare_block([tx]);height=b['height'];n=0
   vs=VS[:3] if height<16 else VS[1:];ws=WS[:2] if height<16 else WS[1:]
   if other is not None:
    alt=ledger.prepare_block([other])
    # Competing but individually valid actions. Neither gets a first-round quorum.
    parts=[{v:stores[v].prepare(k,0) for v in voters} for voters,k in [(VS[:2],b),(VS[2:],alt)]]
    refuse('split is not finality',lambda:stores['V2'].confirm(b,0,parts[0]))
    reopen('V2')
    refuse('persistent prepare',lambda:stores['V2'].prepare(alt,0))
    old={v:stores[v].prepare(alt,1) for v in VS[:3]}
    stores['V2'].confirm(alt,1,old)
    reopen('V2')
    refuse('partial confirmation retained',lambda:stores['V2'].prepare(b,2))
    refuse('no reuse across views',lambda:stores['V2'].confirm(b,2,old))
    n=2
   a={v:stores[v].prepare(b,n) for v in (['V1','V3','V4'] if other is not None else vs)}
   if other is not None:
    refuse('no switch on two',lambda:stores['V2'].confirm(b,2,{v:a[v] for v in ['V3','V4']}))
    save(dest/'contention.json',dict(alternative=alt,split=parts,prepare=old,confirm=stores['V2'].confirm(alt,1,old)))
   y={v:stores[v].confirm(b,n,a) for v in vs}
   q=dict(view=n,prepare=a,confirm=y)
   if other is not None:
    assert reopen('V2').confirm(b,n,a)==y['V2']
    refuse('sticky confirmation',lambda:stores['V2'].prepare(alt,n+1))
   if height==1:
    refuse('bare vote',lambda:stores['V1'].vote(b))
    refuse('one phase',lambda:stores['V1'].vote(b,dict(view=n,prepare=a,confirm={})))
   sigs={v:stores[v].vote(b,q)['signatures'] for v in vs}
   if other is not None:
    assert reopen('V2').vote(b,q)['signatures']==sigs['V2']
   w={v:stores[v].witness(b,q,sigs,v,keys[v]) for v in ws}
   f=dict(body=b,certificate=sigs,witnesses=w,rounds=q)
   if height==1:
    for label,change in [('bare',lambda t:t.pop('rounds')),('thin',lambda t:t['rounds']['prepare'].pop('V3')),
        ('reversed',lambda t:t['rounds'].update(prepare=y,confirm=a)),('witness',lambda t:t['witnesses'].pop('W2')),
        ('wrong-view',lambda t:t['rounds'].update(view=1)),('thin final',lambda t:t['certificate'].pop('V3'))]:
     weak=deepcopy(f);change(weak)
     refuse(label+' commit',lambda:stores['V1'].commit(weak))
     assert not stores['V1'].ledger.height
   ledger.commit(f);frames.append(f);states.append(anchor(ledger))
   for r,peer in stores.items():
    if r=='W1' and height>=16 or r=='V1' and 16<=height<=27:continue
    peer.commit(f)
    assert anchor(peer.ledger)==states[-1]
   if height in (4,8,17,30):
    s=reopen('V3')
    assert anchor(s.ledger)==states[-1] and s.commit(f)['already_committed']
   if height==15:
    for v in ('V1','W1'):(d/v/'STOP').touch()
   save(dest/('%02d.json'%height),f)
  def step(a,d,names):append(action(a,d,names))
  no('no positive necessity','reserve',terms('ZERO'),BORDER)
  no('outside interval','reserve',terms('RISK'),BORDER)
  step('reserve',terms('SEC'),BORDER);step('earn',delivery('SEC'),VERIFY)
  step('settle',settle('SEC'),EXEC)
  append(transfer('original','Supplier','Buyer',2300))
  signed.clear()
  refuse('no second authorization',lambda:transfer('original','Supplier','Buyer',2300))
  for label,edit in [('optimism',lambda v:v['publication']['certificate'].update(margin=1000)),
                     ('missing offer',lambda v:v['publication']['evidence']['book']['quotes'].pop()),
                     ('redirect',lambda v:v.update(payee='Owner'))]:
   changed=terms('RISK');edit(changed);no(label,'reserve',changed,BORDER)
  step('reserve',terms('RISK'),BORDER)
  no('duplicate hold','reserve',terms('RISK'),BORDER)
  no('early settlement','settle',settle('RISK'),EXEC)
  bad=delivery('RISK');bad['prefix'][-1]+=1
  no('performance','earn',bad,VERIFY)
  step('earn',delivery('RISK'),VERIFY)
  no('earned release','release',cancel('RISK'),BORDER)
  step('shortfall',missing(),['Operator'])
  no('uncovered','settle',settle('RISK'),EXEC)
  step('end-B',{},['F'])
  for owner in OWNERS:del keys[owner]
  del keys['B']
  for owner in OWNERS:
   alt='Alternate'+owner
   v=dict(owner=owner,policy=dict(pub[alt],version=2),basis='prior-consent-same-holder-uncontested-fixture')
   step('restore-owner',v,EXEC+[alt]);keys[owner]=keys[alt]
  no('authority gap','settle',settle('RISK'),EXEC)
  step('first-G',first(),['F']+GS+EXEC)
  no('shortfall remains','reapprove',approval('RISK'),GORDER)
  step('cure',dict(ref='RISK',notice=digest('arrears',missing()),restored=1,through=ledger.tip,
       external='exclusive-F16',authority='competent-disposition-TEST'),VERIFY+['Operator'])
  no('two governors','reapprove',approval('RISK'),GORDER[:-1])
  step('reapprove',approval('RISK'),GORDER)
  # No migration of the receipts index. No owner approval for an unrelated schema update.
  step('settle',settle('RISK'),EXEC)
  no('paid again','settle',settle('RISK'),EXEC)
  for r in ['ECO','TR','AB']:
   step('reserve',terms(r),GORDER)
   # Cancellation can only be prepared before earning. This is a dry run with no votes.
   ledger.prepare_block([action('release',cancel(r),GORDER)])
   step('earn',delivery(r),VERIFY)
   no('release earned '+r,'release',cancel(r),GORDER)
   if r=='AB':
    no('false progress','measure',dict(measure(r),doublings=50),R)
    step('measure',measure(r),R)
    no('double progress','measure',measure(r),R)
   step('settle',settle(r),EXEC)
  # STOP is a local administrative signal. Rejoin only after passive replay under STOP.
  for f in frames[15:]:stores['V1'].commit(f)
  assert anchor(reopen('V1').ledger)==states[-1]
  spare=transfer('save','Buyer','Saver',7)
  refuse('STOP before re-entry',lambda:stores['V1'].prepare(ledger.prepare_block([spare]),0))
  (d/'V1'/'STOP').unlink()
  append(transfer('second','Supplier','Buyer',15),spare);append(spare)
  step('destroy',dict(owner='Supplier',amount=1,consent='permanent-unencumbered-owner-only'),['Supplier'])
  assert ledger.height==30 and ledger.state['potential']['revision']==1
  assert ledger.state['accounts']['Owner']['balance']==OPEN
  # In a sacrificial closed store, remove one round and require restart to refuse.
  w=stores['W1']
  damaged=deepcopy(frames[0]);del damaged['rounds']['confirm']
  w.db.execute('update blocks set data=? where height=1',(canonical(damaged).decode(),))
  for p0 in stores.values():p0.close()
  refuse('restart requires both phases',lambda:Replica(d/'W1',sealed,crypto=c))
  save(dest/'opening.json',sealed)
  save(dest/'states.json',states)
  save(dest/'negative.json',denied)
  save(dest/'intent.json',wallet.read_json(d/'original.json'))
  print('Executed',len(frames),'blocks,',len(denied),'refusals',flush=True)
def check(dest,pin):
 expected=['contention.json','opening.json','negative.json','states.json','intent.json']+['%02d.json'%n for n in range(1,31)]
 assert sorted(f.name for f in dest.iterdir())==sorted(expected)
 for n in expected:
  b=(dest/n).read_bytes()
  assert not (dest/n).is_symlink() and b'PRIVATE KEY' not in b and b'private_key' not in b
 mac=sha(canonical({n:sha((dest/n).read_bytes()) for n in expected}))
 if pin is not None:require(pin==mac,'untrusted evidence')
 s=read(dest/'opening.json');x=read(dest/'states.json');frames=[read(dest/('%02d.json'%n)) for n in range(1,31)]
 rid=digest('intent-c1',read(dest/'intent.json'))
 assert digest('intent-c1',frames[3]['body']['transactions'][0])==rid
 with tempfile.TemporaryDirectory() as d:
  d=Path(d)
  def probe(name,blocks,tip):return intake(d/name,s,blocks,tip,rid)
  assert probe('partial',frames[:3],x[3]) is None
  a=recover(d/'account.db',s,frames[:4],x[4],rid)
  b=recover(d/'account.db',s,frames,x[-1],rid)
  assert b==probe('replacement',frames,x[-1])
  try:recover(d/'account.db',s,frames[:4],x[4],rid)
  except ValueError as ex:assert 'earlier archive' in str(ex)
  else:raise RuntimeError('rollback accepted')
  # A fresh device with only an old pin has no knowledge of subsequent events.
  assert recover(d/'lost.db',s,frames[:4],x[4],rid)==a
  assert a==b and a['height']==4 and a['amount']==2300
  for n in range(5):
   test=frames[:2]
   if n<3:
    test=deepcopy(test)
    if not n:test[-1].pop('rounds')
    if n==1:test[-1]['rounds']['confirm']=test[0]['rounds']['confirm']
    if n==2:test[-1]['rounds']['prepare']={}
   try:probe('bad%d'%n,test,None if n==3 else x[30 if n==4 else 2])
   except (ValueError,KeyError):pass
   else:raise AssertionError('unexpected acceptance')
 subprocess.run([sys.executable,'-IB',HERE/'observer.py',dest],check=True)
 print('Verified',ID,mac,x[0]['origin'][:18],x[-1]['tip'][:18],flush=True)
 if pin is None and 'GITHUB_OUTPUT' in os.environ:
  with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('pin='+mac,file=f)
if __name__=='__main__':
 mode=sys.argv[1];dest=Path(sys.argv[2]).resolve()
 if mode=='new':
  generate(dest);check(dest,None)
 elif mode=='read':check(dest,sys.argv[3])
 else:raise ValueError('new or read')
