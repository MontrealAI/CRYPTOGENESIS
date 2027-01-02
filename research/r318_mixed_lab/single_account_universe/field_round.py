"""Disposable R3.18 fixed-height field Peer bridge: no AWS, network, daemon or port operations.
Run only in freshly created per-role mode-0700 directories. All JSON outputs are public
except the explicitly named private wallet. SSM operator relays public artifacts only.
"""
import argparse, hashlib, json, os, re, sqlite3, time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from cryptogenesis import codec, crypto, ledger as L, wallet
from mixed_r318 import Trial, MixedLab, PREFIX, genesis_for, adapter_pin
from omega318 import model as m, exercise as e
from transport_lab import BoundLedger, BoundStore, SEATS, WITNESSES, SCHEMA, roster_message, verify_roster, claim, CHECKPOINT, verify_checkpoint
from qualification.distributed_peer import Peer, leader, check_packet
from qualification.round_transcript import _Rules
from qualification.chained_peer import SEAL_FORMAT, verify_seal

ROLES=(*SEATS,*WITNESSES)
# Each SSM invocation must explicitly select an isolated fresh directory.
def die(ok, message):
    if not ok: raise ValueError(message)
def get(path): return wallet.read_json(path)
def put(path, obj): wallet.write_json(path, obj, replace=True)
def source_pin(source): return e.manifest(source)
def assert_root(p):
    die(p.is_absolute() and re.fullmatch(r'field-round-[0-9a-f]{32}',p.name)
        and not p.is_symlink() and p.is_dir() and p.stat().st_mode & 0o077 == 0,
        'not a dedicated private field-round directory')
def role_keys(root): return wallet.load_wallet(root/'PRIVATE-wallet.json',crypto.OpenSSLCrypto())
def prepare(root, role):
    die(role in ROLES and not (root/'PRIVATE-wallet.json').exists(),'refuse overwrite or unknown role')
    c=crypto.OpenSSLCrypto()
    keys=wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS)
    wallet.save_wallet(root/'PRIVATE-wallet.json',keys)
    put(root/'policy.json',{'role':role,'policy':L.make_policy(keys.values())})
def draft(root, manifest):
    # Coordinator creates only synthetic non-validator identities. Public role
    # policies are loaded from each field host; no role private wallet imported.
    keys=crypto.OpenSSLCrypto()
    t=Trial.__new__(Trial)
    t.root=root/'draft-opening'; t.root.mkdir(mode=0o700)
    t.edition=source_pin(manifest); t.profile='constitutional-test'
    t.crypto,t.keys,t.events,t.failures=keys,{},[],[]
    accts={n:dict(balance=v,policy=t.new(n)) for n,v in m.OPENING.items()}
    pol=get(root/'policies.json')
    die(set(pol)==set(ROLES),'role policy set')
    x=dict(genesis=genesis_for(accts,{n:pol[n] for n in SEATS},PREFIX+uuid4().hex),
           roles={n:t.new(n) for n in m.ROLES},edition=t.edition,profile=t.profile,build=m.build(),terms=m.TERMS,
           admission=m.opening_rule(),adapter=adapter_pin())
    m.opening.prepare(t,x,'zero')
    t.origin=codec.digest('os-instrument',x)
    required=e.select(x['admission'],dict(seats={},absent=[]))
    die(set(SEATS)<=set(required),'missing opening validator roles')
    local=t.approve(x,[n for n in required if n not in SEATS])
    inst=dict(schema=SCHEMA,origin=t.origin,policies={n:pol[n] for n in WITNESSES})
    put(root/'draft.json',dict(instrument=x,origin=t.origin,roster=inst,local=local))
    # This saves synthetic coordinator identities only; never exported.
    put(root/'PRIVATE-actors.json',{n:wallet.wallet_document(k) for n,k in t.keys.items()})
def approve(root, role, manifest):
    d=get(root/'draft.json'); x=d['instrument']; keys=role_keys(root)
    die(x['edition']==source_pin(manifest)==m.EDITION and x['adapter']==adapter_pin()
        and x['build']==m.build() and x['terms']==m.TERMS and x['admission']==m.opening_rule()
        and x['genesis']==genesis_for(x['genesis']['accounts'],x['genesis']['validators'],x['genesis']['name'])
        and re.fullmatch(PREFIX+r'[0-9a-f]{32}',x['genesis']['name'])
        and d['origin']==codec.digest('os-instrument',x) and d['roster']['origin']==d['origin']
        and d['roster']['schema']==SCHEMA,'unsupported draft')
    own=x['genesis']['validators'][role] if role in SEATS else d['roster']['policies'][role]
    die(own==L.make_policy(keys.values()),'policy mismatch')
    c=crypto.OpenSSLCrypto()
    out={'roster':wallet.sign_message(c,keys,roster_message(d['roster']))}
    if role in SEATS: out['opening']=wallet.sign_message(c,keys,m.message(role,x))
    put(root/'approval.json',{'role':role,**out})
