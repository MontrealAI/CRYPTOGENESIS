"""Resolve the original partial-payment response against a fresh opposite installation."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install_test import ROLES, PROFILES, HERE, check_pins, package, worker, save, write
from review_binding import EDITION, digest, need, audit_review
from wheels import FILENAME, install


def resolve(args, reg, index):
    profile, role = PROFILES[index], ROLES[1-index]
    pins = args.checkpoint['origins'][profile]
    artifact, build = package(args,role,reg)
    need(build['derivative_sha256']==pins['wheel'] and role!=pins['producer'],'different package')
    folder = args.history/profile
    with TemporaryDirectory() as d:
        site, count = install(Path(d),FILENAME,artifact)
        # Only use the keyless receipt reader shipped in the authenticated wheel.
        reader = (args.engine/'receipt.py').read_bytes()
        need((site/'omega317/receipt.py').read_bytes() == reader, 'unexpected receipt reader')
        write(site/'lookup_fixture.py',b"""
import json
from pathlib import Path
import sys
from omega317.receipt import lookup

folder=Path(sys.argv[1])
final=json.loads(sys.argv[2])
term=dict(effect='bridge:1',claim='bridge',recipient='provider',amount=40,fee=4)
first={**final,'height':4,'tip':json.loads((folder/'4').read_bytes())['receipt']['block_hash']}
# Recheck the entire authenticated history before relying on the derived H4 checkpoint.
after=lookup(folder,final,term,[first])
before=lookup(folder,first,term)
if (after['originalReceipt']!=before['originalReceipt'] or before['remainingCoverage']!=65
        or before['principalStillOwed']!=60 or before['remainingFeeRoom']!=5
        or after['remainingCoverage']!=0 or after['settledEffects']!=['bridge:1','bridge:2']):
    raise ValueError('lost response recovery mismatch')
forbidden=[]
for name,expected,compares in [('CHECKPOINT_CONFLICT',term,[dict(first,tip='conflict')]),
                                ('EFFECT_DISCREPANCY',dict(term,amount=41),[])]:
    try:
        lookup(folder,first,expected,compares)
    except ValueError as e:
        if str(e)!=name:
            raise
        forbidden.append(name)
    else:
        raise ValueError('unexpected reconciliation')
missing=lookup(folder,first,dict(term,effect='bridge:2',amount=60,fee=5))
if missing['status']!='UNRESOLVED' or missing['permission'] is not False:
    raise ValueError('unknown effect incorrectly authorized')
print(json.dumps(dict(before=before,after=after,refusals=forbidden,missing=missing)))
""")
        checkpoint = dict(profile=profile,edition=EDITION,
                          **{k:pins[k] for k in ('height','tip','origin')})
        report = json.loads(worker(site,'lookup_fixture',folder,json.dumps(checkpoint)))
        save(args.out/(role+'-receipt.json'),dict(receiver=role,profile=profile,receipt_reader=digest(reader),
             wheel=pins['wheel'],runtime_files=count,permission=False,**report))


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('kits','history','review','out','candidate'):
        p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--engine',type=Path,default=HERE.parent/'engine')
    p.add_argument('--pin',required=True)
    args=p.parse_args()
    args.history=args.history.resolve()
    args.checkpoint=check_pins(args.history,args.pin)
    reg,_=audit_review(args.review)
    args.out.mkdir(mode=0o700)
    with ThreadPoolExecutor(2) as pool:
        tasks=[pool.submit(resolve,args,reg,i) for i in range(2)]
        for task in tasks:
            task.result()
    print('Two original receipts reconciled by opposite packages. No resubmission.')
