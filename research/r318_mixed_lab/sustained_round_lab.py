"""Persistent R3.18 local peer cohort, fixed-roster research only."""
import json, os, sqlite3, time
from copy import deepcopy
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from cryptogenesis import codec, crypto, ledger as L, wallet
from research.operational_sovereignty.engine import exercise as e, model as m
from mixed_r318 import Trial
from transport_lab import BoundLedger, BoundStore
from qualification.distributed_peer import Peer, _Handler, _Server, get_peer_value, pull, leader
from qualification.distributed_round import _Cohort
from qualification.chained_peer import ChainPeer, verify_seal
from qualification.round_transcript import _Rules

LIMIT=11

def need(ok,msg):
    if not ok:raise ValueError(msg)

class SustainedMixedPeer(ChainPeer):
    """Reuse actual native round journals, install/local and sealed peer sync."""
    def __init__(self,identity,node,bound,commands,server):
        self.identity,self.node,self.genesis,self.commands,self.server=identity,node,bound,Path(commands),server
        self.backend=crypto.OpenSSLCrypto()
        self.ledger=BoundLedger(bound,self.backend)
        self.terminal_height=LIMIT
        self.seals,self.sources={},{}
        self.db=self.peer=None
        self.status=node/'status.json'
        self.store_path=node/'validated'
        keys=wallet.load_wallet(node/'wallet.json',self.backend)
        self.store=BoundStore(self.store_path,bound,validator=identity,keys=keys,crypto=self.backend)
        try:
            for height in range(1,LIMIT+1):
                p=self.seal_path(height)
                if not p.exists():
                    need(not any(self.seal_path(x).exists() for x in range(height+1,LIMIT+1)),'NONCONTIGUOUS_SEALS')
                    break
                item=wallet.read_json(p)
                need(item['source'] in ('local-quorum','peer-sync'),'BAD_SEAL_SOURCE')
                self.accept(item['seal'],item['source'],durable=True)
            need(self.store.ledger.height==self.ledger.height and self.store.ledger.tip==self.ledger.tip
                 and self.store.ledger.state==self.ledger.state,'DURABLE_STORE_DIVERGENCE')
            self.initial_height=self.ledger.height
            self.report()
        except BaseException:
            self.store.close()
            raise

    def command(self):
        p=self.commands/f'{self.ledger.height+1}.json'
        if not p.exists():return None
        c=wallet.read_json(p)
        need(set(c)=={'parent','height','intent','timestamp'} and c['parent']==self.ledger.tip
             and c['height']==self.ledger.height+1,'INTENT_WRONG_PARENT')
        return c

    def proposals(self):
        c=self.command()
        need(c is not None,'INTENT_NOT_PUBLISHED')
        return [self.ledger.prepare_block([c['intent']],timestamp=c['timestamp'])]

    def report(self):
        l=self.ledger
        wallet.write_json(self.status,
            dict(pid=os.getpid(),identity=self.identity,height=l.height,store_height=self.store.ledger.height,
                 tip=l.tip,state_root=l.state_commitment(),initial_height=self.initial_height,
                 sources={str(h):s for h,s in self.sources.items()}),replace=True)

    def poll(self,endpoints):
        if self.ledger.height>=self.terminal_height or self.command() is None:
            self.close_round()
            return
        height=self.ledger.height+1
        for name,port in endpoints.items():
            if name==self.identity:continue
            seal=get_peer_value(port,f'/certified/{height}')
            if seal is not None:
                try:advanced=verify_seal(self.ledger,seal,self.proposals())
                except (ValueError,KeyError,TypeError):continue
                self._install_certified(seal,advanced,'peer-sync')
                self.close_round()
                return
        if self.peer is None:self.begin_height()
        for name in self.peer.roster:
            if name!=self.identity:
                for packet in pull(endpoints[name]):self.peer.receive(packet)
        self.peer.consensus();self.peer.apply()
        if self.peer.completed:self.close_round()
        else:self.peer.publish()

