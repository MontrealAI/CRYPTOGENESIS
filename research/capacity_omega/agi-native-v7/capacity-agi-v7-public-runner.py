import json, hashlib, pathlib, subprocess, time, uuid, traceback, sys
from cryptogenesis import ledger as L,wallet,sdk,evolution_registry as R,evolution_constitution as C
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from qualification.native_history import NativeHistory,seal_reader
from qualification.checkpoint_sync import state_head
from sovereign_compute import batch_campaign as B,omega_campaign as O,evm,prague,prague_resources as P,prague_resource_execution as X,prague_temporal_intent as T,prague_temporal_execution as U,native_sdk as N,prague_client
import argparse
from copy import deepcopy
parser=argparse.ArgumentParser(description="Exact historical source-bound AGI native valueless TEST v7 qualification")
parser.add_argument("--artifacts",type=pathlib.Path,required=True)
parser.add_argument("--output",type=pathlib.Path,help="Optional new private synthetic TEST evidence directory; no keys saved")
opts=parser.parse_args()
ROOT=opts.artifacts.resolve()
SRC='28dfd9c3105380e664f02aea4174e08075b7a060'; AGI='4d59ede09854e43b7c2928c8e8b2978fd01a3eb2'
run=opts.output.resolve() if opts.output else ROOT/'in-memory-only-no-output'
def rb(p):return p.read_bytes()
def sha(p):return hashlib.sha256(rb(p)).hexdigest()
def save(p,x):
 if opts.output:p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
