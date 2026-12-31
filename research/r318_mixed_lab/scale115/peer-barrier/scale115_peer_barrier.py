"""Separate 115-seat TEST origin. 77 native Peer processes, nonauthoritative phase
barrier relay; no claim of asynchronous, geographically independent operators."""
import multiprocessing as mp, os, time, sqlite3, tempfile, sys, traceback
from pathlib import Path
from types import SimpleNamespace
from threading import Thread
from http.server import ThreadingHTTPServer
from http.client import HTTPConnection
from cryptogenesis import ledger as L, codec, crypto, wallet
from cryptogenesis.submission import transaction_id
from qualification.round_transcript import _Rules
from qualification.distributed_peer import leader
from qualification.chained_peer import SEAL_FORMAT,verify_seal
from committee_packet_channels import ChannelReceiver,publish,Handler
from committee_large_native_frames import FramedLedger,FramedStore,FramedPeer,pack,authenticate,sha,need,PREFIX

def fetch(port,path,n=None):
    with HTTPConnection('127.0.0.1',port,timeout=120) as c:
        c.request('GET',path);r=c.getresponse();need(r.status==200,'RELAY_HTTP')
        size=int(r.getheader('Content-Length'));need(0<size<=codec.MAX_BYTES and (n is None or size==n),'RELAY_LIMIT')
        raw=r.read(size+1);need(len(raw)==size,'RELAY_LENGTH');return raw
# HTTPConnection lacks context manager on some Python versions.
def fetch(port,path,n=None):
    c=HTTPConnection('127.0.0.1',port,timeout=120)
    try:
        c.request('GET',path);r=c.getresponse();need(r.status==200,'RELAY_HTTP')
        size=int(r.getheader('Content-Length'));need(0<size<=codec.MAX_BYTES and (n is None or size==n),'RELAY_LIMIT')
        raw=r.read(size+1);need(len(raw)==size,'RELAY_LENGTH');return raw
    finally:c.close()

def worker(pipe,home,genesis,identity,keys,proposal,port,representative):
    try:
        c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
        home=Path(home);home.mkdir()
        base=FramedLedger(genesis,c);rules=_Rules.from_certified_parent(base,[proposal]);cid=L.block_id(proposal)
        stub=SimpleNamespace(max_packet_count=0,max_channel_count=0,max_packet_bytes=0,captured_over100=True)
        def install(peer,block):
            seal=dict(format=SEAL_FORMAT,anchor=rules.anchor,proposal=peer.inbox[('proposal',1,cid,leader(peer.roster,1,1))],timeouts=[peer.quorum('timeout',0)],prior_prevotes=None,prevotes=peer.proof('prevote',1,cid),precommits=peer.finality,native_block=block)
            # All peers run the native seal verifier independently. Only the
            # representative writes the key-free full proof, not per-peer secrets.
            verified=verify_seal(base,seal)
            store.commit(block)
            need(verified.tip==store.ledger.tip and verified.state==store.ledger.state,'STATE_MISMATCH')
            man,frames=pack(base,seal)
            if representative:
                (home/'seal-manifest.json').write_bytes(man)
                for i,f in enumerate(frames):(home/f'frame-{i:03}.bin').write_bytes(f)
            receipt['seal_manifest']=sha(man)
            return True
        receipt={}
        def reopen():
            global unused
            s=FramedStore(home/'store',genesis,validator=identity,keys=keys,crypto=c)
            d=sqlite3.connect(home/'round.sqlite3',isolation_level=None)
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
            if cmd=='timeout':
                peer.started=time.monotonic()-peer.round_wait-1;peer.consensus()
                out=peer.own['timeout',0]
            elif cmd=='advance':
                deliver();peer.consensus();need(peer.number==1,'TIMEOUT_ADVANCE')
                # Reopen exact durable timeout in every independent process.
                db.close();store.close();store,db,peer=reopen()
                need(peer.number==1 and len(peer.timeout_quorums[0])==77,'TIMEOUT_REOPEN')
                peer.started=time.monotonic()-2;peer.consensus()
                out=peer.own.get(('proposal',1))
            elif cmd=='prevote':
                deliver();peer.consensus();out=peer.own['prevote',1]
            elif cmd=='precommit':
                deliver();peer.consensus();out=peer.own['precommit',1]
            elif cmd=='application':
                deliver();peer.consensus();need(len(peer.finality['signatures'])==77,'FINALITY')
                db.close();store.close();store,db,peer=reopen()
                need(len(peer.finality['signatures'])==77 and peer.reopened_lock[1]==cid,'FINALITY_REOPEN')
                deliver();peer.apply();out=peer.own['application',None]
            elif cmd=='commit':
                deliver();peer.apply();need(peer.completed,'NATIVE_COMMIT')
                tip=store.ledger.tip;state=store.ledger.state_commitment()
                db.close();store.close()
                # Keyless cold reopen from the actual native local Store.
                store=FramedStore(home/'store',genesis,crypto=c)
                need(store.ledger.tip==tip and store.ledger.state_commitment()==state,'COLD_REOPEN')
                balances={k:v['balance'] for k,v in store.ledger.state['accounts'].items()}
                out=dict(identity=identity,pid=os.getpid(),tip=tip,state=state,balances=balances,seal_manifest=receipt['seal_manifest'],timeout_reopened=True,finality_reopened=True,receipt_reopened=True)
            else:raise ValueError(cmd)
            pipe.send(('ok',out))
        store.close()
    except BaseException:
        try:pipe.send(('error',traceback.format_exc()))
        except BaseException:pass
        raise
    finally:pipe.close()

