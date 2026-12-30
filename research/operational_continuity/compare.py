"""Keyless comparison. Authenticate the private reference pins before using this program."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import audit
from installed import EDITION, PROFILES, PACKAGES, WHEEL, need, save


def read(path):
    return json.loads(path.read_bytes())


def compare(reader, root, pin, out):
    digest = sha256()
    for profile in PROFILES:
        digest.update((root/(profile+'-pin.json')).read_bytes())
    need(digest.hexdigest()==pin,'retained pins differ')

    def check(index):
        profile = PROFILES[index]
        role = list(PACKAGES)[index]
        peer = list(PACKAGES)[1-index]
        info = read(root/(profile+'-pin.json'))
        issued = read(root/(role+'-issue.json'))
        replay = read(root/(peer+'-replay.json'))
        for report, kit in ((issued,role),(replay,peer)):
            need(report['role']==kit and report['zip_sha256']==PACKAGES[kit]
                 and report['wheel_sha256']==WHEEL and report['profile']==profile
                 and report['history']==info and report['register']['edition']==EDITION,'package drift')
        for field in ('module_sha256','ledger_sha256','legacy_containment_sha256','register'):
            need(issued[field]==replay[field],'installed build mismatch')
        data = read(root/profile/'summary.json')
        need(all(data[k]==v for k,v in info.items()) and data['edition']==EDITION and data['profile']==profile,
             'summary mismatch')
        results = audit(reader,root/profile,info['origin'],info['tip'],info['height'])
        need(results['founder']==data['workload'],'workload drift')
        for item, event in zip(data['events'],results['events'],strict=True):
            need(all(item[k]==event[k] for k in ('height','action','due'))
                 and item['roles']==event['votes'],'event drift')
        save(out/(profile+'-audit.json'),results)
        return data, results

    out.mkdir(mode=0o700)
    with ThreadPoolExecutor(2) as pool:
        (a,x),(b,y) = list(pool.map(check,range(2)))
    need(a['origin']!=b['origin'] and a['tip']!=b['tip'],'histories must stay distinct')
    for field in ('events','workload','refusals','build'):
        need(a[field]==b[field],'profile difference in '+field)
    for field in ('events','founder','changes','fees','earned','renewals','tallies','potential_holder_records'):
        need(x[field]==y[field],'audit difference in '+field)
    report = dict(edition=EDITION, status='HOLD', permissions=[], pins_sha256=pin,
                  scope='Installed wheel plus isolated TEST extension, separate fixtures under one administrator',
                  heights=[a['height'],b['height']], refusals_per_profile=len(a['refusals']),
                  issuer_observations='Refusals and local durations are issuer records, not certified actions.',
                  signatures_per_profile=x['tallies'], phases=x['changes'], fee_atoms=x['fees'],
                  paid_claims=x['earned'], backup_renewals=x['renewals'], founder=x['founder'],
                  founder_records=sum(x['founder'].values()),
                  personal_records=len(x['potential_holder_records']['personal_or_replacement']),
                  distinct_boundaries_including_personal=x['unique_boundaries_including_personal'],
                  routine_founder_records=a['routineFounderRecords'],
                  local_ms={v['profile']:v['elapsedMs'] for v in (a,b)},
                  recovery_ms={v['profile']:v['recoveryElapsedMs'] for v in (a,b)})
    save(out/'comparison.json',report)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reader',type=Path)
    parser.add_argument('root',type=Path)
    parser.add_argument('pin')
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    print(json.dumps(compare(args.reader,args.root,args.pin,args.out),indent=2))
