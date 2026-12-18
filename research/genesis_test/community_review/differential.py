"""Offline #268 comparison. Authenticate the input archive separately before use."""
import hashlib, json, subprocess, sys, tempfile, zipfile
from copy import deepcopy
from pathlib import Path

PIN = "3eec0fb8e0fbf44e6e87a7c66f67af13652d9e80fa4642f91b93ebc2275d7b41"


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reject(call):
    try:
        call()
    except ValueError as exc:
        return [type(exc).__name__, str(exc)]
    raise RuntimeError("accepted an invalid case")


def trial(base, core):
    sys.path[:0] = [str(core), str(base/'audit'), str(base/'web')]
    from review import read, replay
    from qualification.unified_rules import StandardNativeLedger, StandardNativeStore
    from qualification.unified_network import StandardCrypto, verify_certified
    import port
    d, proof, reported, pins = [read(base/(k+'.json')) for k in ('history','browser','replay','pins')]
    result = replay(d, proof, reported, pins)
    chain, _, rows = port.replay(d, False, recover=True)
    require(chain.tip == result['tip'] and rows == reported['rows'], 'adapter')
    denied = {}
    for name, change in {
        'chain': lambda x: x.update(chain='0'*64),
        'policy': lambda x: x.update(pin='0'*64),
        'witness': lambda x: x['checkpoints'][-1]['approvals'].popitem(),
        'receipt': lambda x: x['receipts'][-1][0].update(packet={}),
    }.items():
        x = deepcopy(d)
        change(x)
        denied[name] = reject(lambda: replay(x, proof, reported, pins))
    c = StandardCrypto()
    chain = StandardNativeLedger(d['genesis'], c)
    for name, change in {
        'duplicate-seat': lambda g: g['validators'].update({'seat-b': g['validators']['seat-a']}),
        'negative-allocation': lambda g: g['accounts']['recipient'].update(balance=-1),
        'extra-authority': lambda g: g.update(unapproved_authority=True),
        'negative-fee': lambda g: g['native_fees'].update(transfer=-1),
    }.items():
        g = deepcopy(d['genesis'])
        change(g)
        denied[name] = reject(lambda: StandardNativeLedger(g,c))
    roots = []
    with tempfile.TemporaryDirectory() as tmp:
        for seal in d['seals']:
            block = seal['native_block']
            body = block['body']
            tx, = body['transactions']
            require(chain.fork().prepare_block([tx]) == body, 'proposal')
            if body['height'] == 3:
                for name, change in {
                    'nonce': lambda t: t['body'].update(nonce=t['body']['nonce']+1),
                    'foreign': lambda t: t['body'].update(chain_id='0'*64),
                    'unsigned': lambda t: t.update(signatures={}),
                    'fee': lambda t: t['body']['payload'].update(fee=0),
                    'amount': lambda t: t['body']['payload'].update(amount=8),
                    'actor': lambda t: t['body'].update(actor='recipient'),
                }.items():
                    t = deepcopy(tx)
                    change(t)
                    denied[name] = reject(lambda: chain.fork().prepare_block([t]))
                for phase in ('prevotes','precommits'):
                    bad = deepcopy(seal)
                    bad[phase]['signatures'].popitem()
                    denied[phase] = reject(lambda: verify_certified(chain, bad))
                for field in ('parent_hash','state_root'):
                    b = deepcopy(block)
                    b['body'][field] = '0'*len(body[field])
                    denied[field] = reject(lambda: chain.fork().commit(b))
                b = deepcopy(block)
                b['certificate'].popitem()
                denied['quorum'] = reject(lambda: chain.fork().commit(b))
                b = deepcopy(block)
                sig = next(iter(b['certificate'].values()))
                k = next(iter(sig))
                sig[k] = ('A' if sig[k][0] != 'A' else 'B') + sig[k][1:]
                denied['signature'] = reject(lambda: chain.fork().commit(b))
            chain = verify_certified(chain, seal)
            denied['repeat-'+str(chain.height)] = reject(lambda: chain.fork().prepare_block([tx]))
            for write in (True, False):
                store = StandardNativeStore(Path(tmp), d['genesis'], crypto=c)
                try:
                    if write:
                        store.commit(block)
                        store.commit(block)
                    require(store.block(chain.height) == block and store.ledger.tip == chain.tip
                            and store.ledger.state == chain.state, 'store')
                finally:
                    store.close()
            roots.append([tx['body']['kind'], chain.tip, chain.state_commitment()])
    from cryptogenesis import continuity_machine as vm
    desc = dict(vm='sovereign.test.exact-linear.v1', program=dict(weights=[2,-1], target=5))
    try:
        extension = [vm.evaluate(desc, [4,n]) for n in (3,4)]
    except ValueError as exc:
        extension = str(exc)
    require(all((Path(mod.__file__).is_relative_to(core) if mod.__file__ else list(mod.__path__) == [str(core.joinpath(*name.split('.')))]) for name,mod in sys.modules.items()
                if name.split('.')[0] in ('cryptogenesis','qualification','sovereign_compute')), 'mixed core')
    from cryptogenesis import founder_continuity as fc
    continuity = dict(stewardship=None, dispute=None, conflicting_dispositions={},
                      linked_record={'case': dict(designation='removed',
                                                   resolution=dict(witness_policy='retained'))})
    authority = {fc.FIELD: continuity}
    return dict(result=result, roots=roots, refused=denied, linear=extension,
                policy=[fc.restricted(authority),list(fc.policies(authority))])


