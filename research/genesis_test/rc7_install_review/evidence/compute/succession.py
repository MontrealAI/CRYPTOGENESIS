"""Four native TEST peers, one compute-enabled lineage. No operational keys."""
import hashlib,json,os,sys,tempfile
from pathlib import Path
REV="629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136"
RUNTIME=Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(RUNTIME))
os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']='/usr/lib/x86_64-linux-gnu/libcrypto.so.3'
os.environ['CRYPTOGENESIS_LIBSODIUM']='/usr/lib/x86_64-linux-gnu/libsodium.so.23'
from cryptogenesis import evolution_archive, evolution_constitution, evolution_registry as registry, ledger, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from cryptogenesis.delayed_settlement import pins
from qualification.native_history import seal_reader
from qualification.unified_network import StandardCrypto,verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification import direct_round, versioned_seals, evolution_campaign as reference
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from sovereign_compute import batch_campaign as jobs,native,portable_runtime as guest,wasm_memory as wasm
HOST='test-units-v1'
WAT="""(module
(import "sovereign" "read" (func $read (param i64) (result i64)))
(memory 1 1)
(func (export "execute") (param i64 i64 i64 i64 i64) (result i64) (i64.const 0))
(func (export "query") (param i64 i64 i64 i64 i64) (result i64)
(i64.mul (call $read (i64.const 1)) (local.get 2))))"""
MODULE='AGFzbQEAAAABDwJgAX4BfmAFfn5+fn4BfgISAQlzb3ZlcmVpZ24EcmVhZAAAAwMCAQEFBAEBAQEHEwIHZXhlY3V0ZQABBXF1ZXJ5AAIKEAIEAEIACwkAQgEQACACfgsADgRuYW1lAQcBAARyZWFk'
EDGES=reference.EDGES+(('wasm',wasm.COMPONENT,wasm.specification()),
                       (guest.slot(HOST),HOST,guest.specification(HOST,MODULE)))
def need(ok,reason):
    if not ok: raise ValueError(reason)
