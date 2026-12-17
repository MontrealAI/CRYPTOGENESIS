"""After clean closure, compare signed history with the stopped local IPFS copy."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'quorum/challenge'))
from helia_receipt import bind, check, replay


def audit(app, root):
    bind(app)
    from follow import Follower, native, local, raw
    from proof_mirror import PARTS
    browser = json.loads(native.bounded(root/'observations.json',65536))
    target = browser['target']
    h = target['height']
    check(h in (8,11) and browser['field_verified'] is False,'Private lab only')
    pins = json.loads(native.bounded(root/'verified/pins.json'))
    check(raw(target)==native.bounded(root/'target.json') and pins['cid']==target['first'],
          'Anchor disagreement')
    reports = [json.loads(row) for row in (root/'network.jsonl').read_bytes().splitlines()]
    totals = reports.pop()
    check(len(reports)==h and totals['bootstrapUnavailable'] and totals['version']==2,
          'Network observation incomplete')
    node = root/'node'
    store = node/'verified'
    prev = None
    for i,r in enumerate(reports,1):
        counts = {'direct':min(i,4)*4+2}
        if i>4:
            counts['relay'] = (i-4)*4
        check(r['height']==i and r['objects']==counts,'Unexpected transfer count')
        chunk = json.loads(local(store,r['root']))
        check(chunk['height']==i and chunk['previous']==prev,'Broken chunk link')
        prev = r['root']
        for k in PARTS:
            local(store,chunk[k])
        if i==7:
            receipt = chunk['receipts']
    check(prev==target['root'],'Unobserved head')
    with closing(Follower(store,pins,64<<20,receipt,floor=target)) as reader:
        event = reader.recover()
        match = event['proof']
        check(reader.used==totals['payload'] and event['target']==target and match['height']==7 and
              event['current_balance'] is None and not event['writes'],'Cold observer disagreement')
    tx, = match['ids']
    with TemporaryDirectory() as scratch:
        copy = Path(scratch).resolve()/'helia'
        shutil.copytree(node/'helia',copy,symlinks=True)
        check(not any(p.is_symlink() for p in copy.rglob('*')),'Unexpected path')

        def verify(head=target, request=tx):
            return replay(app,copy,64<<20,pins,head,receipt,request)

        proof = verify()
        check(proof['proof']==match,'Cold mirror disagreement')
        for args,reason in ((dict(request='0'*64),'Receipt not established'),
                            (dict(head=dict(target,tip=pins['tip'])),'Unwitnessed target'),
                            (dict(head=dict(target,chain='other')),'Target or network mismatch')):
            try:
                verify(**args)
            except ValueError as exc:
                check(str(exc)==reason,'Unexpected refusal')
            else:
                raise ValueError('Invalid evidence accepted')
        check(verify()['proof']==match,'Failed to recover original payment')
    return dict(proof=proof,refused=['transaction','tip','chain'],repeated=True,
                transport=totals,field_verified=False)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('app','root'):
        parser.add_argument(name,type=Path)
    print(json.dumps(audit(**vars(parser.parse_args())),indent=2))