def main(root):
    root.mkdir();t=time.monotonic()
    c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
    names=tuple(f'validator-{i:03}' for i in range(1,116));gov=tuple(f'governor-{i}' for i in range(1,5))
    keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in (*names,*gov,'alice','bob')}
    def pol(n):return L.make_policy(keys[n].values())
    roster={n:pol(n) for n in names}
    genesis=L.make_genesis({'alice':{'balance':1000000000,'policy':pol('alice')},'bob':{'balance':0,'policy':pol('bob')}},roster,PREFIX+sha(codec.canonical(roster)),pq_only=True,native_rounds=True,sustained_rounds=True,validator_replacement=True,governors={g:pol(g) for g in gov},native_asset={'symbol':'TEST','decimals':0},validator_capacity=L.COMPONENT_TEST_PROFILE)
    base=FramedLedger(genesis,c);need(base.quorum==77,'QUORUM')
    b=base.transaction('transfer','alice',{'to':'bob','amount':888});intent=L.envelope(b,wallet.sign_message(c,keys['alice'],L.tx_message(b)))
    proposal=base.prepare_block([intent]);active=names[1:78];need(leader(names,0,1) not in active and leader(names,1,1)==active[0],'LEADER')
    (root/'genesis.json').write_bytes(codec.canonical(genesis))
    print('GENESIS',flush=True)
    ctx=mp.get_context('spawn')
    with tempfile.TemporaryDirectory(prefix='private-peer-barrier-',dir=root.parent) as tmp:
        home=Path(tmp);server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={}
        Thread(target=server.serve_forever,daemon=True).start()
        children=[]
        def read(pipe,expected):
            need(pipe.poll(600),'PEER_TIMEOUT');status,val=pipe.recv();need(status==expected,str(val));return val
        try:
            for index,n in enumerate(active):
                parent,child=ctx.Pipe()
                p=ctx.Process(target=worker,args=(child,home/n,genesis,n,keys[n],proposal,server.server_port,index==0))
                p.start();child.close();children.append((p,parent))
                # Spawn waves, avoiding oversubscription only in this fixture.
                if (index+1)%9==0 or index+1==len(active):
                    for _,pipe in children[(index//9)*9:index+1]:read(pipe,'ready')
            keys.clear()
            print('77 NATIVE PEER PROCESSES READY',flush=True)
            allpackets=[];timings={}
            for phase,count in [('timeout',77),('advance',1),('prevote',77),('precommit',77),('application',77),('commit',77)]:
                start=time.monotonic();rows=[]
                # Relay has no signer and no authority; phases are deliberate lab scheduling.
                for i in range(0,len(children),9):
                    group=children[i:i+9]
                    for _,pipe in group:pipe.send(phase)
                    for _,pipe in group:
                        val=read(pipe,'ok')
                        if val is not None:rows.append(val)
                need(len(rows)==count,'PHASE_COUNT '+phase)
                timings[phase]=round((time.monotonic()-start)*1000)
                if phase!='commit':
                    allpackets+=rows;server.channel_snapshot=publish(allpackets)
                print(phase, len(rows), timings[phase],flush=True)
            need(len({r['pid'] for r in rows})==77 and len({r['tip'] for r in rows})==1 and len({r['state'] for r in rows})==1 and len({r['seal_manifest'] for r in rows})==1,'ALL_PEERS_AGREE')
            need(all(r['balances']=={'alice':999999112,'bob':888} for r in rows),'SUPPLY')
            rep=home/active[0]
            for f in [rep/'seal-manifest.json',*sorted(rep.glob('frame-*.bin'))]:(root/f.name).write_bytes(f.read_bytes())
            man=(root/'seal-manifest.json').read_bytes()
            frames=sorted(root.glob('frame-*.bin'));verified=authenticate(base,man,lambda i,n:frames[i].read_bytes())
            need(verified.tip==rows[0]['tip'],'REPRESENTATIVE_TIP')
            summary=dict(scope='77 actual separate native Peer processes on one host, phase-barrier HTTP relay; 38 roster seats intentionally offline; disposable TEST; no independent administration or async BFT guarantee',origin=base.chain_id,roster=115,quorum=77,offline=38,round=1,tip=verified.tip,state=verified.state_commitment(),payment_id=transaction_id(intent),frames=[p.stat().st_size for p in frames],peers=rows,timings_ms=timings,elapsed_ms=round((time.monotonic()-t)*1000))
            (root/'summary.json').write_bytes(codec.canonical(summary));print('COMPLETE',summary['tip'],flush=True)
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