def run_sustained(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stopped):
    server=_Server(reservation.getsockname(),_Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate()
    server.wire,server.sealed=b'[]',{}
    thread=Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':0.05})
    thread.start()
    peer=None
    try:
        peer=SustainedMixedPeer(identity,Path(root)/identity,bound,commands,server)
        ready.value=1
        while not start.value:
            if stopped.value:return
            time.sleep(.025)
        while not stopped.value:
            peer.poll(endpoints)
            time.sleep(.035)
    finally:
        if peer is not None:peer.close()
        server.shutdown();server.server_close()

class SustainedTrial(Trial):
    def __init__(self,root,edition):
        super().__init__(root,edition)
        self.bound=dict(envelope=e.read(root/'origin'),edition=edition,origin=self.origin)
        self.seals=[];self.round_events=[]
        self.commands=root/'intents'
        self.commands.mkdir(mode=0o700)
        (root/'bound.json').write_bytes(codec.canonical(self.bound))

    def read_status(self,who):
        p=self.path/who/'status.json'
        return wallet.read_json(p) if p.exists() else None

    def wait_height(self,active,height):
        def ready():
            values=[self.read_status(n) for n in active]
            if all(v and v['pid']==self.cohort.members[n][0].pid and v['height']==v['store_height']==height
                   for v,n in zip(values,active)):return values
        return self.cohort.wait(ready,f'sustained peer height {height}')

    def submit_round(self,item,expected_view_change=False,interrupt=False):
        before=self.ledger
        height=before.height+1
        proposal=before.prepare_block([item])
        active=tuple(sorted(self.cohort.members))
        command=dict(parent=before.tip,height=height,intent=item,timestamp=proposal.get('timestamp'))
        wallet.write_json(self.commands/f'{height}.json',command,replace=False)
        statuses=self.wait_height(active,height)
        seals=[wallet.read_json(self.path/n/'certificates'/f'{height}.json')['seal'] for n in active]
        advanced=[verify_seal(before,s,[proposal]) for s in seals]
        need(all(x.tip==advanced[0].tip and x.state==advanced[0].state for x in advanced),'PEER_DIVERGENCE')
        need(all(v['tip']==advanced[0].tip and v['state_root']==advanced[0].state_commitment() for v in statuses),'PEER_STATUS_DIVERGENCE')
        if expected_view_change:need(all(s['precommits']['round']>=1 for s in seals),'VIEW_CHANGE_NOT_PROVED')
        selected=seals[0]
        if interrupt:
            altered=deepcopy(selected)
            altered['native_block']['certificate'].pop(next(iter(altered['native_block']['certificate'])))
            try:verify_seal(before,altered)
            except (L.LedgerError,ValueError):self.failures.append(dict(height=height-1,test='actual native certificate with subquorum refused'))
            else:raise ValueError('SUBQUORUM_ACCEPTED')
        self.seals.append(selected)
        receipt=before.commit(selected['native_block'])
        self.ledger=before
        (self.root/str(height)).write_bytes(codec.canonical(dict(block=selected['native_block'],receipt=receipt,state=before.state)))
        (self.root/f'seal-{height}.json').write_bytes(codec.canonical(selected))
        self.round_events.append(dict(height=height,kind=item['body']['kind'],round=selected['precommits']['round'],
                                      participants=list(active),pids={v['identity']:v['pid'] for v in statuses},
                                      sources={v['identity']:v['sources'][str(height)] for v in statuses},
                                      tip=before.tip))
        print('SUSTAINED_CERTIFIED',height,item['body']['kind'],'round',selected['precommits']['round'],active,flush=True)
        return receipt
    def do(self,action,d=None,interrupt=False):
        return self.submit_round(self.item(action,d),interrupt=interrupt)

def main(root,source):
    t=SustainedTrial(root,e.manifest(source))
    peers={n:t.keys[n] for n in m.VALIDATORS};roster=tuple(sorted(peers))
    with TemporaryDirectory(prefix='r318-sustained-') as temp:
        t.path=Path(temp)
        with _Cohort(t.path,t.bound,str(t.commands.resolve()),peers,'sustained',runner=run_sustained) as c:
            t.cohort=c
            # One original leader is absent before first round.
            omitted=leader(roster,0,1)
            c.start(tuple(n for n in roster if n!=omitted));c.start_rounds.value=1
            t.submit_round(t.item('owner',dict(ref='sustained-funding',recipient='provider',amount=2000000,fee=9)),True)
            # New peer must authenticate and install previous native seal from peers.
            c.start((omitted,))
            joined=t.wait_height(roster,1)
            need(next(x for x in joined if x['identity']==omitted)['sources']['1']=='peer-sync','INITIAL_SYNC')
            for name in ('sustainvisitor','sustainagent'):
                policy=t.new(name)
                body=t.ledger.transaction('sponsor_account','provider',dict(account=name,amount=900000,fee=14,policy=policy))
                t.submit_round(t.add_native(body,name))
            # Stop the round-zero proposer while the other processes stay alive.
            failed=leader(roster,0,4);old=c.stop_role(failed)
            body=t.ledger.transaction('transfer','sustainvisitor',dict(to='sustainagent',amount=888,fee=9))
            signed=t.add_native(body);t.submit_round(signed,True)
            c.start((failed,));rejoined=t.wait_height(roster,4)
            rr=next(x for x in rejoined if x['identity']==failed)
            need(rr['pid']!=old and rr['initial_height']==3 and rr['sources']['4']=='peer-sync','COLD_SYNC')
            t.refuse('duplicate transfer',lambda:t.ledger.prepare_block([signed]))
            body=t.ledger.transaction('transfer','sustainagent',dict(to='sustainvisitor',amount=77,fee=9))
            t.submit_round(t.add_native(body))
            t.do('observe')
            for i in range(1,5):e.add(t,i,ready=(i==4))
            e.check(t.pd['first']==t.pd['retired']==10,'FIRST_GOVERNOR_BOUNDARY')
            t.no('expired founding mandate cannot revive','terminate',reason='ALREADY_RETIRED')
            body=t.ledger.transaction('transfer','sustainvisitor',dict(to='sustainagent',amount=99,fee=9))
            t.submit_round(t.add_native(body))
            stable=set(roster)-{omitted,failed}
            need(all(len({row['pids'][n] for row in t.round_events if n in row['pids']})==1 for n in stable),
                 'INCUMBENT_PROCESS_CONTINUITY')
            final=t.wait_height(roster,LIMIT)
            report=dict(scope='local sustained common-admin native round rehearsal; no field independence',
                        origin=t.origin,height=t.ledger.height,tip=t.ledger.tip,events=t.round_events,
                        first_governor=t.pd['first'],founding_retired=t.pd['retired'],
                        initial_peer_sync=omitted,cold_recovery_peer=failed,uninterrupted_peers=sorted(stable),
                        final_statuses=final,refusals=t.failures,
                        supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
            need(report['supply_atoms']==10**18,'SUPPLY')
            (root/'summary.json').write_bytes(codec.canonical(report))
    replay=BoundLedger(t.bound)
    for seal in t.seals:replay=verify_seal(replay,seal)
    need(replay.state==t.ledger.state and replay.tip==t.ledger.tip,'DETACHED_NATIVE_REPLAY')
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path)
    a=p.parse_args();main(a.root,a.source)
