"""Disposable R3.18 role process, authenticated stdio carrier, no public endpoint.
Each role generates and retains its own dual-PQ keys in a private directory.
The carrier must already authenticate the intended host. No field admission.
"""
import sys, os, stat, json, fcntl
from pathlib import Path
from cryptogenesis import codec, crypto, ledger as L, wallet
from omega318 import model as m
from transport_lab import BoundLedger, BoundStore, SEATS, WITNESSES, need, claim, verify_roster, roster_message, CHECKPOINT
from mixed_r318 import adapter_pin

def private(path):
    path.mkdir(mode=0o700, exist_ok=True)
    st=path.lstat()
    need(stat.S_ISDIR(st.st_mode) and not st.st_mode&0o077 and st.st_uid==os.getuid(), 'PRIVATE_ROLE_DIRECTORY')

def lock(path,value):
    if path.exists():
        need(wallet.read_json(path)==value,'PIN_CHANGED')
    else:
        wallet.write_json(path,value)

def worker(name, root, edition):
    os.umask(0o077)
    need(name in (*SEATS,*WITNESSES),'ROLE')
    private(root)
    fd=os.open(root/'role.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    need(stat.S_ISREG(os.fstat(fd).st_mode) and not os.fstat(fd).st_mode&0o077,'ROLE_LOCK_MODE')
    try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise SystemExit('ROLE_ALREADY_ACTIVE')
    # Keep the descriptor alive until process exit, including pre-genesis seal.
    signer=crypto.OpenSSLCrypto()
    identity=root/'identity.json'
    if not identity.exists():
        wallet.save_wallet(identity,wallet.new_keys(signer,L.PQ_ONLY_ALGORITHMS))
    keys=wallet.load_wallet(identity,signer)
    policy=L.make_policy(keys.values())
    lock(root/'role.json',dict(role=name,edition=edition,policy=policy))
    store=None; pin=None
    try:
        for line in sys.stdin.buffer:
            try:
                need(len(line)<=codec.MAX_BYTES+1,'MESSAGE_TOO_LARGE')
                req=codec.loads(line); op=req['op']
                if op=='policy':
                    need(set(req)=={'op'},'FIELDS'); result=policy
                elif op=='seal':
                    need(name in SEATS and set(req)=={'op','instrument'},'SEAL_SCOPE')
                    x=req['instrument']
                    need(x['profile']=='constitutional-test' and x['edition']==edition and x['adapter']==adapter_pin() and x['build']==m.build(),'INSTRUMENT_SCOPE')
                    need(x['genesis']['validators'][name]==policy,'ROLE_POLICY')
                    message=m.message(name,x)
                    lock(root/'seal-instrument.json',x)
                    f=root/'seal-signature.json'
                    if not f.exists(): wallet.write_json(f,wallet.sign_message(signer,keys,message))
                    result=wallet.read_json(f)
                elif op=='roster-sign':
                    need(set(req)=={'op','bound','instrument'},'FIELDS')
                    bound,ins=req['bound'],req['instrument']
                    need(bound['edition']==edition,'EDITION')
                    ledger=BoundLedger(bound)
                    need(ins['origin']==ledger.chain_id and ins['schema']=='R318-disposable-loopback/1' and set(ins['policies'])==set(WITNESSES),'ROSTER_SCOPE')
                    expected=ledger.genesis['validators'][name] if name in SEATS else ins['policies'][name]
                    need(expected==policy,'ROLE_POLICY')
                    if name in SEATS: need(wallet.read_json(root/'seal-instrument.json')==bound['envelope']['instrument'],'ORIGIN_CHANGED')
                    lock(root/'bound.json',bound);lock(root/'roster-instrument.json',ins)
                    f=root/'roster-signature.json'
                    if not f.exists(): wallet.write_json(f,wallet.sign_message(signer,keys,roster_message(ins)))
                    result=wallet.read_json(f)
                elif op=='bind':
                    need(set(req)=={'op','bound','roster'} and store is None,'BIND_SCOPE')
                    bound,roster=req['bound'],req['roster']
                    lock(root/'bound.json',bound);lock(root/'roster-instrument.json',roster['instrument'])
                    need(bound['edition']==edition,'EDITION')
                    ledger=BoundLedger(bound);pin=verify_roster(ledger,roster)
                    need((ledger.genesis['validators'][name] if name in SEATS else roster['instrument']['policies'][name])==policy,'ROLE_POLICY')
                    lock(root/'roster.json',roster)
                    store=BoundStore(root/'store',bound,validator=name if name in SEATS else None,keys=keys if name in SEATS else None)
                    result=claim(store.ledger,pin)
                elif op=='status':
                    need(store is not None,'NOT_BOUND');result=claim(store.ledger,pin)
                elif op=='vote':
                    need(store is not None and name in SEATS,'NOT_VALIDATOR')
                    result=store.vote(req['body'])
                elif op=='commit':
                    need(store is not None,'NOT_BOUND');result=store.commit(req['block'])
                elif op=='checkpoint':
                    need(store is not None and name in WITNESSES and store.ledger.height>0,'NOT_WITNESS')
                    current=claim(store.ledger,pin)
                    need(req['claim']==current,'CHECKPOINT_DIFFERENT_HEAD')
                    f=root/f"checkpoint-{current['height']}.json"
                    if f.exists():
                        result=wallet.read_json(f);need(result['claim']==current,'WITNESS_LOCK_CONFLICT')
                    else:
                        result=dict(claim=current,signature=wallet.sign_message(signer,keys,CHECKPOINT+codec.canonical(current)))
                        wallet.write_json(f,result)
                elif op=='quit':
                    print(codec.canonical({'ok':True,'result':True}).decode(),flush=True)
                    break
                else: raise ValueError('UNKNOWN_OPERATION')
                answer={'ok':True,'result':result}
            except (ValueError,KeyError,TypeError,OSError) as exc:
                answer={'ok':False,'error':str(exc)}
            print(codec.canonical(answer).decode(),flush=True)
    finally:
        if store: store.close()
        os.close(fd)

if __name__=='__main__': worker(sys.argv[1],Path(sys.argv[2]),sys.argv[3])
