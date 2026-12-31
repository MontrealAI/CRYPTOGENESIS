"""Distinct, source-bound local peer admission rehearsal. No independent custody claim."""
import json, time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from cryptogenesis import codec, crypto, wallet
from cryptogenesis.node import Store
from growth_lab import GrowthTrial, GrowthBound, FACTS
from century_lab import utc
from dynamic_round_lab import DynamicPeer, ReplayCohort
from sustained_round_lab import SustainedTrial, need
from qualification.distributed_peer import _Server,_Handler,leader
from qualification.chained_peer import verify_seal
from research.operational_sovereignty.engine import exercise as e,model as m
LIMIT=14

class GrowthStore(Store):
    _ledger_type=GrowthBound

class GrowthPeer(DynamicPeer):
    def __init__(self,identity,node,bound,commands,server):
        self.identity,self.node,self.genesis,self.commands,self.server=identity,node,bound,Path(commands),server
        self.backend=crypto.OpenSSLCrypto()
        self.ledger=GrowthBound(bound,self.backend)
        self.terminal_height=LIMIT
        self.seals,self.sources={},{}
        self.db=self.peer=None
        self.status=node/'status.json'
        self.store_path=node/'validated'
        self.store=GrowthStore(self.store_path,bound,crypto=self.backend)
        try:
            if identity in self.ledger.state['validators'] or identity in self.store.ledger.state['validators'] or identity in self.store.ledger.state['retired_validators']:
                self.activate()
            for height in range(1,LIMIT+1):
                p=self.seal_path(height)
                if not p.exists():
                    need(not any(self.seal_path(x).exists() for x in range(height+1,LIMIT+1)),'NONCONTIGUOUS_SEALS')
                    break
                item=wallet.read_json(p)
                need(item['source'] in ('local-quorum','peer-sync'),'BAD_SEAL_SOURCE')
                self.accept(item['seal'],item['source'],durable=True)
            need(self.store.ledger.height==self.ledger.height and self.store.ledger.tip==self.ledger.tip,'DURABLE_STORE_DIVERGENCE')
            self.initial_height=self.ledger.height
            self.report()
        except BaseException:
            self.store.close();raise
    def activate(self):
        self.store.close()
        self.store=GrowthStore(self.store_path,self.genesis,validator=self.identity,
                               crypto=self.backend,wallet_resolver=self.resolve_wallet)

