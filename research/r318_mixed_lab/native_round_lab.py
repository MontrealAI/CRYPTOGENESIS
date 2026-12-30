"""R3.18 disposable mixed-chain peer rounds. Common administration; no activation."""
import json, os, sqlite3, time
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from cryptogenesis import codec, crypto, ledger as L, wallet
from research.operational_sovereignty.engine import exercise as e, model as m
from mixed_r318 import Trial, MixedLab
from transport_lab import BoundLedger, BoundStore
from qualification.distributed_peer import Peer, _Handler, _Server, pull, leader, check_packet
from qualification.distributed_round import _Cohort
from qualification.round_transcript import _Rules
from qualification.chained_peer import verify_seal, SEAL_FORMAT

def need(ok,msg):
    if not ok: raise ValueError(msg)

def run_peer(identity,reservation,endpoints,bound,inputs,root,scenario,ready,start,stopped):
    """Actual native research Peer; only origin/parent bootstrap differs."""
    node=Path(root)/identity
    backend=crypto.OpenSSLCrypto()
    keys=wallet.load_wallet(node/'wallet.json',backend)
    store=BoundStore(node,bound,validator=identity,keys=keys,crypto=backend)
    parent=BoundLedger(bound,backend)
    for seal in inputs['prefix']:
        parent=verify_seal(parent,seal)
        if store.ledger.height<parent.height:store.commit(seal['native_block'])
    if store.ledger.height==parent.height+1:
        persisted=verify_seal(parent,wallet.read_json(node/'seal.json'))
        need(store.ledger.state==persisted.state and store.ledger.tip==persisted.tip,'DURABLE_SEAL_MISMATCH')
    else:
        need(store.ledger.state==parent.state and store.ledger.tip==parent.tip,'PREFIX_MISMATCH')
    proposals=[parent.prepare_block([inputs['intent']],timestamp=inputs['timestamp'])]
    need(proposals==inputs['proposals'],'PROPOSAL_DERIVATION')
    rules=_Rules.from_certified_parent(parent,proposals)
    server=_Server(reservation.getsockname(),_Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate();server.wire=b'[]'
    db=sqlite3.connect(node/'round.sqlite3',isolation_level=None)
    thread=Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':0.05})
    thread.start()
    def install(peer,block):
        proof=peer.finality
        num,val=proof['round'],proof['proposal']
        proposal=peer.inbox.get(('proposal',num,val,leader(peer.roster,num,parent.height+1)))
        prevotes=peer.proof('prevote',num,val)
        timeouts=[peer.quorum('timeout',n) for n in range(num)]
        if not proposal or not prevotes or any(not x for x in timeouts):return False
        earlier=None
        if proposal['prior']>=0:
            earlier=peer.proof('prevote',proposal['prior'],val)
            if earlier is None:return False
        seal=dict(format=SEAL_FORMAT,anchor=rules.anchor,proposal=proposal,timeouts=timeouts,
                  prior_prevotes=earlier,prevotes=prevotes,precommits=proof,native_block=block)
        advanced=verify_seal(parent,seal,proposals)
        store.commit(block)
        need(store.ledger.state==advanced.state and store.ledger.tip==advanced.tip,'NATIVE_ROUND_COMMIT')
        wallet.write_json(node/'seal.json',seal,replace=True)
        return True
    try:
        peer=Peer(identity,store,db,rules,proposals,keys,server,node/'receipt.json',install=install)
        ready.value=1
        while not start.value:
            if stopped.value:return
            time.sleep(.025)
        peer.started=time.monotonic()
        while not stopped.value:
            for remote,port in endpoints.items():
                if remote==identity:continue
                for packet in pull(port):peer.receive(packet)
            peer.consensus();peer.apply();peer.publish()
            time.sleep(.035)
    finally:
        server.shutdown();server.server_close();db.close();store.close()

class RoundTrial(Trial):
    def __init__(self,root,edition):
        super().__init__(root,edition)
        self.bound=dict(envelope=e.read(root/'origin'),edition=edition,origin=self.origin)
        self.seals=[];self.round_events=[]
        (root/'bound.json').write_bytes(codec.canonical(self.bound))
    def submit_round(self,item,omit_leader=False):
        before=self.ledger
        proposal=before.prepare_block([item])
        height=before.height+1
        peers={n:self.keys[n] for n in m.VALIDATORS}
        roster=tuple(sorted(peers))
        missing=leader(roster,0,height) if omit_leader else None
        active=tuple(n for n in roster if n!=missing)
        inputs=dict(prefix=self.seals,intent=item,timestamp=proposal.get('timestamp'),proposals=[proposal])
        with TemporaryDirectory(prefix='r318-round-') as temp:
            path=Path(temp)
            with _Cohort(path,self.bound,inputs,peers,'mixed-round',runner=run_peer) as cohort:
                cohort.start(active);cohort.start_rounds.value=1
                receipts=cohort.done(active)
                seals=[wallet.read_json(path/n/'seal.json') for n in active]
                advanced=[verify_seal(before,s,[proposal]) for s in seals]
                need(all(a.state==advanced[0].state and a.tip==advanced[0].tip for a in advanced),'PEER_DIVERGENCE')
                need(all(s['precommits']['round']>=1 for s in seals) if missing else True,'EXPECTED_VIEW_CHANGE')
                if missing:need(all(missing not in s['precommits']['signatures'] for s in seals),'ABSENT_SIGNER')
                selected=seals[0]
                # Reopen the same durable journal and actual native Store after a cold stop.
                first=active[0];oldpid,newpid=cohort.restart(first)
                need(oldpid!=newpid,'RESTART_DID_NOT_CHANGE_PID')
                recovered=cohort.wait(lambda: (x:=wallet.read_json(path/first/'receipt.json')) if (path/first/'receipt.json').exists() and wallet.read_json(path/first/'receipt.json')['pid']==newpid else None,'durable round recovery')
                need(recovered['native_block']==receipts[0]['native_block'] and recovered['finality']==receipts[0]['finality'],'RESTART_DIVERGENCE')
                self.round_events.append(dict(height=height,omitted_leader=missing,participants=list(active),
                    rounds=[s['precommits']['round'] for s in seals],tip=advanced[0].tip,
                    recovered_pid_changed=True,all_agree=True,phase_quorum=before.quorum))
        # Preserve only signed proof records, never disposable keys.
        self.seals.append(selected)
        receipt=before.commit(selected['native_block'])
        self.ledger=before
        (self.root/str(height)).write_bytes(codec.canonical(dict(block=selected['native_block'],receipt=receipt,state=before.state)))
        (self.root/f'seal-{height}.json').write_bytes(codec.canonical(selected))
        print('ROUND_CERTIFIED',height,item['body']['kind'],'round',selected['precommits']['round'],'omitted',missing,flush=True)
        return receipt

def main(root,source):
    t=RoundTrial(root,e.manifest(source))
    t.submit_round(t.item('owner',{'ref':'round-funding','recipient':'provider','amount':2000000,'fee':9}),True)
    for name in ('roundvisitor','roundagent'):
        policy=t.new(name)
        body=t.ledger.transaction('sponsor_account','provider',{'account':name,'amount':900000,'fee':14,'policy':policy})
        t.submit_round(t.add_native(body,name))
    body=t.ledger.transaction('transfer','roundvisitor',{'to':'roundagent','amount':888,'fee':9})
    signed=t.add_native(body)
    t.submit_round(signed,True)
    t.refuse('replayed transfer',lambda:t.ledger.prepare_block([signed]))
    # Verify every actual round seal from an independently constructed parent.
    replay=BoundLedger(t.bound)
    for seal in t.seals:replay=verify_seal(replay,seal)
    need(replay.state==t.ledger.state and replay.tip==t.ledger.tip,'FINAL_REPLAY')
    supply=sum(a['balance'] for a in replay.state['accounts'].values())
    need(supply==10**18,'SUPPLY')
    report=dict(scope='bounded common-admin native research peer round; not field commissioning',
                origin=t.origin,height=replay.height,tip=replay.tip,supply_atoms=supply,
                round_events=t.round_events,refusals=t.failures)
    (root/'summary.json').write_bytes(codec.canonical(report))
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path)
    a=p.parse_args();main(a.root,a.source)