def assemble(root, manifest):
    d=get(root/'draft.json'); signed=get(root/'approvals.json')
    die(set(signed)==set(ROLES),'missing approvals')
    x=d['instrument']
    env=dict(instrument=x,signatures={**d['local'],**{n:signed[n]['opening'] for n in SEATS}})
    bound=dict(envelope=env,edition=source_pin(manifest),origin=d['origin'])
    ledger=BoundLedger(bound)
    roster=dict(instrument=d['roster'],validators={n:signed[n]['roster'] for n in SEATS},witnesses={n:signed[n]['roster'] for n in WITNESSES})
    pin=verify_roster(ledger,roster)
    # A genuine first-height R3.18 owner authorization, not a direct block certificate.
    c=crypto.OpenSSLCrypto()
    t=Trial.__new__(Trial); t.crypto=c; t.ledger=ledger; t.utc=1780000010
    t.keys={n:wallet.validate_wallet(k,c) for n,k in get(root/'PRIVATE-actors.json').items()}
    item=t.item('owner',{'ref':'field-funding','recipient':'provider','amount':2000000,'fee':9})
    candidate=ledger.prepare_block([item])
    _Rules.from_certified_parent(ledger,[candidate])
    put(root/'public.json',dict(bound=bound,roster=roster,roster_pin=pin,candidate=candidate))
def open_fixture(root, manifest):
    p=get(root/'public.json')
    die(p['bound']['edition']==source_pin(manifest),'manifest mismatch')
    l=BoundLedger(p['bound'])
    die(p['roster_pin']==verify_roster(l,p['roster']),'roster mismatch')
    l.validate_proposal(p['candidate'])
    return p,l
def step(root, role, manifest, delay):
    die(role in SEATS,'not a validator')
    p,l=open_fixture(root,manifest)
    keys=role_keys(root)
    die(L.make_policy(keys.values())==l.state['validators'][role],'signer mismatch')
    store=BoundStore(root/'store',p['bound'],validator=role,keys=keys)
    db=sqlite3.connect(root/'round.sqlite3',isolation_level=None)
    (root/'round.sqlite3').chmod(0o600)
    try:
        rules=_Rules.from_certified_parent(l,[p['candidate']])
        # This is the actual fixed-height Peer, with native durable vote journal
        # and native Store. No manual certificate construction.
        server=SimpleNamespace(wire=b'[]')
        peer=Peer(role,store,db,rules,[p['candidate']],keys,server,None,round_wait=delay)
        # SSM phases are serial calls, not a direct socket topology. Persist
        # elapsed wall monotonic time within this host boot; no fabricated ticks.
        clockpath=root/'clock.json'; boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        prev=get(clockpath) if clockpath.exists() else None
        if prev and prev['round']==peer.number:
            die(prev['boot']==boot and prev['wait_ms']==round(delay*1000),'clock changed; preserve failure')
            peer.started=prev['started_ns']/1e9
        incoming=get(root/'inbox.json') if (root/'inbox.json').exists() else []
        die(type(incoming)==list,'invalid packet list')
        # verify before delivery; every packet is authenticated in Peer.receive
        for packet in incoming: peer.receive(packet)
        peer.consensus(); peer.apply(); peer.publish()
        put(clockpath,dict(boot=boot,round=peer.number,started_ns=int(peer.started*1e9),wait_ms=round(delay*1000)))
        put(root/'messages.json',codec.loads(server.wire))
        out=dict(role=role,origin=l.chain_id,round=peer.number,height=store.ledger.height,
                 tip=store.ledger.tip,finality=peer.finality,boot=boot,pid=os.getpid())
        if peer.completed:
            f=peer.finality; n=f['round']; c=f['proposal']
            proposal=peer.inbox.get(('proposal',n,c,leader(peer.roster,n,l.height+1)))
            prevotes=peer.proof('prevote',n,c); timeouts=[peer.quorum('timeout',r) for r in range(n)]
            die(proposal and prevotes and all(timeouts),'incomplete phase evidence')
            seal=dict(format=SEAL_FORMAT,anchor=rules.anchor,proposal=proposal,
                      timeouts=timeouts,prior_prevotes=None if proposal['prior']==-1 else peer.proof('prevote',proposal['prior'],c),
                      prevotes=prevotes,precommits=f,native_block=store.block(1))
            verified=verify_seal(l,seal,[p['candidate']])
            die(verified.tip==store.ledger.tip,'seal mismatch')
            put(root/'seal.json',seal)
        put(root/'status.json',out)
    finally:
        db.close(); store.close()