def run_growth(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stopped):
    server=_Server(reservation.getsockname(),_Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate()
    server.wire,server.sealed=b'[]',{}
    Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':.05}).start()
    peer=None
    try:
        peer=GrowthPeer(identity,Path(root)/identity,bound,commands,server)
        ready.value=1
        while not start.value:
            if stopped.value:return
            time.sleep(.025)
        while not stopped.value:
            peer.poll(endpoints);time.sleep(.035)
    finally:
        if peer is not None:peer.close()
        server.shutdown();server.server_close()

class PeerGrowthTrial(SustainedTrial,GrowthTrial):
    def __init__(self,root,edition):
        GrowthTrial.__init__(self,root,edition)
        need(not self.links,'DIRECT_QUORUM_NOT_PERMITTED')
        self.seals=[];self.round_events=[]
        self.commands=root/'intents';self.commands.mkdir(mode=0o700)
        (root/'bound.json').write_bytes(codec.canonical(self.bound))
    def start(self,name):pass
    def submit(self,item,**kw):return self.submit_round(item,**kw)

def main(root,source):
    t=PeerGrowthTrial(root,e.manifest(source));t.utc=utc(2027)
    original_roster=tuple(sorted(m.VALIDATORS))
    new={n:t.new(n) for n in ('v5','v6','v7')}
    t.refuse('no founding additive shortcut',lambda:t.join(dict(incoming='v5',policy=new['v5'],facts=FACTS)))
    admissions=[]
    with TemporaryDirectory(prefix='r318-peer-growth-') as tmp:
        t.path=Path(tmp)
        identities=(*original_roster,*new)
        with ReplayCohort(t.path,t.bound,str(t.commands.resolve()),{n:t.keys[n] for n in identities},'peer-growth',runner=run_growth) as c:
            t.cohort=c;c.start(original_roster);c.start_rounds.value=1
            t.do('owner',dict(ref='peer-growth-fund',recipient='provider',amount=10000000,fee=9))
            for n in ('growthvisitor','growthagent'):
                pol=t.new(n);t.submit_round(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=1000000,fee=14,policy=pol)),n))
            for i in range(1,5):e.add(t,i,ready=(i==4))
            need(t.pd['first']==t.pd['retired']==7,'FIRST_G')
            t.submit_round(t.add_native(t.ledger.transaction('transfer','growthvisitor',dict(to='growthagent',amount=888,fee=9))))
            original=t.ledger.tip
            for i in range(5,8):
                n=f'v{i}';data=dict(incoming=n,policy=new[n],facts=FACTS)
                for signer in ('incoming','founder','operator'):
                    t.refuse('missing '+signer,lambda:t.ledger.prepare_block([t.join(data,(signer,))]))
                prior=t.ledger.quorum;before=t.ledger.state['accounts']
                t.submit_round(t.join(data),interrupt=True)
                j=t.ledger.height;roster=tuple(sorted(t.ledger.state['validators']));q=t.ledger.quorum
                need(t.ledger.validator_count==i and t.ledger.state['accounts']==before,'EXPANSION_OR_PROPERTY')
                c.start((n,));statuses=t.wait_height(roster,j)
                incoming=next(x for x in statuses if x['identity']==n)
                need(incoming['initial_height']==0 and all(x=='peer-sync' for x in incoming['sources'].values()),'ENTRANT_PREFIX')
                boot=wallet.read_json(t.path/n/'bootstrap.json')
                need(boot==dict(validator=n,height=j,tip=t.ledger.tip),'ENTRANT_BOOTSTRAP')
                (root/f'bootstrap-{n}.json').write_bytes(codec.canonical(boot))
                # Only exactly q validators remain, necessarily including new entrant.
                omitted=tuple(x for x in ('v4','v3','v5','v6') if x in roster and x!=n)[:i-q]
                need(len(omitted)==i-q,'OMISSION_COUNT')
                for x in omitted:c.stop_role(x)
                t.submit_round(t.add_native(t.ledger.transaction('transfer','growthagent',dict(to='growthvisitor',amount=i,fee=9))),
                  expected_view_change=leader(roster,0,j+1) in omitted)
                need(n in t.seals[-1]['native_block']['certificate'],'ENTRANT_NOT_CERTIFIER')
                c.start(omitted)
                joined=t.wait_height(roster,j+1)
                for x in omitted:
                    status=next(y for y in joined if y['identity']==x)
                    need(status['initial_height']==j and status['sources'][str(j+1)]=='peer-sync','COLD_SYNC')
                admissions.append(dict(validator=n,height=j,predecessor_quorum=prior,successor_quorum=q,
                    bootstrap=boot,successor_payment_certifiers=sorted(t.seals[-1]['native_block']['certificate']),omitted=list(omitted)))
                print('PEER_GROWTH',i,'QUORUM',q,'HEIGHT',t.ledger.height,flush=True)
            old,newpid=c.restart('v7');final=t.wait_height(roster,LIMIT)
            need(old!=newpid and next(x for x in final if x['identity']=='v7')['initial_height']==LIMIT,'ENTRANT_RESTART')
            for n in ('v1','v2'):
                need(len({r['pids'][n] for r in t.round_events})==1,'INCUMBENT_CONTINUITY')
            report=dict(scope='local actual peer-driven native additive R3.18 Class-C; synthetic common administration; field independence HOLD',
             origin=t.origin,height=t.ledger.height,tip=t.ledger.tip,original_payment=original,validators=t.ledger.validator_count,
             quorum=t.ledger.quorum,refusals=t.failures,events=t.round_events,admissions=admissions,final_statuses=final,
             entrant_restart=dict(old=old,new=newpid),supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
            need(report['supply_atoms']==10**18,'CONSERVATION')
            (root/'summary.json').write_bytes(codec.canonical(report))
    replay=GrowthBound(t.bound)
    for seal in t.seals:replay=verify_seal(replay,seal)
    need(replay.tip==t.ledger.tip and replay.state==t.ledger.state,'DETACHED_ROUND_REPLAY')
    print('PEER_GROWTH_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
