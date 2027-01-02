import json,sqlite3,sys,time,hashlib, tempfile
from copy import deepcopy
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.client import HTTPConnection
from cryptogenesis import ledger as L,codec,crypto,wallet
from cryptogenesis.submission import transaction_id
from qualification.round_transcript import _Rules,_Signer
from qualification.distributed_peer import signed_message,leader
from qualification.chained_peer import verify_seal,SEAL_FORMAT
from committee_packet_channels import ChannelReceiver,publish,Handler
from committee_packet_delta import get_group
from committee_large_native_frames import *

class NetworkHandler(Handler):
    def do_GET(self):
        if self.path.startswith('/seal-frame/'):
            data=self.server.frame_data.get(self.path)
            self.send_response(200 if data is not None else 404);self.send_header('Content-Length',str(len(data) if data is not None else 0));self.end_headers()
            if data is not None:self.wfile.write(data)
        else:super().do_GET()
def get(port,path,n):
    c=HTTPConnection('127.0.0.1',port,timeout=10)
    try:
        c.request('GET',path);r=c.getresponse();need(r.status==200,'HTTP')
        data=r.read(n+1);need(len(data)==n,'HTTP_SIZE')
        return data
    finally:c.close()
def refuse(fn,label,observations):
    try:fn()
    except (ValueError,KeyError,TypeError) as ex:
        observations.append(dict(label=label,reason=str(ex)))
    else:raise ValueError('unexpected acceptance: '+label)
