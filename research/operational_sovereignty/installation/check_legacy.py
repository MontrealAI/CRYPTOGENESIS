"""Replay the older public TEST experiment in base and derivative installs without certifying an expansion."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import os
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install_test import package, worker, save
from wheels import kit, KITS, FILENAME, install
from review_binding import checked, need, audit_review

FILES = {'matched.py':'0c2ed0a8845b2fd4c6ef2f36945e99b6647bd1c9b52a7adeb0ae09ce133899b9',
         'mandate/review.py':'169102638f02d5ec573ce2ecce915dc7bb9383926ecef7a441185551108d68d8',
         'mandate/examples.py':'61c862803e558e2cacc84173510f29882a8652495f1bc0315d8a0e32e5c63928'}


def test_case(args, record, role, derivative):
    if derivative:
        archive, result = package(args, role, record)
        filename = FILENAME
    else:
        filename, archive, result = kit(args.kits,role)
    with TemporaryDirectory() as d:
        site, result['runtime_files'] = install(Path(d), filename, archive)
        for path, checksum in FILES.items():
            target = site/'parity'/path
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(checked(args.parity/path,checksum))
        if derivative:
            # The pinned older exercise expected acceptance in the preview.
            # Preserve its other observations and require this specific denial.
            target = site/'parity/matched.py'
            text = target.read_text()
            start = text.index('    ledger.fork(reuse_proposal=False).prepare_block([L.envelope(expansion')
            stop = text.index('    sys.path.insert', start)
            frame = '''    refuse("mandate expansion with holder alone", L.envelope(
        expansion, sign("holder", office.message(expansion))))
    check(reasons["mandate expansion with holder alone"] == "INDEPENDENT_MANDATE_ADMISSION_UNAVAILABLE",
          "unexpected disposition")
    check(before == ledger.state_commitment(), "non-atomic refusal")
'''
            target.write_text(text[:start]+frame+text[stop:])
        result['run'] = json.loads(worker(site,'parity.matched','--worker','rc9'))
        save(args.out/(role+('-guard.json' if derivative else '-base.json')),result)
        return result['run']


def compare(args):
    args.out.mkdir(mode=0o700)
    reg,_ = audit_review(args.review)
    with ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(test_case,args,reg,k,d) for d in (False,True) for k in KITS]
        a,b,c,d = [f.result() for f in jobs]
    for field in ('steps','height','suites','permissions','retry','draft','reasons'):
        need(a[field]==b[field] and c[field]==d[field], 'package difference '+field)
    need(len({x['chain'] for x in (a,b,c,d)})==4, 'shared origin')
    need(len(a['steps'])==len(c['steps'])==43 and a['height']==c['height']==13,'wrong observations')
    changes = [(x,y) for x,y in zip(a['steps'],c['steps'],strict=True) if x!=y]
    need(len(changes)==1, 'unexpected change count')
    before, after = changes[0]
    need(before['result']=='PREVIEW_ACCEPTED_R311_HOLD' and after['result']=='REJECT'
         and {**before,'result':'REJECT'}==after,'unexpected effect')
    data = dict(base=before,derivative=after,origins=4,height=13,checks_per_installation=43,
                refusals=[len(x['reasons']) for x in (a,b,c,d)],qualification='HOLD')
    save(args.out/'result.json',data)
    print('Legacy preview refused in derivative. All other observations unchanged.')


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['review','kits','parity','candidate','engine','out']:
        p.add_argument('--'+k,type=Path,required=True)
    compare(p.parse_args())
