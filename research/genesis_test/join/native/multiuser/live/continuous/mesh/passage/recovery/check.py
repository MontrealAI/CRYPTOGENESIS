"""Rebuild two separate signer-free NODEs using only restored IPFS, targets and pins."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import port
from follow import Follower, PARTS, cid, native, raw
from project import Projection

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from restore import restore

BUDGET = 32 << 20
REGISTRY = '07581f1de7e0b86da65d9038becba669b3f5184e838fe761a8b79ccb140d8068'
LEGACY = 'f65b0572e1d5db3bbd8d1d53c11e31c4490b2e343f6bb10a225837395e8262cb'
PRIOR = '812b16f908faa70de8eaae2cfbf37e46e72bb766bb6541dc61903b191a597810'


def sha(b):
    return sha256(b).hexdigest()


def seed(tmp, original, reference):
    # Split the small archived fixture into the original public proof objects.
    def put(obj):
        b = raw(obj)
        key = cid(b)
        (tmp/'input'/key).write_bytes(b)
        return key
    profile = put({k: original[k] for k in ('chain','genesis','policy','pin')})
    m = dict(schema='join-native-history-1', profile=profile, **{k:[] for k in PARTS})
    for i in range(reference['executed']):
        for k in PARTS:
            m[k].append(put(original[k][i]))
        root = put(m)
        if i == 0:
            first = root
    assert root == reference['v1_root'] and first == reference['target']['first']
    cp = original['checkpoints'][0]
    pins = dict(chain=original['chain'], cid=first, height=1, pin=original['pin'],
                tip=cp['statement']['block_id'], head=sha(raw(cp)))
    with closing(Follower(tmp/'follower', pins, BUDGET)) as client:
        assert Projection(tmp/'input').apply(client, root)['target'] == reference['target']
    (tmp/'pins').write_bytes(raw(pins))
    return sha(raw(pins))


def check(mode, path, digest, ref, tmp):
    for folder in ('input','follower','ipfs','empty'):
        (tmp/folder).mkdir(mode=0o700)
    pin = seed(tmp, continuity.source(path, digest), ref)
    t = ref['target']
    target = tmp/'target'
    target.write_bytes(raw(t))
    thash = sha(raw(t))
    command = ['node', HERE.parent/'retention'/'operator.mjs','copy',tmp/'ipfs',str(BUDGET),
               target,thash,tmp/'follower']
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    # Copy only a stopped archive, remove all temporary sources, then open the copy.
    shutil.copytree(tmp/'ipfs',tmp/'backup')
    for name in ('input','follower','ipfs'):
        shutil.rmtree(tmp/name)
    args = [tmp/'backup',BUDGET,target,thash,tmp/'pins',pin,tmp/'empty']
    try:
        restore(*args[:3], '0'*64, *args[4:], BUDGET)
    except ValueError as error:
        assert 'Independent digest mismatch' in str(error)
    else:
        raise AssertionError('Missing independent anchor check')
    assert not list((tmp/'empty').iterdir())
    try:
        restore(*args,4096)
    except ValueError as error:
        assert 'capacity' in str(error), str(error)
    else:
        raise AssertionError('Missing budget refusal')
    partial = list((tmp/'empty').iterdir())
    assert partial and all(native.ref(p.name) for p in partial)
    event = restore(*args,BUDGET,ref['proof']['cid'])
    assert event['proof'] == ref['proof'] and event['target'] == t
    assert event['objects_fetched'] + len(partial) == 4*t['height']+2
    assert event['payload_bytes']+sum(p.stat().st_size for p in partial)==ref['bytes_on_disk']
    try:
        restore(*args,BUDGET)
    except ValueError as error:
        assert 'new or partial' in str(error)
    else:
        raise AssertionError('Existing NODE was not protected')
    shutil.rmtree(tmp/'backup')
    with closing(Follower(tmp/'empty', native.pinned(tmp/'pins',pin), BUDGET, ref['proof']['cid'], t)) as f:
        again = f.recover()
        assert again['target'] == t and again['proof'] == event['proof']
        assert again['current_balance'] is None and again['writes'] is False
        # Reconstruct the original small test fixture only for the transition audit.
        rows, k = [], t['root']
        while k:
            row = f.get(None, k, 4096)
            rows.append({part:f.get(None,row[part]) for part in PARTS})
            k = row['previous']
        doc = f.get(None, row['profile'])
        doc.update({part:[r[part] for r in reversed(rows)] for part in PARTS})
        if mode == 'registry':
            policy = '1a2d58313c8635184b30bf11b332ba46180b2bfbbe14ead6298446b28bc19be8'
            checked = continuity.check(port,doc,policy,mode)
            assert checked['root'] == ref['v1_root']
            assert all(checked[k] == v for k,v in ref['transitions'].items())
            result = dict(escrow_heights=checked['held'],paid=checked['payouts'],
                          replacements=[x['height'] for x in checked['moves']],
                          profiles=checked['admissions'],restricted_reader_stopped_at=checked['restrictedReaderStop']['height'])
        else:
            proof = native.pinned(path.parent/'result.json',
                '533f247ce2d4e3bc7366ce379f8040f6aa6bdee9f4879f05270fdf6013b76f41')
            transactions = [s['native_block']['body']['transactions'][0] for s in doc['seals']]
            grant, = (x for x in transactions if x['body']['kind']=='sponsor_account')
            assert sha(raw(grant)) == proof['claim']['tx'] and grant['body']['payload']['amount']==100
            owner = grant['body']['payload']['account']
            payment = transactions[-1]
            assert sha(raw(payment)) == proof['payment']['tx'] and payment['body']['actor'] == owner
            assert cid(raw(doc['receipts'][-1])) == proof['payment']['receipt']
            account = f.chain.state['accounts'][owner]
            assert account['policy'] == grant['body']['payload']['policy']
            assert account['balance'] == 93 and account['nonce'] == 1
            result = dict(synthetic_grants=1,historical_balance=93,nonce=1,payment=proof['payment']['tx'])
    return dict(history=mode,root=t['root'],height=t['height'],transport=event['transport'],
                reused=len(partial),fetched=event['objects_fetched'],proof_bytes=ref['bytes_on_disk'],
                early_receipt=event['proof']['cid'],current_balance=None,writes=False,**result)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Checks required')
    os.umask(0o077)
    native.engine.keyless()
    module, evidence, registry, legacy = map(Path,sys.argv[1:])
    assert sha((module/'continuity.py').read_bytes()) == 'eed832b9693e9cc2435aefaa266cb0acdb747c27db643f5540ad4b0d34b99a6a'
    sys.path.insert(0,str(module))
    import continuity
    reference = native.pinned(evidence,PRIOR)
    assert reference['registry']['target']['chain'] != reference['legacy']['target']['chain']
    reports = []
    for name,path,digest in [('registry',registry,REGISTRY),('legacy',legacy,LEGACY)]:
        with TemporaryDirectory() as tmp:
            reports.append(check(name,path,digest,reference[name],Path(tmp).resolve()))
    print(json.dumps(reports,indent=2,sort_keys=True))