def main(base):
    require(digest(base/'build.json') == PIN, 'build')
    require(digest(base/'verify.py') == "1c1a627088aec635f35358037158fc4e80b95492d79c90333796c6e7ed8261d4", 'driver')
    subprocess.run([sys.executable,'-ISB',str(base/'verify.py'),PIN],check=True,stdout=subprocess.DEVNULL)
    tip = base/'web/core.zip'
    changed = {}
    with tempfile.TemporaryDirectory() as tmp:
        original = Path(tmp)/'original.zip'
        with zipfile.ZipFile(tip) as z, zipfile.ZipFile(original,'w') as out:
            for name in z.namelist():
                old = (base/'baseline'/name).read_bytes()
                new = z.read(name)
                if old != new:
                    changed[name] = [hashlib.sha256(b).hexdigest() for b in (old,new)]
                out.writestr(zipfile.ZipInfo(name),old,compress_type=zipfile.ZIP_DEFLATED)
            require(len(z.namelist()) == 770 and len(changed) == 14, 'scope')
        for archive in (original,tip):
            with zipfile.ZipFile(archive) as src:
                src.extractall(Path(tmp)/archive.stem)
        a,b = [json.loads(subprocess.check_output([sys.executable,'-ISB',__file__,str(base),str(Path(tmp)/p.stem)]))
               for p in (original,tip)]
        ext = [x.pop('linear') for x in (a,b)]
        require(ext == ['unknown installed verifier adapter',[True,False]], 'extension')
        policy = [x.pop('policy') for x in (a,b)]
        require(policy == [[False,[]],[True,['retained']]], 'policy difference')
        require(a == b, 'unexpected discrepancy')
        build = json.loads((base/'build.json').read_bytes())
        print(json.dumps(dict(scope='historical TEST only',build=PIN,script=digest(Path(__file__)),
                              original=digest(original),integrated=digest(tip),changed=changed,
                              comparison=a,linear=ext,policy=policy,source=[build['baseline'],build['integrated']],
                              web={k:v for k,v in build['inputs'].items() if k.startswith('web/')}),
                         indent=2,sort_keys=True))


if __name__ == '__main__':
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, 'use python3 -ISB')
    if len(sys.argv) == 2:
        main(Path(sys.argv[1]).resolve())
    else:
        print(json.dumps(trial(*map(Path,sys.argv[1:]))))
