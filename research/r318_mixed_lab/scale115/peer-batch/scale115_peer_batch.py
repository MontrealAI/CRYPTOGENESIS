"""Full rounds for native transfer batches on one disposable 115-seat TEST origin.
77 actual separate native Peer processes, nonauthoritative scheduled HTTP relay.
First round unavailable proposer; second normal round on same recovered Stores.
No asynchronous all-to-all, throughput or independent operators inferred."""
import multiprocessing as mp,os,time,sqlite3,tempfile,sys,traceback
from pathlib import Path
from types import SimpleNamespace
from threading import Thread
from http.server import ThreadingHTTPServer
from cryptogenesis import ledger as L,codec,crypto,wallet
from cryptogenesis.submission import transaction_id
from qualification.round_transcript import _Rules
from qualification.distributed_peer import leader
from qualification.chained_peer import SEAL_FORMAT,verify_seal
from committee_packet_channels import ChannelReceiver,publish,Handler
from committee_large_native_frames import FramedLedger,FramedStore,FramedPeer,pack,authenticate,sha,need,PREFIX
from scale115_peer_barrier import fetch

def worker(pipe,home,genesis,identity,keys,proposal,port,representative):
 try:
  c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
  home=Path(home);home.mkdir();base=FramedLedger(genesis,c);height=1;number=1
  rules=_Rules.from_certified_parent(base,[proposal]);cid=L.block_id(proposal);receipt={}
  stub=SimpleNamespace(max_packet_count=0,max_channel_count=0,max_packet_bytes=0,captured_over100=True)
  def install(peer,block):
   seal=dict(format=SEAL_FORMAT,anchor=rules.anchor,proposal=peer.inbox[('proposal',number,cid,leader(peer.roster,number,height))],timeouts=[peer.quorum('timeout',i) for i in range(number)],prior_prevotes=None,prevotes=peer.proof('prevote',number,cid),precommits=peer.finality,native_block=block)
   verified=verify_seal(base,seal);store.commit(block)
   need(verified.tip==store.ledger.tip and verified.state==store.ledger.state,'STATE_MISMATCH')
   man,frames=pack(base,seal);receipt['seal_manifest']=sha(man)
   if representative:
    p=home/f'height-{height}';p.mkdir()
    (p/'seal-manifest.json').write_bytes(man)
    for i,f in enumerate(frames):(p/f'frame-{i:03}.bin').write_bytes(f)
   return True
  def reopen():
   s=FramedStore(home/'store',genesis,validator=identity,keys=keys,crypto=c)
   d=sqlite3.connect(home/f'round-{height}.sqlite3',isolation_level=None)
   p=FramedPeer(identity,s,d,rules,[proposal],keys,stub,None,install=install,round_wait=999999)
   return s,d,p
  store,db,peer=reopen();receiver=ChannelReceiver()
  def deliver():
   raw=fetch(port,'/channels-index')
   for p in receiver.read(raw,lambda path,n:fetch(port,path,n)):peer.receive(p)
  pipe.send(('ready',os.getpid()))
  while True:
   cmd=pipe.recv()
   if cmd=='stop':break
   if isinstance(cmd,tuple) and cmd[0]=='next':
    need(height==1 and store.ledger.height==1,'FIRST_HEIGHT')
    base=store.ledger.fork();store.close();height=2;number=0;proposal=cmd[1]
    rules=_Rules.from_certified_parent(base,[proposal]);cid=L.block_id(proposal)
    receipt={};receiver=ChannelReceiver();store,db,peer=reopen()
    need(store.ledger.tip==base.tip and peer.number==0,'NEXT_PARENT')
    out=dict(pid=os.getpid(),parent=base.tip)
   elif cmd=='timeout':
    need(height==1,'TIMEOUT_ONLY_FIRST')
    peer.started=time.monotonic()-peer.round_wait-1;peer.consensus();out=peer.own['timeout',0]
   elif cmd=='advance':
    deliver();peer.consensus();need(peer.number==1,'TIMEOUT_ADVANCE')
    db.close();store.close();store,db,peer=reopen()
    need(peer.number==1 and len(peer.timeout_quorums[0])==77,'TIMEOUT_REOPEN')
    peer.started=time.monotonic()-2;peer.consensus();out=peer.own.get(('proposal',number))
   elif cmd=='propose':
    need(height==2 and peer.number==0,'NEXT_ROUND')
    peer.started=time.monotonic()-2;peer.consensus();out=peer.own.get(('proposal',number))
   elif cmd=='prevote':
    deliver();peer.consensus();out=peer.own['prevote',number]
   elif cmd=='precommit':
    deliver();peer.consensus();out=peer.own['precommit',number]
   elif cmd=='application':
    deliver();peer.consensus();need(len(peer.finality['signatures'])==77,'FINALITY')
    db.close();store.close();store,db,peer=reopen()
    need(len(peer.finality['signatures'])==77 and peer.reopened_lock[1]==cid,'FINALITY_REOPEN')
    deliver();peer.apply();out=peer.own['application',None]
   elif cmd=='commit':
    deliver();peer.apply();need(peer.completed,'NATIVE_COMMIT')
    tip=store.ledger.tip;state=store.ledger.state_commitment()
    db.close();store.close();store=FramedStore(home/'store',genesis,crypto=c)
    need(store.ledger.tip==tip and store.ledger.state_commitment()==state,'COLD_REOPEN')
    seen={}
    for h in range(1,height+1):
     for tx in store.block(h)['body']['transactions']:
      ident=transaction_id(tx);need(ident not in seen,'DUPLICATE');seen[ident]=h
    balances={k:v['balance'] for k,v in store.ledger.state['accounts'].items()}
    out=dict(identity=identity,pid=os.getpid(),tip=tip,state=state,balances=balances,seal_manifest=receipt['seal_manifest'],receipt_ids=seen,timeout_reopened=height==1,finality_reopened=True,receipt_reopened=True)
   else:raise ValueError(cmd)
   pipe.send(('ok',out))
  store.close()
 except BaseException:
  try:pipe.send(('error',traceback.format_exc()))
  except BaseException:pass
  raise
 finally:pipe.close()