def archive(root,role,manifest):
    # Catch-up and witness verification use only public origin/round/native
    # certificate. No gateway or coordinator state, no signer needed for replay.
    p,l=open_fixture(root,manifest); seal=get(root/'seal.json')
    verified=verify_seal(l,seal,[p['candidate']])
    store=BoundStore(root/'archive-store',p['bound'])
    try:
        store.commit(seal['native_block'])
        die(store.ledger.state==verified.state,'archive/native divergence')
        die(sum(x['balance'] for x in verified.state['accounts'].values())==10**18,'conservation')
        c=claim(verified,p['roster_pin'])
        out=dict(role=role,claim=c,round=seal['precommits']['round'],
                 balances={n:x['balance'] for n,x in verified.state['accounts'].items()},
                 origin=verified.chain_id)
        if role in WITNESSES:
            keys=role_keys(root); die(L.make_policy(keys.values())==p['roster']['instrument']['policies'][role],'witness policy')
            out['signature']=wallet.sign_message(verified.crypto,keys,CHECKPOINT+codec.canonical(c))
        put(root/'archive-result.json',out)
    finally: store.close()
def verify(root,manifest):
    p,l=open_fixture(root,manifest); seal=get(root/'seal.json')
    v=verify_seal(l,seal,[p['candidate']])
    results=get(root/'results.json')
    die(set(results)==set(ROLES),'all seven role results required')
    c=claim(v,p['roster_pin'])
    die(all(r['claim']==c for r in results.values()),'role replay differs')
    record=dict(claim=c,proof={n:results[n]['signature'] for n in WITNESSES[:2]})
    verify_checkpoint(v,record,p['roster'],p['roster_pin'])
    # All three witness signatures separately checked; canonical threshold remains two.
    for n in WITNESSES:
        v._authorize(p['roster']['instrument']['policies'][n],results[n]['signature'],CHECKPOINT+codec.canonical(c),[],all_keys=True)
    die(seal['precommits']['round']==1 and len(seal['timeouts'])==1,'round1 target not reached')
    die(set(seal['precommits']['signatures'])==set(SEATS[1:]),'unexpected round1 signer quorum')
    die(set(seal['native_block']['certificate'])==set(SEATS[1:]),'unexpected application quorum')
    die({q['validator'] for q in seal['timeouts'][0]}==set(SEATS[1:]),'unexpected timeout quorum')
    # Mutate independently each evidence class; refusal must leave the parent unchanged.
    from copy import deepcopy
    for field in ('timeouts','prevotes','precommits','native_block'):
        damaged=deepcopy(seal)
        if field=='timeouts': damaged[field]=[]
        elif field=='native_block': damaged[field]['certificate'].pop(SEATS[1])
        else: damaged[field]['signatures'].pop(SEATS[1])
        try: verify_seal(l,damaged,[p['candidate']])
        except ValueError: pass
        else: raise ValueError('damaged evidence unexpectedly accepted: '+field)
    die(l.height==0,'verification mutated parent')
    put(root/'verdict.json',dict(status='BOUNDED_FIELD_EVIDENCE',claim=c,witnesses=3,threshold=2,round=1,missing_round0_proposer=SEATS[0],altered_refusals=4,
        scope='fixed-height native Peer phase transport over operator-relayed SSM; synthetic common-administration; no live sustained P2P, production parity or public launch claim'))
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser(); a.add_argument('op',choices=('prepare','draft','approve','assemble','step','archive','verify')); a.add_argument('root',type=Path); a.add_argument('--role',choices=ROLES+('keyless',)); a.add_argument('--manifest',type=Path,required=True); a.add_argument('--round-wait',type=float,default=180)
    x=a.parse_args(); assert_root(x.root)
    source_pin(x.manifest)
    if x.op=='prepare': prepare(x.root,x.role)
    elif x.op=='draft': draft(x.root,x.manifest)
    elif x.op=='approve': approve(x.root,x.role,x.manifest)
    elif x.op=='assemble': assemble(x.root,x.manifest)
    elif x.op=='step': die(x.round_wait>0,'bad timeout');step(x.root,x.role,x.manifest,x.round_wait)
    elif x.op=='archive': archive(x.root,x.role,x.manifest)
    else: verify(x.root,x.manifest)
if __name__=='__main__': main()
