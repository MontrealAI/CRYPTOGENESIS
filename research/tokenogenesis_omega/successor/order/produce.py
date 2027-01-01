"""Collect a fresh disposable native F02 history. Run only from a clean pinned checkout."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from hashlib import sha256
from time import perf_counter_ns
import sys,json,subprocess

from cryptogenesis import ledger,wallet
from cryptogenesis.codec import canonical
from qualification.unified_network import StandardCrypto,verify_certified,SUSTAINED_SEAL_FORMAT
from qualification.unified_rules import StandardNativeStore
from qualification.live_admission import LivePeer,LiveRoutes,TransferQueue
from qualification.distributed_peer import leader,signed_message

BASE='e182f87cda44834c68e74d972fd1a9135703f575'
PLAN='0393b4d12870f842f5c7f413b99953319dcca535186ec43170d8897ec90138da'
SEATS=tuple('validator-'+str(i) for i in range(4))
GOV=tuple('governor-'+str(i) for i in range(4))
BUY=tuple('user-'+str(i) for i in range(6))
AMT=(1,1,4,4,10,10)
N='tokenogenesis-f02-order-v2'
pin=lambda:subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
def select(arm,t,packets):
    if arm=='fifo': return packets[:3]
    if arm=='rotate': return packets[t%2::2]
    raise ValueError('unknown arm')

def certify(store,keys,body):
    parent=store.ledger
    rules=LiveRoutes(parent,governed=True)
    c=rules.add(body)
    def sign(n,m):return wallet.sign_message(parent.crypto,keys[n],m)
    proposer=leader(SEATS,0,parent.height+1)
    announcement=dict(kind='proposal',validator=proposer,round=0,proposal=c,prior=-1)
    def phase(k):
        return dict(round=0,phase=k,proposal=c,signatures={n:sign(n,signed_message(rules,dict(kind=k,
            validator=n,round=0,proposal=c))) for n in SEATS[:parent.quorum]})
    seal=dict(format=SUSTAINED_SEAL_FORMAT,anchor=rules.anchor,
        proposal=dict(**announcement,signatures=sign(proposer,signed_message(rules,announcement))),
        prevotes=phase('prevote'),precommits=phase('precommit'),timeouts=[],prior_prevotes=None,
        candidates=[body],lock_observations=[],
        native_block=dict(body=body,certificate={n:sign(n,parent.finality_message(body)) for n in SEATS[:parent.quorum]}))
    advanced=verify_certified(parent,seal)
    store.commit(seal['native_block'])
    assert advanced.tip==store.ledger.tip and advanced.state_commitment()==store.ledger.state_commitment()
    return seal

def run(out):
    if not __debug__ or pin()!=BASE or sha256(Path(__file__).with_name('plan.md').read_bytes()).hexdigest()!=PLAN:
        raise ValueError('wrong plan or checkout')
    if subprocess.check_output(['git','status','--porcelain','--','qualification','cryptogenesis']).strip():
        raise ValueError('dirty inputs')
    out.mkdir()
    (out/'seals').mkdir()
    crypto=StandardCrypto()
    cash={**dict.fromkeys(BUY,120),'receiver':0,'fees':0}
    keys={n:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for n in (*cash,*SEATS,*GOV)}
    policy=lambda n:ledger.make_policy(keys[n].values())
    origin=ledger.make_genesis({k:dict(balance=v,policy=policy(k)) for k,v in cash.items()},
        {n:policy(n) for n in SEATS},N,pq_only=True,native_rounds=True,sustained_rounds=True,
        validator_replacement=True,governors={n:policy(n) for n in GOV},native_asset=dict(symbol='TEST',decimals=0),
        native_fees=dict(collector='fees',transfer=3,registration=3),native_batch=dict(max_transfers=3,collect_ms=0))
    wallet.write_json(out/'genesis.json',origin)
    with TemporaryDirectory() as scratch, closing(StandardNativeStore(Path(scratch)/'node',origin,crypto=crypto)) as store, \
         closing(TransferQueue(Path(scratch)/'queue.sqlite3',store.ledger,governed=True)) as queue:
        data=[]
        for t in range(6):
            arm=('native','fifo','rotate')[t%3]
            start=perf_counter_ns()
            before=store.ledger
            packets=[]
            for i,n in enumerate(BUY):
                tx=before.transaction('transfer',n,dict(to='receiver',amount=AMT[i]))
                def pack(tx):return ledger.envelope(tx,wallet.sign_message(crypto,keys[n],ledger.tx_message(tx)))
                if i==0:
                    for fee in (2,4):
                        incorrect=pack(dict(tx,payload=dict(tx['payload'],fee=fee)))
                        try:queue.admit(before,incorrect)
                        except ledger.LedgerError as error:assert 'signed fee differs' in str(error)
                        else:raise ValueError('fee changed')
                        assert not queue.pending()
                packet=pack(tx)
                assert queue.admit(before,packet)['duplicate'] is False
                assert queue.admit(before,packet)['duplicate'] is True
                packets.append(packet)
            admitted=perf_counter_ns()
            stamps=[]
            for j in range(2):
                pending=queue.pending()
                assert len(pending)==6-3*j
                r=LiveRoutes(store.ledger,governed=True)
                n=leader(SEATS,0,store.ledger.height+1)
                peer=SimpleNamespace(rules=r,queue=queue,store=store,keys=keys[n],proposals={},started=0)
                native=peer.proposals[LivePeer.choose_proposal(peer)]
                if j==0:
                    options={'native':native,**{a:store.prepare_live_block(select(a,t,packets)) for a in ('fifo','rotate')}}
                    for b in options.values():
                        assert LiveRoutes(store.ledger,governed=True).add(b)
                    choices={k:[BUY.index(e['body']['actor']) for e in b['transactions']] for k,b in options.items()}
                    body=options[arm]
                else:body=native
                selected=perf_counter_ns()
                seal=certify(store,keys,body)
                final=perf_counter_ns()
                wallet.write_json(out/'seals'/f'{store.ledger.height:08d}.json',seal)
                queue.prune(store.ledger)
                stamps.append(dict(certify_us=(final-selected)//1000,from_admission_us=(final-admitted)//1000,
                    packet_bytes=sum(len(canonical(e)) for e in body['transactions']),seal_bytes=len(canonical(seal))))
            assert not queue.pending()
            data.append(dict(arm=arm,choices=choices,measure=stamps,setup_us=(admitted-start)//1000))
            print('certified',store.ledger.height,file=sys.stderr,flush=True)
        l=store.ledger
        return dict(base=BASE,plan=PLAN,chain=l.chain_id,tip=l.tip,root=l.state_commitment(),heights=l.height,
                    fees_refused=12,duplicate_ack=36,rows=data)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