def descriptor(name,spec=None):
    dep=digest('test-profile-wheel', '7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b')
    if name==wasm.COMPONENT: dep=wasm.dependencies()
    if name==HOST: dep=guest.dependencies()
    review=digest('test-review-recipe',dict(name=name,sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    return registry.descriptor(name,REV,dep,spec or digest('test-baseline',name),review,MODULE if name==HOST else None)
def reject(fn):
    try: fn()
    except ValueError: return
    raise AssertionError('unapproved change accepted')
def issue(out):
    out.mkdir(mode=0o700)
    seals=out/'seals'
    seals.mkdir(mode=0o700)
    backend,roles,keys,base=jobs.material()
    initial={**registry.BASE,'cryptography':reference.finality.ORIGINAL}
    reviewers={c:wallet.new_keys(backend,ledger.PQ_ONLY_ALGORITHMS) for c in initial}
    cfg=dict(constitution=evolution_constitution.pin(),history=evolution_archive.PROFILE,
        active={c:descriptor(n) for c,n in initial.items()},
        reviewers={c:ledger.make_policy(k.values()) for c,k in reviewers.items()})
    genesis={**base,registry.FIELD:cfg,'native_compute':dict(profile=native.STRICT_PROFILE,base_fee=3,fuel_price=1,compile_byte_fee=1,
        batch=dict(actions=4,bytes=ledger.MAX_NATIVE_BATCH_BYTES,fuel=native.MAX_FUEL,collect_ms=1000),
        storage=dict(pages=jobs.state_pages.APP_PAGE_ENVELOPE,reserved_bytes=jobs.state_pages.APP_BYTE_ENVELOPE))}
    wallet.write_json(out/'genesis.json',genesis)
    start=StandardNativeLedger(genesis,backend)
    with tempfile.TemporaryDirectory() as tmp,LiveNetwork(Path(tmp)/'peers',start,
                  {n:keys[n] for n in roles},tls=True,governed=True) as peers:
        peers.start(roles)
        def add(item):
            height=peers.ledger.height+1
            ingress=roles[(height-1)%len(roles)]
            response=submit(peers.root/ingress,item,standard=True,governed=True)
            need(response.get('accepted') and not response.get('duplicate'),str(response))
            seal=peers.collect(height,roles)
            need(seal['native_block']['body']['transactions']==[item],'inclusion')
            for n in roles:
                s=peers.status(n,height)
                need(s['height']==s['store_height']==height and s['tip']==peers.ledger.tip,'durable quorum')
            if height>4: versioned_seals.write(seals,height,dict(source='local-quorum',seal=seal))
            else: wallet.write_json(seals/f'{height:08d}.json',seal)
            print('certified',height,file=sys.stderr,flush=True)
        def invoke(actor,phase,data):
            body=peers.ledger.transaction('compute',actor,dict(action=phase,input=data))
            add(ledger.envelope(body,wallet.sign_message(backend,keys[actor],ledger.tx_message(body))))
        def work(phase):
            actor,data=jobs.commands(phase,0,genesis)
            invoke(actor,phase,data)
        work('job_commission')
        for component,name,spec in EDGES:
            chain=peers.ledger
            old=registry.predecessor(chain.state[registry.FIELD]['active'],component)
            successor=descriptor(name,spec)
            intent=dict(component=component,previous=digest('evolution-capability-v1',old),successor=successor,
                        constitution=cfg['constitution'],parent=chain.tip,state_root=chain.state_commitment(),height=chain.height+1)
            tx=chain.transaction(registry.KIND,'governance',intent,valid_for=1)
            votes={n:wallet.sign_message(backend,keys[n],ledger.tx_message(tx)) for n in sorted(chain.state['governors'])[:chain.quorum]}
            proof=wallet.sign_message(backend,reviewers[registry.authority(component)],ledger.proof_message(tx))
            reject(lambda:chain.prepare_block([ledger.envelope(tx,approvals=votes)]))
            reduced=dict(list(votes.items())[:-1])
            reject(lambda:chain.prepare_block([ledger.envelope(tx,approvals=reduced,proof=proof)]))
            add(ledger.envelope(tx,approvals=votes,proof=proof))
        terms=dict(component=guest.slot(HOST),pin=digest('evolution-capability-v1',successor),program=[7],
                   call=dict(operation=1,args=[6,0,0],fuel=100))
        reject(lambda: guest.evaluate(peers.ledger.state,'sponsor-1',{**terms,'pin':digest('other',0)}))
        invoke('sponsor-1',guest.ACTION,terms)
        for phase in jobs.PHASES[1:]:work(phase)
        return pins(peers.ledger)
def verify(out,pin):
    genesis=wallet.read_json(out/'genesis.json')
    need('financial_authority' not in genesis and genesis[registry.FIELD]['constitution']==evolution_constitution.pin(),'authority')
    chain=StandardNativeLedger(genesis,StandardCrypto())
    initial=sum(a['balance'] for a in chain.state['accounts'].values())
    fetch=seal_reader(out/'seals')
    compressed=versioned_seals.heights(out/'seals')
    need(sorted(compressed)==list(range(5,12)),'storage switch')
    ownership={name:a['policy'] for name,a in chain.state['accounts'].items()}
    observed=[]
    first=None
    for h in range(1,12):
        seal=fetch(h)
        need((seal.get('format')==direct_round.FORMAT)==(h>3),'consensus switch')
        prior=chain
        chain=verify_certified(chain,seal)
        state=chain.state
        item,=seal['native_block']['body']['transactions']
        job=state['compute']['jobs']['verification-0']
        need(job['escrow']==(15 if h<11 else 0),'escrow')
        need(sum(a['balance'] for a in state['accounts'].values())+job['escrow']==initial,'supply')
        need({name:a['policy'] for name,a in state['accounts'].items()}==ownership,'ownership')
        if h==1: first=(chain.tip,transaction_id(item))
        if 2<=h<=6:
            component,name,spec=EDGES[h-2]
            record=state[registry.FIELD]['transitions'][-1]
            need(record['component']==component and record['successor']==descriptor(name,spec)
                 and record['parent']==prior.tip and record['state_root']==prior.state_commitment(),'wrong upgrade')
            observed.append(dict(component=component,implementation=name,height=h,escrow=job['escrow']))
        if h==7:
            target=transaction_id(item)
            receipt=state['compute']['receipts'][target]
            need(receipt['status']=='committed' and receipt['result']==42,'upgraded execution')
    need(pins(chain)==pin and job['escrow']==0 and len(state[registry.FIELD]['transitions'])==5 and job['status']=='settled','terminal')
    original=verify_certified(StandardNativeLedger(genesis,StandardCrypto()),fetch(1))
    need(original.tip==first[0] and first[1]==transaction_id(fetch(1)['native_block']['body']['transactions'][0]),'first receipt')
    need(state['compute']['receipts'][target]==receipt,'receipt preservation')
    return dict(result='PASS',profile='disposable Compute-enabled evolution, distinct from constitutional v888.2 and LIGHT',
        source=REV,first_transaction=first[1],upgrades=observed,initial_supply=initial,final_supply=initial,execution_result=42,
        job=job['status'],ownership_preserved=True,head=pin,financial_authority=False,live_hours=0)
if __name__=='__main__':
    os.umask(0o077)
    need(sys.flags.isolated and not sys.flags.optimize and sys.dont_write_bytecode and os.geteuid(),'run as ordinary user with -IB')
    out=Path(sys.argv[3]).resolve()
    if sys.argv[2]=='issue': result=issue(out)
    elif sys.argv[2]=='verify':
        raw=Path(sys.argv[4]).read_bytes()
        need(hashlib.sha256(raw).hexdigest()==sys.argv[5],'external pin')
        result=verify(out,json.loads(raw))
    else: raise ValueError('issue or verify')
    print(json.dumps(result,sort_keys=True))