for name,h in {'agi-standard-input.json':'9a72e1ee24653ed12b13edbd54ea9c955835479029b4763023a7b61b484da331','agi-standard-output.json':'52f921b627f1d71be82743d66a8532e538dad1a7225eae4d534b28d201c91e76','oz-standard-input.json':'b00d18dfab36e8813368a18e3f4dbcab1b981d51c2005c56ce3d4102eeffd95a','oz-standard-output.json':'73862e61242e86b30e5c3833a2c1dee7a63b7fbd8537b9bc1b4da1e787807b66','agi-port-standard-input.json':'e2a195df2f0bb12aec0b9290f0343009f6983c5410ea88f58493923affc9be0d','agi-port-standard-output.json':'9b003b8307332295ad72e6b80411d6b5c303100831c95558fef230977d1169e3'}.items():assert sha(ROOT/name)==h
orig=json.loads(rb(ROOT/'agi-standard-output.json'))['contracts']['contracts/AGIJobManager.sol']['AGIJobManager']
port=json.loads(rb(ROOT/'agi-port-standard-output.json'))['contracts']['contracts/AGIJobManager.sol']['AGIJobManager']
assert orig['evm']['deployedBytecode']['object']==port['evm']['deployedBytecode']['object']
print("EXACT ORIGINAL/PORT RUNTIME TEMPLATE",len(orig['evm']['deployedBytecode']['object'])//2,flush=True)
if opts.output:
 run.mkdir(mode=0o700);(run/'seals').mkdir(mode=0o700)
logs=[]; artifacts={}; addresses={};
for name in ['oz','agi']:
 for fn,cs in json.loads(rb(ROOT/(name+'-standard-output.json')))['contracts'].items():
  for cn,a in cs.items(): artifacts[(name,cn)]=(fn,a)
artifacts['agi','AGIJobManagerOriginal']=('contracts/AGIJobManager.sol',orig)
artifacts['agi','AGIJobManager']=('contracts/AGIJobManager.sol',port)
from sovereign_compute import prague_state_intent as S,prague_state_execution as SX
backend,seats,keys,g=B.material(StandardCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3'));O.policies(g)
for actor in ['sponsor-0','sponsor-1','worker-0','reviewer-0','reviewer-1','reviewer-2','sponsor-2','sponsor-3']: g['accounts'][actor]['balance']+=1_000_000_000
reviewers={k:wallet.new_keys(backend,L.PQ_ONLY_ALGORITHMS) for k in R.BASE};evidence=digest('test-artifact-corpus-v1',[SRC,AGI,sha(ROOT/'oz-standard-input.json'),sha(ROOT/'agi-standard-input.json'),sha(ROOT/'agi-port-standard-input.json')]);g[R.FIELD]={'constitution':C.pin(),'active':{k:R.descriptor(v,SRC,evidence,evidence,evidence) for k,v in R.BASE.items()},'reviewers':{k:L.make_policy(v.values()) for k,v in reviewers.items()}}
from cryptogenesis import evolution_archive as A
g[R.FIELD]['history']=A.PROFILE
g['native_asset']={'symbol':'TEST','decimals':0}
anchor=1_800_000_000;g['certified_time']={'anchor':anchor,'max_clock_error':2,'max_staleness':20}; f=SealingFixture(StandardNativeLedger(g,backend),seats,keys);supply=sdk.native_supply(f.ledger)['total']; save(run/'genesis.json',g)
from sovereign_compute.isolated_vm import WorkerUnavailable
def include(item,*,timed=True):
 before=f.ledger.state_commitment();h=f.ledger.height
 for retry in range(3):
  try:
   f.include(item,timestamp=anchor+h+1 if timed else None);break
  except WorkerUnavailable:
   assert f.ledger.height==h and f.ledger.state_commitment()==before
   print('UNCHANGED WORKER UNAVAILABLE; IDENTICAL RETRY',h+1,retry+1,flush=True)
 else:raise WorkerUnavailable('identical bounded retry exhausted')
 save(run/'seals'/f'{f.ledger.height:08d}.json',f.seals[-1]);assert sdk.native_supply(f.ledger)['total']==supply
for profile,spec in [(evm.PROFILE,evm.specification()),(prague.PROFILE,prague.specification()),(P.PROFILE,X.specification()),(T.PROFILE,U.specification()),(S.PROFILE,SX.specification())]:
 l=f.ledger;b=l.transaction(R.KIND,'governance',{'component':'evm','successor':R.descriptor(profile,SRC,prague.dependencies(),spec,evidence),'previous':digest('evolution-capability-v1',R.active(l.state,'evm')),'constitution':C.pin(),'parent':l.tip,'state_root':l.state_commitment(),'height':l.height+1},valid_for=1)
 approvals={k:wallet.sign_message(backend,keys[k],L.tx_message(b)) for k in sorted(l.state['governors'])[:l.quorum]};proof=wallet.sign_message(backend,reviewers['evm'],L.proof_message(b));include(L.envelope(b,approvals=approvals,proof=proof),timed=f.ledger.requires_certified_time);print('ACTIVATE',profile,f.ledger.height,flush=True)
from sovereign_compute import capacity_policy_v6 as policy,capacity_v6_intent as V,capacity_v7_renewal as Y
def motion(desc):
 l=f.ledger;b=l.transaction(R.KIND,'governance',{'component':'evm','successor':desc,'previous':digest('evolution-capability-v1',R.active(l.state,'evm')),'constitution':C.pin(),'parent':l.tip,'state_root':l.state_commitment(),'height':l.height+1},valid_for=1)
 approvals={k:wallet.sign_message(backend,keys[k],L.tx_message(b)) for k in sorted(l.state['governors'])[:l.quorum]};proof=wallet.sign_message(backend,reviewers['evm'],L.proof_message(b));include(L.envelope(b,approvals=approvals,proof=proof))
t=dict.fromkeys(policy.DIMS,0);t.update(gas=8_000_000,wire_bytes=120000,calldata_bytes=49152,account_reads=128,account_writes=24,slot_reads=512,slot_writes=256,state_reply_bytes=300000,log_bytes=8192,return_bytes=16384,storage_growth_bytes=300000,runtime_code_bytes=24576)
b=dict(t,gas=10_000_000,wire_bytes=200000)
e={'schema':'capacity-measurement-v1','mode':policy.NATIVE,'source_commit':SRC,'measurement_sha256':hashlib.sha256(b'SYNTHETIC AGI LAB CAPACITY; NOT FIELD MEASUREMENT').hexdigest(),'tx_qualified':t.copy(),'block_qualified':b.copy()}
p={'schema':policy.PROFILE,'mode':policy.NATIVE,'source_commit':SRC,'predecessor':policy.commitment(R.active(f.ledger.state,'evm')),'activation_height':f.ledger.height+1,'evidence':policy.commitment(e),'tx':t,'block':b,'rates':dict.fromkeys(policy.DIMS,1),'base_fee':3}
reservation={'policy':p,'measurement':e,'overhead':dict(policy.zeros(),wire_bytes=40000)}
desc=R.descriptor(V.PROFILE,SRC,prague.dependencies(),V.specification(reservation),digest('capacity-v6-measurement',e),reservation=reservation);motion(desc)
renewed=deepcopy(reservation);renewed['first_activation']=p['activation_height'];renewed['policy'].update(predecessor=policy.commitment(desc),activation_height=f.ledger.height+1,rates=dict(p['rates'],gas=2))
desc=R.descriptor(Y.PROFILE,SRC,prague.dependencies(),Y.specification(renewed),digest('capacity-v6-measurement',e),reservation=renewed);motion(desc)
assert R.active(f.ledger.state,'evm')==desc and f.ledger.compute_config()['evm']==V.PROFILE
print('V7 ACTUAL ACTIVATED',f.ledger.height,flush=True)
def address(actor):return '0x'+evm.native_address(f.ledger.state['accounts'][actor]['compute_id'])
def encode(abi,kind,args,method=None,result=None):
 from ethereum.crypto.hash import keccak256
 def word(v):
  if isinstance(v,str):v=int(v,16) if v.startswith('0x') else int(v)
  return int(v).to_bytes(32,'big')
 def is_dynamic(t):return t in ('string','bytes') or t.endswith('[]')
 def size(t):return 32*int(t.rsplit('[',1)[1][:-1]) if '[' in t and not t.endswith('[]') else 32
 def pack(t,v):
  if t in ('string','bytes'):
   b=v.encode() if t=='string' else bytes.fromhex(v.removeprefix('0x'))
   return word(len(b))+b+b'\0'*((-len(b))%32)
  if '[' in t:
   sub=t.rsplit('[',1)[0];b=b''.join(pack(sub,x) for x in v)
   return word(len(v))+b if t.endswith('[]') else b
  return word(v)
 if kind=='constructor':row=next((x for x in abi if x['type']=='constructor'),{'inputs':[]})
 else:row=next(x for x in abi if x['type']=='function' and x['name']==method and len(x['inputs'])==len(args)) if kind=='function' else next(x for x in abi if x['type']=='function' and x['name']==method)
 if kind=='decode':
  out=[];raw=bytes.fromhex(result)
  for i,o in enumerate(row['outputs']):
   v=raw[i*32:(i+1)*32];out.append('0x'+v[-20:].hex() if o['type']=='address' else str(int.from_bytes(v,'big')))
  return json.dumps(out)
 types=[x['type'] for x in row['inputs']];base=sum(size(t) for t in types);heads=[];tail=b''
 for typ,v in zip(types,args,strict=True):
  raw=pack(typ,v)
  if is_dynamic(typ):heads.append(word(base+len(tail)));tail+=raw
  else:heads.append(raw)
 prefix=keccak256((method+'('+','.join(types)+')').encode())[:4] if kind=='function' else b''
 return (prefix+b''.join(heads)+tail).hex()
def signed(actor,action,msg,label,expected='success'):
 l=f.ledger;orig=l.state['accounts'][actor];msg=dict(msg,reservation=dict(t,gas=msg['gas']));p=N.proposal(l,actor,action,msg)['payload'];b=l.transaction('compute',actor,p,valid_for=1);item=L.envelope(b,wallet.sign_message(backend,keys[actor],L.tx_message(b)));include(item);k=transaction_id(item);l=f.ledger;r=N.verify_record_proof(N.record_proof(l,'receipts',k),l.state_commitment(),'receipts',k);assert r==l.state['compute']['receipts'][k];assert l.state['accounts'][actor]['nonce']==orig['nonce']+1
 result=r['evm'];row={'label':label,'actor':actor,'action':action,'height':l.height,'txid':k,'block':l.tip,'outcome':result['outcome'],'address':result['address'],'gas':result['gas_used'],'receipt_sha':digest('contract-test-receipt',r),'expected':expected,'fee':r['fee'],'timestamp':l.state['certified_time']['timestamp']};logs.append(row);save(run/'results.json',logs);print('CERTIFIED',row,flush=True);return result

def deploy(kind,name,args=(),actor='sponsor-0',expected='success',key=None):
 fn,a=artifacts[kind,name];code=a['evm']['bytecode']['object'];refs=a['evm']['bytecode']['linkReferences'];chars=list(code)
 for libfn,d in refs.items():
  for lib,locs in d.items():
   for loc in locs:
    addr=addresses[(kind,lib)].removeprefix('0x');assert len(addr)==loc['length']*2;chars[loc['start']*2:(loc['start']+loc['length'])*2]=addr
 code=''.join(chars)+encode(a['abi'],'constructor',list(args));r=signed(actor,'evm_create',{'data':code,'value':0,'gas':8_000_000},kind+':deploy:'+name,expected)
 if r['outcome']=='success':
  addr=r['address'];addresses[(kind,key or name)]='0x'+addr;runtime=f.ledger.state['compute']['evm'][addr]['code'];assert len(runtime)==len(a['evm']['deployedBytecode']['object']);
  # For contracts with links/immutables, compare everything except their exact compiler-declared byte ranges.
  template=list(a['evm']['deployedBytecode']['object']); comp=a['evm']['deployedBytecode']; ranges=[]
  for libs in comp['linkReferences'].values():
   for locs in libs.values():ranges+=locs
  for locs in comp.get('immutableReferences',{}).values():ranges+=locs
  if a['evm']['bytecode']['linkReferences'] or ranges:
   for libfn,libs in comp['linkReferences'].items():
    for lib,locs in libs.items():
     for loc in locs:template[loc['start']*2:(loc['start']+loc['length'])*2]=addresses[kind,lib].removeprefix('0x')
   for locs in comp.get('immutableReferences',{}).values():
    for loc in locs:template[loc['start']*2:(loc['start']+loc['length'])*2]=runtime[loc['start']*2:(loc['start']+loc['length'])*2]
   if name in ['UriUtils','TransferUtils','BondMath','ReputationMath','ENSOwnership','NftEligibility','JobSettlement','JobValidation','EnsLabelUtils'] and runtime[:2]=='73' and ''.join(template)[:42]=='73'+'0'*40:template[2:42]=addr
   assert ''.join(template)==runtime,(name,'compiled runtime mismatch')
  else:
   # Solidity library runtime self-address may be modified at creation (PUSH20).
   if kind=='agi' and name in ['UriUtils','TransferUtils','BondMath','ReputationMath','ENSOwnership','NftEligibility','JobSettlement','JobValidation','EnsLabelUtils'] and runtime[:2]=='73' and ''.join(template)[:42]=='73'+'0'*40:
    assert runtime[42:]==''.join(template)[42:]
   else:assert ''.join(template)==runtime,(name,'compiled runtime mismatch')
  print('RUNTIME_BYTES',name,len(runtime)//2,flush=True)
 return r

def call(kind,name,method,args=(),actor='sponsor-0',expected='success',key=None):
 _,a=artifacts[kind,name];to=addresses[(kind,key or name)].removeprefix('0x');code=f.ledger.state['compute']['evm'][to]['code'];data=encode(a['abi'],'function',list(args),method);return signed(actor,'evm_call',{'data':data,'value':0,'gas':2_000_000,'to':to,'code':evm.code_commitment(code)},kind+':'+name+':'+method,expected)

def read(kind,name,method,args=(),actor='sponsor-0',key=None):
 _,a=artifacts[kind,name];to=addresses[(kind,key or name)].removeprefix('0x');code=f.ledger.state['compute']['evm'][to]['code'];data=encode(a['abi'],'function',list(args),method);r=prague_client.query(f.ledger,actor,to,evm.code_commitment(code),data,gas=2_000_000);assert r['outcome']=='success';return json.loads(encode(a['abi'],'decode',[],method,r['output']))

try:
 owner=address('sponsor-0');buyer=address('sponsor-1');worker=address('worker-0');rev=address('reviewer-0')
 for lib in ['UriUtils','TransferUtils','BondMath','ReputationMath','ENSOwnership','NftEligibility','JobSettlement','JobValidation']:
  assert deploy('agi',lib)['outcome']=='success'
 for n in ['MockUSDCControls','MockENSRegistry','MockNameWrapper','MockERC721','MockENSJobPages','MockPublicResolver']:
  assert deploy('agi',n,[])['outcome']=='success'
 token=addresses['agi','MockUSDCControls'];ens=addresses['agi','MockENSRegistry'];wrapper=addresses['agi','MockNameWrapper'];zero='0x'+'00'*32
 from ethereum.crypto.hash import keccak256
 def namehash(n):
  h=bytes(32)
  for x in reversed(n.split('.')):h=keccak256(h+keccak256(x.encode()))
  return '0x'+h.hex()
 roots=[namehash(x) for x in ['club.agi.eth','agent.agi.eth','alpha.club.agi.eth','alpha.agent.agi.eth']]
 mgrargs=[token,'ipfs://',[ens,wrapper],roots,[zero,zero],[address('sponsor-2'),address('sponsor-3')],owner];chainid=int(f.ledger.chain_id[:16],16);print('ACTUAL_CHAIN_ID',chainid,flush=True)
 assert deploy('agi','AGIJobManagerOriginal',mgrargs,expected='reverted')['outcome']=='reverted'
 assert deploy('agi','AGIJobManager',mgrargs+[str(chainid^1)],expected='reverted')['outcome']=='reverted'
 assert deploy('agi','AGIJobManager',mgrargs+[str(chainid)])['outcome']=='success'
 assert deploy('agi','ENSJobPages',[ens,wrapper,addresses['agi','MockPublicResolver'],roots[0],'club.agi.eth',owner])['outcome']=='success'
 assert deploy('agi','AGIJobPages',['ipfs://test/','https://example.invalid/test/',owner])['outcome']=='success'
 manager=addresses['agi','AGIJobManager'];assert deploy('agi','AGIReviewEscrow',[manager])['outcome']=='success'
 assert read('agi','AGIJobManager','owner')[0].lower()==owner.lower()
 for name,args,who in [('addAdditionalAgent',[worker],'sponsor-0'),('addAdditionalValidator',[rev],'sponsor-0'),('unpauseIntake',[],'sponsor-0')]:assert call('agi','AGIJobManager',name,args,actor=who)['outcome']=='success'
 value=100_000_000
 for method,args,who in [('mint',[buyer,value*10],'sponsor-0'),('mint',[worker,value*10],'sponsor-0'),('approve',[manager,value*2],'sponsor-1'),('approve',[manager,value],'worker-0')]:assert call('agi','MockUSDCControls',method,args,actor=who)['outcome']=='success'
 stages=[('createJob',['ipfs://test-spec',value,3600,'Test only'],'sponsor-1','success'),('applyForJob',[0,'',[]],'worker-0','success'),('requestJobCompletion',[0,'ipfs://test-result'],'worker-0','success'),('acceptJob',[0],'reviewer-0','reverted'),('acceptJob',[0],'sponsor-1','success'),('acceptJob',[0],'sponsor-1','reverted'),('createJob',['ipfs://test-refund',value,3600,'Test refund'],'sponsor-1','success'),('cancelJob',[1],'sponsor-1','success'),('cancelJob',[1],'sponsor-1','reverted')]
 for method,args,who,expected in stages:assert call('agi','AGIJobManager',method,args,actor=who,expected=expected)['outcome']==expected
 reserves={n:read('agi','AGIJobManager',n)[0] for n in ['lockedEscrow','lockedAgentBonds','lockedValidatorBonds','lockedDisputeBonds','lockedClaims']};assert set(reserves.values())=={'0'};assert read('agi','MockUSDCControls','balanceOf',[manager])==['0'];save(run/'application-settlement.json',reserves);print('NATIVE PORT LIFECYCLE PASS',reserves,flush=True)

except Exception as e:
 save(run/'failure.json',{'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()});print('FAILURE',traceback.format_exc(),flush=True);raise
finally:
 pin=state_head(f.ledger);save(run/'pin.json',pin);save(run/'addresses.json',{str(k):v for k,v in addresses.items()});save(run/'summary.json',{'scope':'disposable local certified-time Prague, shared administration; not deployed R3.18 mixed-lab or AWS','source':SRC,'agi':AGI,'created':sum(x['action']=='evm_create' and x['outcome']=='success' for x in logs),'calls':sum(x['action']=='evm_call' and x['outcome']=='success' for x in logs),'reverts':sum(x['outcome']=='reverted' for x in logs),'supply':supply,'pin':pin})
 print('BEGIN KEYLESS REPLAY',pin,flush=True)
 from contextlib import closing
 with closing(NativeHistory(g,pin['chain_id'],lambda h:f.seals[h-1],backend=StandardCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3'))) as history:
  # The terminal recent-receipt map is bounded. Authenticate original receipts at their certified heights.
  by_height={row['height']:row for row in logs};assert len(by_height)==len(logs)
  checked=0
  for height in range(1,pin['height']+1):
   body=f.seals[height-1]['native_block']['body']
   chain,_=history.advance(height,L.block_id(body))
   assert chain.state_commitment()==body['state_root'] and sdk.native_supply(chain)['total']==supply
   if height in by_height:
    row=by_height[height];txid=row['txid']
    rec=N.verify_record_proof(N.record_proof(chain,'receipts',txid),chain.state_commitment(),'receipts',txid)
    assert digest('contract-test-receipt',rec)==row['receipt_sha']
    checked+=1
  assert state_head(chain)==pin and checked==len(logs)
 print('KEYLESS REPLAY PASS',pin['height'],'historical receipts',checked,flush=True)