def main(root):
    root.mkdir();t0=time.monotonic();c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
    names=tuple(f'validator-{i:03}' for i in range(1,116))
    gov=tuple(f'governor-{i}' for i in range(1,5))
    keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in (*names,*gov,'alice','bob')}
    def pol(n):return L.make_policy(keys[n].values())
    roster={n:pol(n) for n in names}
    genesis=L.make_genesis({'alice':{'balance':1000000000,'policy':pol('alice')},'bob':{'balance':0,'policy':pol('bob')}},roster,PREFIX+sha(codec.canonical(roster)),pq_only=True,native_rounds=True,sustained_rounds=True,validator_replacement=True,governors={g:pol(g) for g in gov},native_asset={'symbol':'TEST','decimals':0},validator_capacity=L.COMPONENT_TEST_PROFILE)
    (root/'genesis.json').write_bytes(codec.canonical(genesis));print('GENESIS PREPARED',flush=True)
    observations=[];refuse(lambda:L.Ledger(genesis,c),'ordinary native component profile still refuses 115',observations)
    base=FramedLedger(genesis,c);need(base.quorum==77,'QUORUM')
    b=base.transaction('transfer','alice',{'to':'bob','amount':888});intent=L.envelope(b,wallet.sign_message(c,keys['alice'],L.tx_message(b)))
    proposal=base.prepare_block([intent]);rules=_Rules.from_certified_parent(base,[proposal]);cid=L.block_id(proposal)
    active=names[1:78];identity=active[0];need(leader(names,0,1)==names[0] not in active and leader(names,1,1)==identity,'OFFLINE_LEADER')
    with tempfile.TemporaryDirectory(prefix='scale-test-private-',dir=root.parent) as work:
      work=Path(work)
      server=ThreadingHTTPServer(('127.0.0.1',0),NetworkHandler)
      server.channel_snapshot=publish([]);server.framed_seals={};server.frame_data={}
      server.max_packet_count=server.max_channel_count=server.max_packet_bytes=0;server.captured_over100=True
      server.capture_path=work/'capture'
      Thread(target=server.serve_forever,daemon=True).start()
      received=ChannelReceiver(); sealbox={}
      store=FramedStore(work/'observer',genesis,validator=identity,keys=keys[identity],crypto=c)
      rounddb=sqlite3.connect(work/'primary.sqlite3',isolation_level=None)
      def install(peer,block):
          seal=dict(format=SEAL_FORMAT,anchor=rules.anchor,proposal=peer.inbox[('proposal',1,cid,identity)],timeouts=[peer.quorum('timeout',0)],prior_prevotes=None,prevotes=peer.proof('prevote',1,cid),precommits=peer.finality,native_block=block)
          man,frames=pack(base,seal)
          for i,f in enumerate(frames):server.frame_data[f'/seal-frame/{i}']=f
          verified=authenticate(base,man,lambda i,n:get(server.server_port,f'/seal-frame/{i}',n))
          need(verified.height==1,'DETACHED_HEIGHT');store.commit(block)
          need(store.ledger.state==verified.state and store.ledger.tip==verified.tip,'NATIVE_MISMATCH')
          sealbox.update(man=man,frames=frames,seal=seal,receipt=store.ledger.tip,state=store.ledger.state_commitment())
          return True
      peer=FramedPeer(identity,store,rounddb,rules,[proposal],keys[identity],server,None,install=install,round_wait=9999)
      others={}
      for n in active[1:]:
          d=sqlite3.connect(work/(n+'.sqlite3'),isolation_level=None);others[n]=(d,_Signer(d,rules,n,keys[n]))
      def deliver(rows):
          # Actual HTTP channel index + greedily bounded packet groups, then native Peer.receive.
          server.channel_snapshot=publish(rows)
          for p in received.pull(server.server_port):peer.receive(p)
      timeouts=[]
      for n in active:
          p=dict(kind='timeout',validator=n,round=0);p['signatures']=wallet.sign_message(c,keys[n],signed_message(rules,p));timeouts.append(p)
      deliver(timeouts);peer.consensus();need(peer.number==1,'TIMEOUT_QUORUM')
      # Native journal contains over-limit proof; force local reopen before proposal.
      rounddb.close();store.close()
      store=FramedStore(work/'observer',genesis,validator=identity,keys=keys[identity],crypto=c)
      rounddb=sqlite3.connect(work/'primary.sqlite3',isolation_level=None)
      peer=FramedPeer(identity,store,rounddb,rules,[proposal],keys[identity],server,None,install=install,round_wait=9999)
      need(peer.number==1 and len(peer.timeout_quorums[0])==77,'DURABLE_TIMEOUT')
      peer.started=time.monotonic()-2;peer.consensus()
      need(peer.own['proposal',1]['prior']==-1,'NATIVE_LEADER_PROPOSAL')
      pv=[]
      for n,(_,signer) in others.items():
          sig=signer.vote(1,'prevote',cid);pv.append(dict(kind='prevote',validator=n,round=1,proposal=cid,signatures=sig))
      deliver(pv);peer.consensus();prevote=peer.proof('prevote',1,cid);need(len(prevote['signatures'])==77,'PREVOTES')
      print('77 PREVOTES VERIFIED',flush=True)
      pc=[]
      for n,(_,signer) in others.items():
          sig=signer.vote(1,'precommit',cid,prevote);pc.append(dict(kind='precommit',validator=n,round=1,proposal=cid,signatures=sig))
      deliver(pc);peer.consensus();need(len(peer.finality['signatures'])==77,'FINALITY')
      print('77 PRECOMMITS VERIFIED',flush=True)
      # Cold reopen must reconstruct native finality proof before application.
      rounddb.close();store.close()
      store=FramedStore(work/'observer',genesis,validator=identity,keys=keys[identity],crypto=c)
      rounddb=sqlite3.connect(work/'primary.sqlite3',isolation_level=None)
      peer=FramedPeer(identity,store,rounddb,rules,[proposal],keys[identity],server,None,install=install,round_wait=9999)
      need(len(peer.finality['signatures'])==77,'DURABLE_FINALITY')
      # The journal retains native finality but prevotes and proposal are recovered
      # from authenticated original packets (as happens after a real reconnect).
      leaderpacket=dict(kind='proposal',validator=identity,round=1,proposal=cid,prior=-1)
      # Own proposal is already restored from its outbox. Deliver all remote prevotes exactly.
      deliver(pv);need(len(peer.proof('prevote',1,cid)['signatures'])==77,'REJOIN_PREVOTES')
      av=[]
      for n in active[1:]:
          sig=wallet.sign_message(c,keys[n],base.finality_message(proposal))
          av.append(dict(kind='application',validator=n,proposal=cid,signatures=sig))
      deliver(av);peer.apply();need(peer.completed and sealbox,'NATIVE_BLOCK')
      print('77 NATIVE APPLICATION VOTES CERTIFIED',flush=True)
      # Old wire limits now explicitly reproduced using actual signatures, not dummy data.
      cert=sealbox['seal']['native_block']['certificate']
      refuse(lambda:codec.canonical(cert),'legacy signature map exceeds frame',observations)
      refuse(lambda:codec.canonical(sealbox['seal']['native_block']),'legacy complete block exceeds frame',observations)
      raw=codec.canonical(sealbox['seal'],max_bytes=derived_bounds(base)['seal'])
      man=sealbox['man'];frames=sealbox['frames']
      need(len(frames)>1 and all(len(f)<=codec.MAX_BYTES for f in frames),'BOUNDED_WIRE')
      # An independent fresh Store authenticates the reconstructed block and restores from disk.
      observer=FramedStore(work/'keyless',genesis,crypto=c)
      reconstructed=unpack(base,man,lambda i,n:get(server.server_port,f'/seal-frame/{i}',n))
      observer.commit(reconstructed['native_block']);observer.close()
      observer=FramedStore(work/'keyless',genesis,crypto=c)
      need(observer.ledger.state_commitment()==store.ledger.state_commitment(),'KEYLESS_RESTART')
      # Full native verification after reassembly, with adversarial edits including
      # a cleanly rehashed manifest that cannot substitute for actual signatures.
      def failseal(change):
          bad=deepcopy(sealbox['seal']);change(bad)
          m,f=pack(base,bad);authenticate(base,m,lambda i,n:f[i])
      altered=bytearray(frames[0]);altered[0]^=1
      refuse(lambda:authenticate(base,man,lambda i,n:bytes(altered) if i==0 else frames[i]),'changed frame',observations)
      refuse(lambda:authenticate(base,man,lambda i,n:frames[-1] if i==0 else frames[i]),'wrong frame order',observations)
      refuse(lambda:authenticate(base,man,lambda i,n:b'' if i==0 else frames[i]),'missing frame',observations)
      def sigchange(s):
          a=s['native_block']['certificate'];n=next(iter(a));g=L.PQ_ONLY_ALGORITHMS[0];x=a[n][g];a[n][g]=('A' if x[0]!='A' else 'B')+x[1:]
      refuse(lambda:failseal(sigchange),'rehash altered native signature',observations)
      refuse(lambda:failseal(lambda s:s['native_block']['certificate'].pop(next(iter(s['native_block']['certificate'])))),'subquorum',observations)
      refuse(lambda:failseal(lambda s:s['precommits'].__setitem__('round',0)),'wrong signed phase round',observations)
      badman=codec.loads(man);badman['total']=derived_bounds(base)['seal']+1
      refused_reads=[]
      refuse(lambda:authenticate(base,codec.canonical(badman),lambda i,n:refused_reads.append(i)),'oversized aggregate refused before fetch',observations)
      need(not refused_reads,'UNBOUNDED_FETCH')
      badman=codec.loads(man);badman['parent']='wrong'
      refuse(lambda:authenticate(base,codec.canonical(badman),lambda i,n:refused_reads.append(i)),'wrong parent refused before fetch',observations)
      need(not refused_reads,'WRONG_CONTEXT_FETCH')
      need(observer.ledger.state['accounts']['bob']['balance']==888 and sum(a['balance'] for a in observer.ledger.state['accounts'].values())==1000000000,'SUPPLY')
      # Preserve only public verification material, not wallet keys or private signer DBs.
      (root/'seal-manifest.json').write_bytes(man)
      for i,f in enumerate(frames):(root/f'frame-{i:03}.bin').write_bytes(f)
      summary=dict(scope='fixed 115-seat disposable valueless TEST, 77 real signing identities with 76 distinct native sign journals plus one native Peer, one HTTP fan-in and two separate Stores; common administration, no 115-peer all-to-all or rotation qualification',origin=base.chain_id,height=1,roster=115,quorum=77,offline=38,round=1,signature_map_bytes=len(codec.canonical(cert,max_bytes=derived_bounds(base)['block'])),native_block_bytes=len(codec.canonical(sealbox['seal']['native_block'],max_bytes=derived_bounds(base)['block'])),seal_bytes=len(raw),frames=[len(f) for f in frames],total_signature_components=2*(77*4+1),payment_id=transaction_id(intent),tip=observer.ledger.tip,state_root=observer.ledger.state_commitment(),balance=observer.ledger.state['accounts']['bob']['balance'],supply=1000000000,observations=observations,elapsed_ms=round((time.monotonic()-t0)*1000))
      (root/'summary.json').write_bytes(codec.canonical(summary));print(json.dumps(summary),flush=True)
      for d,_ in others.values():d.close()
      observer.close();rounddb.close();store.close();server.shutdown();server.server_close()
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
