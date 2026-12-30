"""Private offline R3.18 installation and cold cross-read. No live adapter."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from review_binding import audit_review, checked, digest, encode, need, EDITION, ARCHIVE, MANIFEST
from wheels import kit, wheel, install, FILENAME, KITS, ENGINE

PROFILES = ('constitutional-test', 'inert-comparison-test')
ROLES = tuple(KITS)
BOOT = """import runpy,sys
sys.path.insert(0,sys.argv.pop(1))
runpy.run_module(sys.argv.pop(1),run_name='__main__',alter_sys=True)
"""


def write(path, data):
    with path.open('xb') as f:
        f.write(data)


def save(path, obj):
    write(path, (json.dumps(obj, indent=2, sort_keys=True)+'\n').encode())


def worker(site, module, *arguments):
    # No application checkout, user site, wallet, or credential lookup in this process.
    env = {k:os.environ[k] for k in ('PATH','LANG','LC_ALL','CRYPTOGENESIS_BUNDLED_LIBCRYPTO')
           if k in os.environ}
    result = subprocess.run([sys.executable,'-IBS','-c',BOOT,str(site),module,*map(str,arguments)],
                            cwd=site.parent, env=env, text=True, capture_output=True)
    need(result.returncode == 0, result.stderr[-2000:])
    return result.stdout


def package(args, role, registration):
    _, original, report = kit(args.kits, role)
    data, info = wheel(original, args.engine, registration)
    if args.candidate:
        checked(args.candidate, info['derivative_sha256'])
    return data, {**report, **info}


def install_pair(args, registration, source, mode):
    def one(role):
        data, report = package(args, role, registration)
        with TemporaryDirectory() as scratch:
            site, count = install(Path(scratch), FILENAME, data)
            report['runtime_files'] = count
            report['mode'] = mode
            report['edition'] = EDITION
            report['archive'] = ARCHIVE
            report['python'] = platform.python_version()
            report['node'] = subprocess.check_output(['node','--version'],text=True).strip()
            report['openssl'] = subprocess.check_output(['openssl','version'],text=True).strip()
            report['platform'] = [platform.system(),platform.machine()]
            need(checked(site/'omega318/review-binding.json',report['binding'])==encode(registration),
                 'register not present')
            if mode == 'build':
                if role == ROLES[0]:
                    write(args.out/FILENAME, data)
            else:
                # Only a freshly made private folder receives the verified instruments.
                folder = site.parent/'review'
                folder.mkdir(mode=0o700)
                for name, b in source.items():
                    write(folder/name, b)
                profile = PROFILES[ROLES.index(role) ^ int(mode=='verify')]
                root = args.out if mode=='issue' else args.history
                location = root/profile
                cmd = [location, folder/MANIFEST, '--profile', profile]
                if mode == 'verify':
                    receipt = args.checkpoint['origins'][profile]
                    need(receipt['producer'] != role and receipt['wheel'] == report['derivative_sha256'],
                         'same issuer or changed wheel')
                    worker(site, 'omega318.exercise', 'verify', *cmd, '--origin', receipt['origin'],
                           '--tip', receipt['tip'], '--height', receipt['height'])
                else:
                    worker(site, 'omega318.exercise', 'run', *cmd)
                summary = json.loads((location/'summary.json').read_bytes())
                x = json.loads((location/'origin').read_bytes())['instrument']
                pins = {k:summary[k] for k in ('origin','height','tip')}
                need(x['profile'] == summary['profile'] == profile
                     and x['edition'] == summary['edition'] == EDITION and x['build']==summary['build'],
                     'signed instrument mismatch')
                need(set(x['build']) == {
                    'model.py', 'rules.js', 'decision.cjs', 'opening.py', 'reviewers.py',
                    'ledger.py', 'sov_constitution.py', 'chartered_procedure.py',
                    'reserve_mandates.py', 'codec.py'}, 'signed module inventory')
                for name, pin in x['build'].items():
                    need(Path(name).name==name,'invalid build label')
                    checked(site/('omega318' if name in ENGINE else 'cryptogenesis')/name,pin)
                report.update(profile=profile, history=pins, summary_sha256=digest((location/'summary.json').read_bytes()))
                if mode=='verify':
                    need(report['summary_sha256']==receipt['summary_sha256'] and
                         all(pins[k]==receipt[k] for k in pins), 'untrusted history projection')
            save(args.out/(role+'-'+mode+'.json'),report)
            return report
    with ThreadPoolExecutor(2) as pool:
        reports = list(pool.map(one, ROLES))
    a,b = reports
    need(a['derivative_sha256']==b['derivative_sha256'], 'different derivatives')
    if mode!='build':
        need(a['history']['origin']!=b['history']['origin']
             and a['history']['tip']!=b['history']['tip']
             and a['history']['height']==b['history']['height'], 'unexpected profile identities')
    return reports


def check_pins(root, pin):
    evidence = json.loads(checked(root/'checkpoint.json',pin))
    need(evidence['edition']==EDITION and evidence['archive']==ARCHIVE and
         set(evidence['origins'])==set(PROFILES), 'different review or profiles')
    for role,profile in zip(ROLES, PROFILES,strict=True):
        rec=evidence['origins'][profile]
        need(rec['producer']==role and type(rec['height']) is int and rec['height']>0, 'unexpected issuer')
        checked(root/profile/'summary.json',rec['summary_sha256'])
        checked(root/(role+'-issue.json'),rec['report_sha256'])
    return evidence


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('build','issue','verify'))
    p.add_argument('--review',type=Path,required=True)
    p.add_argument('--kits',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--engine',type=Path,default=HERE.parent/'engine')
    p.add_argument('--candidate',type=Path,help='Expected local wheel, compared byte for byte to both rebuilds')
    p.add_argument('--history',type=Path)
    p.add_argument('--pin',help='Separately authenticated SHA-256 of checkpoint.json')
    args=p.parse_args()
    for k,v in vars(args).items():
        if isinstance(v,Path):
            setattr(args,k,v.resolve())
    record,src=audit_review(args.review)
    if args.mode=='verify':
        need(args.history and args.pin, 'required independent checkpoint and history')
        args.checkpoint=check_pins(args.history,args.pin)
    else:
        need(args.history is None and args.pin is None,'cannot issue into an existing history')
    args.out.mkdir(mode=0o700)
    reports=install_pair(args,record,src,args.mode)
    if args.mode=='build':
        save(args.out/'register.json',record)
        print('DERIVATIVE', reports[0]['derivative_sha256'])
    elif args.mode=='issue':
        identities = {r['profile']:dict(**r['history'],producer=r['kit'],wheel=r['derivative_sha256'],
                      summary_sha256=r['summary_sha256'],report_sha256=digest((args.out/(r['kit']+'-issue.json')).read_bytes()))
                      for r in reports}
        pin=dict(edition=EDITION,archive=ARCHIVE,origins=identities)
        save(args.out/'checkpoint.json',pin)
        print('CHECKPOINT', digest((args.out/'checkpoint.json').read_bytes()))
    else:
        print('COLD REPLAY',reports[0]['history']['height'],'per origin. No authorizations granted.')


if __name__ == '__main__':
    main()