def main(root):
 root.mkdir();t=time.monotonic();c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
 names=tuple(f'validator-{i:03}' for i in range(1,116));gov=tuple(f'governor-{i}' for i in range(1,5));actors=tuple(f'sender-{i:02}' for i in range(1,13))
 keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in (*names,*gov,*actors,'receiver')}
 def pol(n):return L.make_policy(keys[n].values())
 roster={n:pol(n) for n in names};accounts={a:{'balance':10000,'policy':pol(a)} for a in actors};accounts['receiver']={'balance':1000000000-12*10000,'policy':pol('receiver')}
 gen=L.make_genesis(accounts,roster,PREFIX+sha(codec.canonical(roster)),pq_only=True,native_rounds=True,sustained_rounds=True,validator_replacement=True,governors={g:pol(g) for g in gov},native_asset={'symbol':'TEST','decimals':0},validator_capacity=L.COMPONENT_TEST_PROFILE,native_batch={'max_transfers':64,'collect_ms':1000})
 base=FramedLedger(gen,c);need(base.quorum==77,'QUORUM')
 intents=[]
 for i,a in enumerate(actors):
  b=base.transaction('transfer',a,{'to':'receiver','amount':101+i});intents.append(L.envelope(b,wallet.sign_message(c,keys[a],L.tx_message(b))))
 # Native bytes determine grouping, not a new stage ceiling.
 cap=0
 for n in range(1,len(intents)+1):
  try:base.prepare_block(intents[:n])
  except ValueError:break
  else:cap=n
 need(cap==9,'MEASURED_BYTE_BOUND')
 proposal=base.prepare_block(intents[:cap]);active=names[1:78]
 need(leader(names,0,1) not in active and leader(names,1,1)==active[0] and leader(names,0,2)==active[0],'LEADERS')
 (root/'genesis.json').write_bytes(codec.canonical(gen));print('GENESIS',flush=True)
 ctx=mp.get_context('spawn')
 with tempfile.TemporaryDirectory(prefix='private-peer-batch-',dir=root.parent) as tmp:
  home=Path(tmp);server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={};Thread(target=server.serve_forever,daemon=True).start();children=[]
  def read(pipe,expected):
   need(pipe.poll(600),'PEER_TIMEOUT');status,val=pipe.recv();need(status==expected,str(val));return val
  def phase(cmd,count):
   start=time.monotonic();rows=[]
   for i in range(0,len(children),9):
    group=children[i:i+9]
    for _,p in group:p.send(cmd)
    for _,p in group:
     val=read(p,'ok')
     if val is not None:rows.append(val)
   need(len(rows)==count,'PHASE_COUNT '+str(cmd[0] if isinstance(cmd,tuple) else cmd))
   return rows,round((time.monotonic()-start)*1000)
  try:
   for index,n in enumerate(active):
    parent,child=ctx.Pipe();p=ctx.Process(target=worker,args=(child,home/n,gen,n,keys[n],proposal,server.server_port,index==0))
    p.start();child.close();children.append((p,parent))
    if (index+1)%9==0 or index+1==len(active):
     for _,pipe in children[(index//9)*9:index+1]:read(pipe,'ready')
   keys.clear();print('77 NATIVE PEER PROCESSES READY',flush=True);summaries=[]
   for height in (1,2):
    allpackets=[];timings={};server.channel_snapshot=publish([])
    if height==2:
     proposal=base.prepare_block(intents[cap:]);rows,elapsed=phase(('next',proposal),77)
     need(all(r['parent']==base.tip for r in rows),'ALL_PREDECESSORS');timings['next']=elapsed
    sequence=([('timeout',77),('advance',1)] if height==1 else [('propose',1)])+[('prevote',77),('precommit',77),('application',77),('commit',77)]
    for cmd,count in sequence:
     rows,ms=phase(cmd,count);timings[cmd]=ms
     if cmd!='commit':allpackets+=rows;server.channel_snapshot=publish(allpackets)
     print(height,cmd,len(rows),ms,flush=True)
    need(len({r['pid'] for r in rows})==77 and len({r['tip'] for r in rows})==1 and len({r['state'] for r in rows})==1 and len({r['seal_manifest'] for r in rows})==1,'ALL_PEERS_AGREE')
    executed=cap if height==1 else 12;expected={a:10000-101-i if i<executed else 10000 for i,a in enumerate(actors)};expected['receiver']=1000000000-12*10000+sum(101+i for i in range(executed))
    expected_ids={transaction_id(x):1 if i<cap else 2 for i,x in enumerate(intents[:executed])}
    need(all(r['balances']==expected and r['receipt_ids']==expected_ids for r in rows),'MATCHED_RECEIPTS_BALANCES')
    dest=root/f'height-{height}';dest.mkdir();rep=home/active[0]/f'height-{height}'
    for f in [rep/'seal-manifest.json',*sorted(rep.glob('frame-*.bin'))]:(dest/f.name).write_bytes(f.read_bytes())
    man=(dest/'seal-manifest.json').read_bytes();frames=sorted(dest.glob('frame-*.bin'))
    verified=authenticate(base,man,lambda i,n:frames[i].read_bytes());need(verified.tip==rows[0]['tip'],'REPRESENTATIVE_TIP')
    summary=dict(height=height,round=1 if height==1 else 0,tip=verified.tip,state=verified.state_commitment(),receipt_ids=expected_ids,frames=[p.stat().st_size for p in frames],peers=rows,timings_ms=timings)
    (dest/'summary.json').write_bytes(codec.canonical(summary));summaries.append(dict(height=height,tip=verified.tip,frames=summary['frames'],transactions=cap if height==1 else 12-cap,receipt_count=len(expected_ids)));base=verified
   result=dict(scope='77 actual native Peer processes, persistent Stores across two heights, 38 seats offline, authenticated phase barrier HTTP; not async all-to-all or independent operation',origin=base.chain_id,roster=115,quorum=77,offline=38,heights=summaries,final_balances=expected,elapsed_ms=round((time.monotonic()-t)*1000))
   (root/'summary.json').write_bytes(codec.canonical(result));print('COMPLETE',base.tip,flush=True)
  finally:
   for p,pipe in children:
    if p.is_alive():
     try:pipe.send('stop')
     except OSError:pass
   for p,pipe in children:
    p.join(3)
    if p.is_alive():p.terminate();p.join()
    pipe.close()
   server.shutdown();server.server_close()
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
