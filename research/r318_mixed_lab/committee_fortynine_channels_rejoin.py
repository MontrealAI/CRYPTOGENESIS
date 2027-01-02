"""Rejoin the sixteen stopped H65 local peers to the original certified H66.
No new proposal/vote permitted; existing source and unique wallets retained.
"""
import argparse,fcntl,os,time,shutil
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from cryptogenesis import codec,wallet
from qualification.distributed_peer import _Server
from qualification.chained_peer import verify_seal
from committee_fortynine_channels_viewchange import DurablePeer,DurableCohort,PrefixHandler,RegistryBound,read,e,need
from committee_framed_transport import seal_pull,read_persisted,hashof
from committee_packet_channels import Handler,publish

class RejoinPeer(DurablePeer):
    def poll(self,endpoints):
        if self.ledger.height>=self.terminal_height:return
        height=self.ledger.height+1
        for name,port in endpoints.items():
            if name==self.identity:continue
            seal=seal_pull(port,height)
            if seal is None:continue
            try:advanced=verify_seal(self.ledger,seal,self.proposals())
            except (ValueError,TypeError,KeyError):continue
            self._install_certified(seal,advanced,'peer-sync')
            return
        # No new consensus round, no new signature, no application vote.

def run_peer(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stop):
    server=_Server(reservation.getsockname(),Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate()
    server.wire=b'[]';server.channel_snapshot=publish([]);server.framed_seals={}
    server.max_packet_count=server.max_channel_count=server.max_packet_bytes=0;server.capture_path=Path(root)/identity/'packet-snapshot';server.captured_over100=False
    Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':.05}).start()
    peer=None
    try:
        peer=RejoinPeer(identity,Path(root)/identity,bound,commands,server,scenario);ready.value=1
        while not start.value:
            if stop.value:return
            time.sleep(.025)
        while not stop.value:
            peer.poll(endpoints);time.sleep(.035)
    finally:
        if peer:peer.close()
        server.shutdown();server.server_close()

def main(root,source):
    marker=wallet.read_json(root/'prepared.json');original=wallet.read_json(root/'summary.json')
    bound=read(root/'bound.json');need(e.manifest(source)==bound['edition'],'EXACT_EDITION')
    base=RegistryBound(bound)
    for h in range(1,66):base.commit(read(root/str(h))['block'])
    _,chosen=read_persisted(root/'framed-seal-66');after=verify_seal(base,chosen)
    need(after.tip==original['tip'] and original['origin']==base.chain_id,'ORIGINAL_FINALITY')
    cmd=root/'intents/66.json';need(hashof(cmd.read_bytes())==marker['command_sha256'],'ORIGINAL_COMMAND')
    work=root/'peer-work';roster=tuple(sorted(base.state['validators']));offline=set(marker['offline']);online=set(roster)-offline
    complete=root/'peer-round-evidence';prior=wallet.read_json(complete/'run-1-final.json')
    oldpids={s['identity']:s['pid'] for s in wallet.read_json(complete/'run-1-boot.json')['statuses']}
    need(set(x['identity'] for x in prior)==online and len(offline)==16 and len(online)==33,'ORIGINAL_QUORUM')
    def seal_hashes(p):return {f.name:hashof(f.read_bytes()) for f in sorted(p.glob('*.json'))}
    initial={n:seal_hashes(work/n/'framed-certificates/66') for n in online}
    for n in online:need(initial[n]=={k:v for k,v in seal_hashes(complete/f'66-{n}').items() if k!='transport.json'},'UNCHANGED_ORIGINAL_SEAL')
    for n in offline:need(not (work/n/'framed-certificates/66/source.json').exists() and not (work/n/'round-66.sqlite3').exists(),'ORIGINAL_STOPPED')
    output=root/'framed-rejoin-evidence';output.mkdir(mode=0o700)
    wallet.write_json(output/'start.json',dict(origin=base.chain_id,prefix_tip=base.tip,final_tip=after.tip,original_seal_hashes=initial,original_command_sha256=marker['command_sha256'],old_pids=oldpids))
    prefix=ThreadingHTTPServer(('127.0.0.1',0),PrefixHandler)
    prefix.blocks={f'/prefix/{h}':codec.canonical(read(root/str(h))['block']) for h in range(1,66)}
    Thread(target=prefix.serve_forever,daemon=True).start()
    scenario=dict(prefix_port=prefix.server_port,prefix_height=65,prefix_tip=base.tip,terminal=66,round_wait=150)
    try:
      with DurableCohort(work,bound,str(cmd.parent.resolve()),roster,scenario) as c:
        c.runner=run_peer;started=time.monotonic();c.start(roster)
        def statuses():
            rows=[]
            for n in roster:
                p=work/n/'status.json'
                if not p.exists():return None
                x=wallet.read_json(p)
                if x['pid']!=c.members[n][0].pid:return None
                rows.append(x)
            return rows
        boot=c.wait(statuses,'all 49 actual Stores cold reopen')
        for x in boot:
            n=x['identity'];state=base if n in offline else after
            need(x['height']==x['store_height']==state.height and x['tip']==state.tip and x['state_root']==state.state_commitment(),'EXACT_COLD_STATE')
        wallet.write_json(output/'boot.json',dict(milliseconds=round((time.monotonic()-started)*1000),statuses=boot))
        print('EXACT_REOPEN_33_H66_16_H65',flush=True)
        c.start_rounds.value=1
        def done():
            rows=statuses()
            if rows and all(x['height']==x['store_height']==66 for x in rows):return rows
        final=c.wait(done,'sixteen stopped peers authenticate original H66 via actual framed HTTP')
        for x in final:
            n=x['identity'];p=work/n/'framed-certificates/66'
            need(x['tip']==after.tip and x['state_root']==after.state_commitment(),'EXACT_SYNC_STATE')
            if n in online:need(seal_hashes(p)==initial[n],'ORIGINAL_SEAL_CHANGED')
            else:
                need(not (work/n/'round-66.sqlite3').exists(),'NEW_ROUND_NOT_PERMITTED')
                source,z=read_persisted(p);need(source=='peer-sync' and x['sources']['66']=='peer-sync' and verify_seal(base,z).state==after.state,'ACTUAL_SYNC_RECEIPT')
                shutil.copytree(p,output/f'66-{n}')
        wallet.write_json(output/'final.json',final)
        wallet.write_json(output/'summary.json',dict(scope='actual same-origin local cold restart and framed peer-sync, common administration, no new votes',origin=base.chain_id,tip=after.tip,original_command_sha256=marker['command_sha256'],reopened_h66=len(online),reopened_h65=len(offline),actual_peer_sync=len(offline),final_stores=len(final),new_round_journals=0,unchanged_original_seals=len(online),supply_atoms=sum(v['balance'] for v in after.state['accounts'].values())))
        print('ACTUAL_FRAMED_PEER_SYNC_PASS',flush=True)
    finally:prefix.shutdown();prefix.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args()
    root=a.root.resolve();fd=os.open(root.parent/(root.name+'.controller.lock'),os.O_RDWR|os.O_CREAT|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'a+b') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        main(root,a.source)
