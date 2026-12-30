"""Private, isolated TEST qualification using pinned RC9 packages and the candidate engine.

Never load a running machine, existing state directory, wallet, or remote endpoint.
Install only in disposable targets. Keep all private QA material outside Git.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

PACKAGES = {
    'NODE': 'faf81c4c45c502b249cbf57caf16f9ac77868c518bd2a54c83164b62922ccfd2',
    'WALLET': '2a9a83f9c25857b370888cd69c380bc118fee48c14c2395fd32ace73afdfa23c',
}
WHEEL = '785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa'
EDITION = '2d8ac31983969e4b511ea172022b00c0e36a0fe6aff90fb53f8efe6a174941c5'
REGISTER_PINS = {'R3.13-case-index.csv': '277ad63b50a0701a69588c5c3766b08e2cfe0dddc5e1d8aa546b248febbc54ce',
                 'R3.13-clause-case-links.csv': '500bea7fdb3b7284af10a1d3ec7c0cf502268dd036efcc369e33a73c6bee2783',
                 'R3.13-consolidated-clause-register.csv': 'e02364b40f9c9597a60ecb9d2cfff8639628d612ad2a1f83753b011d9269e10f',
                 'R3.13-revised-clauses.csv': 'e56aa74aea96427458e22e1cd72f7b29f01e0f7885a1d4d2aec4d0c6d296d203',
                 'R3.13-schedule-case-links.csv': 'd68e74a73128b25feede32657ec2cca6b682b3a68e10eb6a7eebf328c4439f9b',
                 'R3.13-unified-acceptance-register.csv': '9198b71ce177edb7521bfe05bcc9caadf47bd59c4753c9d7afd9ed94650a386c'}
FOUNDER = 'f2fd2a4881f1531c1193be5b68c563e4b5e9927f6a3c576c99617e2e8c4dd242'
PARITY = {'matched.py':'0c2ed0a8845b2fd4c6ef2f36945e99b6647bd1c9b52a7adeb0ae09ce133899b9',
          'mandate/review.py':'169102638f02d5ec573ce2ecce915dc7bb9383926ecef7a441185551108d68d8',
          'mandate/examples.py':'61c862803e558e2cacc84173510f29882a8652495f1bc0315d8a0e32e5c63928'}
PROFILES = ['constitutional-test', 'inert-comparison-test']
MODEL = ('model.py', 'rules.js', 'decision.cjs', 'exercise.py')
HERE = Path(__file__).resolve().parent


def need(valid, message):
    if not valid:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def checked(path, pin):
    b = path.read_bytes()
    need(digest(b) == pin, 'wrong bytes for ' + path.name)
    return b


def save(path, obj):
    with path.open('x') as fh:
        json.dump(obj, fh, indent=2, sort_keys=True)
        fh.write('\n')


def load_model_source(src, dst):
    dst.mkdir(mode=0o700)
    mapping = {}
    for name in MODEL:
        data = (src/name).read_bytes()
        (dst/name).write_bytes(data)
        mapping[name] = digest(data)
    return mapping


def source_register(src):
    """Check the private review documents and both directions of the navigation register."""
    manifest = src/'R3.13-source-commitments.json'
    data = json.loads(checked(manifest, EDITION))
    terms = data['exact_source_sha256']
    need(data['edition'] == '8.8.8-R3.13' and len(terms) == 4, 'wrong set of instruments')
    for name, pin in terms.items():
        checked(src/name, pin)
    schedules = re.findall(r'^## (A[0-9]+) ', (src/'03-Adoption-and-Assurance-R3.13.md').read_text(), re.M)
    need(schedules == ['A'+str(i) for i in range(1,33)], 'assurance order')
    def rows(name):
        with (src/('R3.13-'+name+'.csv')).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    for filename, pin in REGISTER_PINS.items():
        checked(src/filename, pin)
    clauses = rows('consolidated-clause-register')
    bodies = {}
    for filename in sorted(terms)[:2]:
        for key, title, body in re.findall(r'^### (D?\d+\.\d+)  (.*?)\n(.*?)(?=^#|\Z)',
                                           (src/filename).read_text(), re.M|re.S):
            need(key not in bodies, 'duplicate clause')
            bodies[key] = (filename,title,digest(body.strip().encode()))
    need(len(bodies)==210 and all(bodies[c['clause']] == (c['source'], c['title'], c['canonical_body_sha256'])
                                  for c in clauses), 'clause digest mismatch')
    cases = rows('unified-acceptance-register')
    need(len(clauses) == len({c['clause'] for c in clauses}) == 210, 'clause index')
    need(len(cases) == len({c['case_id'] for c in cases}) == 144, 'case index')
    need(all(c['disposition'] == 'HOLD' for c in clauses + cases), 'premature acceptance')
    edges = {(r['case_id'],r['clause']) for r in rows('clause-case-links')}
    need(len(edges) == len(rows('clause-case-links')) == 2709, 'clause edge count')
    schedules_edges = {(r['case_id'],r['schedule']) for r in rows('schedule-case-links')}
    need(schedules_edges == {(c['case_id'],x) for c in rows('case-index') for x in c['schedule_links'].split(';') if x}
         and len(schedules_edges)==357, 'schedule edge count')
    need(edges == {(c['case_id'],x) for c in rows('case-index') for x in c['clause_links'].split(';') if x}
         == {(x,c['clause']) for c in clauses for x in c['case_links'].split(';') if x}, 'asymmetric references')
    return dict(schema='private-installed-review/1', edition=EDITION, status='HOLD', adopted=False,
                source_digests=terms, clauses=len(clauses), schedules=len(schedules), cases=len(cases),
                links=len(edges), schedule_links=len(schedules_edges), register_hashes=REGISTER_PINS)


def install(tmp, downloads, role):
    prefix = 'SOVEREIGN-' + role + '-RC9-531461ada348-TEST'
    archive = downloads/(prefix+'.zip')
    report = dict(role=role, zip_sha256=PACKAGES[role], wheel_sha256=WHEEL)
    with ZipFile(io.BytesIO(checked(archive, PACKAGES[role]))) as z:
        names = z.namelist()
        need(len(set(names)) == len(names), 'duplicate archive entry')
        hashes = z.read(prefix+'/SHA256SUMS').decode().splitlines()
        for line in hashes:
            expected, name = line.split('  ', 1)
            need(digest(z.read(prefix+'/'+name)) == expected, 'kit checksum')
        report['package_checksums'] = len(hashes)
        if role == 'NODE':
            register = json.loads(z.read(prefix+'/research/genesis_test/constitutional_testnet/constitution-parity-register.json'))
            report['legacy_register'] = {k:register[k] for k in ('clause_count','schedule_count','accepted_full_clauses')}
        wheel, = [n for n in names if n.endswith('.whl')]
        payload = z.read(wheel)
        need(digest(payload) == WHEEL, 'wheel digest')
    path = tmp/Path(wheel).name
    path.write_bytes(payload)
    target = tmp/'installed'
    subprocess.run([sys.executable,'-Im','pip','install','--disable-pip-version-check','--no-compile',
                    '--no-deps','--no-index','--target',str(target),'-q',str(path)], check=True)
    with ZipFile(path) as z:
        entries = [n for n in z.namelist() if not n.endswith('/') and n.startswith(('cryptogenesis/', 'sovereign_compute/'))]
        for n in entries:
            need((target/n).read_bytes() == z.read(n), 'installed content drift')
        report['checked_runtime_members'] = len(entries)
    report['ledger_sha256'] = digest((target/'cryptogenesis/ledger.py').read_bytes())
    return target, report


def contain(target):
    """Deny the old TEST-only SET path. It has no independent admission or custody evidence.
    Only a new disposable profile can use the candidate model's positive rule.
    """
    f = target/'cryptogenesis/founder_authority.py'
    body = checked(f, FOUNDER).decode()
    old = '            reserve_mandates.decide(state, authority, genesis[FIELD], payload, height)'
    new = '''            if decision == reserve_mandates.SET and 'constitutional_test' in genesis:
                raise LedgerError("INDEPENDENT_MANDATE_ADMISSION_UNAVAILABLE")
''' + old
    need(body.count(old) == 1, 'unknown legacy handler')
    f.write_text(body.replace(old,new))
    return digest(f.read_bytes())


def worker(target, module, *args):
    # No source checkout on this interpreter's path. The requested package must be installed.
    env = dict(os.environ, PYTHONNOUSERSITE='1', PYTHONPATH=str(target))
    return subprocess.run([sys.executable,'-BP','-m',module,*map(str,args)],env=env,cwd=target.parent,
                          text=True,capture_output=True,check=False)


def invoke(target, module, *args):
    result = worker(target,module,*args)
    need(result.returncode == 0, result.stderr[-3000:])
    return result.stdout


def legacy(args, role, patched):
    with TemporaryDirectory() as td:
        site, report = install(Path(td), args.downloads, role)
        for name, pin in PARITY.items():
            f = site/'parity'/name
            f.parent.mkdir(exist_ok=True,parents=True)
            f.write_bytes(checked(args.parity/name,pin))
        if patched:
            report['test_containment_sha256'] = contain(site)
            f = site/'parity/matched.py'
            original = f.read_text()
            start = original.index('    ledger.fork(reuse_proposal=False).prepare_block([L.envelope(expansion')
            end = original.index('    sys.path.insert', start)
            replacement = '''    refuse("mandate expansion with holder alone", L.envelope(
        expansion, sign("holder", office.message(expansion))))
    check(reasons["mandate expansion with holder alone"] == "INDEPENDENT_MANDATE_ADMISSION_UNAVAILABLE",
          "unrelated refusal")
    check(before == ledger.state_commitment(), "failed change was not atomic")
'''
            f.write_text(original[:start] + replacement + original[end:])
        value = json.loads(invoke(site,'parity.matched','--worker','rc9'))
        report['run'] = value
        name = role+('-containment' if patched else '-legacy')
        save(args.out/(name+'.json'),report)
        return report


def compare_legacy(args):
    with ThreadPoolExecutor(4) as pool:
        results = [pool.submit(legacy,args,role,patched) for patched in (False,True) for role in PACKAGES]
        reports = [future.result() for future in results]
    a,b,c,d = [r['run'] for r in reports]
    for k in ('steps','height','suites','permissions','retry','draft','reasons'):
        need(a[k] == b[k] and c[k] == d[k], 'different NODE/WALLET results '+k)
    need(len(set(r['chain'] for r in (a,b,c,d))) == 4, 'shared origin')
    need(len(a['steps']) == len(c['steps']) == 43 and a['height'] == c['height'] == 13, 'scope drift')
    diff = [(old,new) for old,new in zip(a['steps'],c['steps'],strict=True) if old!=new]
    need(len(diff) == 1, 'unrelated behavior changed')
    old,new = diff[0]
    need(old['result'] == 'PREVIEW_ACCEPTED_R311_HOLD' and new['result'] == 'REJECT'
         and {**old,'result':'REJECT'} == new, 'unexpected disposition')
    report = dict(scope='Legacy RC9 TEST and separate containment installs. Diagnostic only.', status='HOLD',
                  profiles=4, distinct_origins=4, certified_per_profile=a['height'], observations_per_profile=len(a['steps']),
                  before=old, after=new, refusals=[len(x['reasons']) for x in (a,b,c,d)], permissions=[])
    save(args.out/'containment.json',report)
    print(json.dumps(report))


def exercise(args, role, issue):
    index = list(PACKAGES).index(role)
    profile = PROFILES[index if issue else 1-index]
    folder = args.out/profile
    with TemporaryDirectory() as td:
        site, report = install(Path(td),args.downloads,role)
        report['legacy_containment_sha256'] = contain(site)
        report['module_sha256'] = load_model_source(args.engine,site/'engine')
        report['profile'] = profile
        review = site/'private-review'
        review.mkdir(mode=0o700)
        title = 'R3.13-source-commitments.json'
        manifest = checked(args.source/title, EDITION)
        (review/title).write_bytes(manifest)
        for name,pin in {**REGISTER_PINS, **json.loads(manifest)['exact_source_sha256']}.items():
            (review/name).write_bytes(checked(args.source/name,pin))
        register = source_register(review)
        save(site/'R3.13-register.json',register)
        report['register'] = register
        path = review/title
        if issue:
            invoke(site,'engine.exercise','run',folder,path,'--profile',profile)
        else:
            pin = json.loads((args.out/(profile+'-pin.json')).read_bytes())
            invoke(site,'engine.exercise','verify',folder,path,'--profile',profile,'--origin',pin['origin'],
                   '--tip',pin['tip'],'--height',pin['height'])
        summary = json.loads((folder/'summary.json').read_bytes())
        instrument = json.loads((folder/'origin').read_bytes())['instrument']
        need(instrument['profile']==profile and instrument['edition']==EDITION, 'profile or edition mismatch')
        for filename,checksum in instrument['build'].items():
            package = 'engine' if filename in MODEL else 'cryptogenesis'
            checked(site/package/filename,checksum)
        report['operation'] = 'issue' if issue else 'fresh-opposite-package-replay'
        report['history'] = {k:summary[k] for k in ('height','origin','tip')}
        if issue:
            save(args.out/(profile+'-pin.json'),report['history'])
        save(args.out/(role+('-issue' if issue else '-replay')+'.json'),report)
        return summary


def candidate(args, issue):
    with ThreadPoolExecutor(2) as p:
        jobs = [p.submit(exercise,args,r,issue) for r in PACKAGES]
        a,b = [j.result() for j in jobs]
    need(a['origin'] != b['origin'] and a['tip'] != b['tip'], 'non-isolated origins')
    need(a['height'] == b['height'], 'height mismatch')
    print('created' if issue else 'replayed', a['height'], 'certificates per history')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('legacy','issue','replay'))
    parser.add_argument('downloads',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--parity',type=Path)
    parser.add_argument('--engine',type=Path)
    parser.add_argument('--source',type=Path)
    args = parser.parse_args()
    for name,value in vars(args).items():
        if isinstance(value, Path):
            setattr(args,name,value.resolve())
    if args.mode != 'replay':
        args.out.mkdir(mode=0o700)
    if args.mode == 'legacy':
        need(args.parity, 'pass the exact parity directory from PR 432')
        compare_legacy(args)
    else:
        need(args.engine and args.source, 'pass the model directory and private review source directory')
        candidate(args,args.mode=='issue')
