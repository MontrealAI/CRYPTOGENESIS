"""Rebuild the unsigned trace TEST candidate from an independent trusted checkout."""

from argparse import ArgumentParser
from io import BytesIO
import json
import os
from pathlib import Path
import re
from subprocess import SubprocessError, check_output
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.research_storage import read_bounded, sha256
from qualification.frontier_resilience import lifecycle
from qualification.frontier_resilience.desk import release as parent
from sovereign_compute import omega_assets

from . import app, trial, week


ROOT = trial.ROOT
TRACE = 'qualification/frontier_trace/'
OBS = 'evidence/frontier-trace/'
HTML = app.HTML
GUIDE = 'docs/FRONTIER-TRACE.md'
PATHS = (TRACE, OBS, 'tests/test_frontier_trace*.py', GUIDE)
PARENT = '2daf0e61b6a868d9c85cf750d26399ffccda5bf3faa3163d354689bef0b44e60'
FREEZE = '3fd2adebfac024ae432719cfaa4477f7bbdf5614'
PINS = {
    'outputs.json': 'b6b133885cc01d0df865623a5cf7a5943efda2cd0b6d0d9150ae807ef4229e43',
    'transfer/input.json': 'e468753c14c79494d31ba5b172514b9545dc1fe9eb6d5a47e61b4a66572235d9',
    'transfer/seal.json': '92d439d380706422922b6a487e1845741acb8d9cf8a1da6eae47e232fd8d94b6',
    'transfer/result.json': 'd1a6605c7c395254332ce5f71d835b38f43040df06ea64fc5950a88fa940c83d',
    'browser.json': '315ba8f340aff5f2b96f60b8d1c3ad232c67c15fe204e16a1123ad600194c237',
    'verification.json': '008dde66ad04defd0a3aee3571981fdc595b6c75cd78152af01fd4d7decbdce6',
    'reproduced.json': 'a16e42499578d0fc9134fd72c5c6f87045f2f52e396573970afe5e1ca7120dcb',
    'seal.json': 'f1d50d10c8687d1ce1a9f9c21e5556ee38efaeb32eb361ddaf10887ca737c998',
    'rows.json': 'ca84751d224075e73b5b3a98ac795de305fd724b5e2b2f99adc31dbf489ebd66',
    'summary.json': '5c0de22e3b33dc1ed7488dbfe8f1dd86476d3baacf0d3aefb1aa9152f8247cc5',
    'cost.json': '7844f152fd64f41a3c65fb97e2ca9f787c707fef2207b9909e1383d3baa9b3dc',
}
archive = parent.archive

QUICKSTART = """# FRONTIER Ω · Offline TEST / TEST hors ligne

Open [FRONTIER-Omega-Trace.html](FRONTIER-Omega-Trace.html) locally in a recent browser.
Try the example and read the [guide](docs/FRONTIER-TRACE.md). The flexible stop failed the
historical comparison. Review the locked plan and stress test before interpreting a forecast.
Check all three CSVs before import. Replace the example jobs, history and meter readings.
Changing one file leaves the other two unchanged. Declined jobs have blank schedule times.
Keep exports private. The decision JSON contains all three input files.

Ouvrez [FRONTIER-Omega-Trace.html](FRONTIER-Omega-Trace.html) localement dans un navigateur récent.
Essayez l’exemple et lisez le [guide](docs/FRONTIER-TRACE.md). L’arrêt flexible a échoué au test
historique. Examinez le témoin à heure fixe et le test de charge avant d’interpréter la prévision.
Vérifiez les trois CSV avant l’importation. Remplacez les tâches, l’historique et les relevés
de l’exemple. Modifier un fichier laisse les deux autres intacts. Les horaires des tâches écartées
restent vides. Gardez les exports confidentiels. Le JSON de décision contient les trois fichiers.

Optional local replay / Vérification locale facultative · Linux, Python 3.12+, Node.js 24

```sh
python3 -BS -m qualification.frontier_trace.app replay export.json
python3 -BS -m qualification.frontier_trace.trial reproduce
python3 -BS -m qualification.frontier_trace.week reproduce
```

Verify the ZIP from a separate trusted checkout at the same release revision.
Vérifiez le ZIP depuis une copie de confiance distincte de la même révision.

```sh
python3 -BS -m qualification.frontier_trace.release verify FILE.zip
```

Unsigned TEST only. No equipment control, financial activation or new rights.
TEST non signé. Aucune commande d’équipement, activation financière ou attribution de droits.

[PM100](qualification/frontier_trace/data/ATTRIBUTION.md) ·
[Meters / Compteurs](qualification/frontier_trace/data/METERS.md) ·
[Prior release / Version précédente](PARENT-README.md) ·
[Wallet licence, listed files only / Licence du portefeuille, fichiers indiqués seulement](docs/WALLET-LICENCE.md)
""".encode('utf-8')


def sources():
    """Select only tracked trace files and compare raw bytes against Git objects."""
    def git(*args, data=None):
        return check_output(['git', '--no-optional-locks', *args], cwd=ROOT, input=data,
                            env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'})

    if git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('use a clean trusted release checkout')
    names = git('ls-files', '-z', '--', *PATHS).decode('ascii').split('\0')[:-1]
    required = {GUIDE, TRACE + 'report.py', TRACE + 'week.py', TRACE + 'WEEK.md',
                'tests/test_frontier_trace.py', 'tests/test_frontier_trace_transfer.py', TRACE + 'release.py', TRACE + 'app.py', TRACE + 'ui.html',
                TRACE + 'ui.css', TRACE + 'ui.js', TRACE + 'data/ATTRIBUTION.md',
                TRACE + 'data/METERS.md', 'tests/test_frontier_trace_audit.py',
                'tests/test_frontier_trace_summary.py'}
    if not required.issubset(names):
        raise ValueError('incomplete trace release')
    for name in names:
        if (not re.fullmatch(r'[A-Za-z0-9_./-]+\.(py|md|json|csv|js|cjs|mjs|css|html|txt|pdf)', name)
                or any(p.startswith('.') or p == '__pycache__' for p in name.split('/'))):
            raise ValueError('unexpected trace release path')
    refs = ''.join(f'HEAD:{name}\n' for name in names).encode('ascii')
    objects = BytesIO(git('cat-file', '--batch', data=refs))
    files = {}
    for name in names:
        path = ROOT / name
        header = objects.readline().split()
        if len(header) != 3 or header[1] != b'blob' or path.resolve() != path:
            raise ValueError('expected ordinary tracked trace files')
        data = read_bounded(path, 16 * 1024 * 1024)
        if objects.read(int(header[2])) != data or objects.read(1) != b'\n':
            raise ValueError(f'checkout differs from committed bytes in {name}')
        files[name] = data
    return files


def check_browser(files):
    """Match observed downloads to both recomputed views of the built-in example."""
    b = loads(files[OBS + 'browser.json'])
    lifecycle.exact([b['status'], b['offline'], b['external_requests'], b['errors'],
                     b['html_sha256'], b['script_sha256']],
                    ['PASS', True, 0, 0, sha256(files[HTML]), sha256(files[TRACE + 'browser.cjs'])])
    times = [b[k] for k in ('open_us', 'import_ready_us', 'import_through_download_us')]
    if any(type(n) is not int or n <= 0 for n in times) or times[1] > times[2]:
        raise ValueError('invalid browser timing receipt')
    q = app.example()
    script = """const {plan}=require('./policy.js'), q=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
        process.stdout.write(JSON.stringify(['frontier','locked'].map(m=>plan(q,m))));"""
    plans = json.loads(check_output(['node', '-e', script], input=trial.encode(q), cwd=trial.HERE, timeout=90))
    for key, plan in zip(('decision_sha256', 'control_sha256'), plans, strict=True):
        doc = dict(schema=app.SCHEMA, request=q, plan=plan)
        doc['sha256'] = sha256(trial.encode(doc))
        lifecycle.exact(b[key], sha256(trial.encode(doc) + b'\n'))


def receipts(files):
    """Require the exact original study, including its failed superiority gate."""
    lifecycle.exact({k: sha256(files[OBS + k]) for k in PINS}, PINS)
    seal = loads(files[OBS + 'seal.json'])
    lifecycle.exact(seal['source'], FREEZE)
    for path, expected in seal['files'].items():
        lifecycle.exact(sha256(files[path]), expected)
    for path, expected in seal['weeks'].items():
        lifecycle.exact(sha256(files[OBS + path]), expected)
    expected = dict(status='PASS', mode='verify', paired=756, gate=False,
                    rows_sha256=PINS['rows.json'], summary_sha256=PINS['summary.json'])
    lifecycle.exact(trial.run('verify', trial.ARCHIVE), expected)
    lifecycle.exact(loads(files[OBS + 'reproduced.json']), expected | {'mode': 'reproduce'})
    lifecycle.exact(loads(files[OBS + 'verification.json']), dict(
        status='PASS', schedules=756, appointments=14471, projections=10584,
        seal_sha256=PINS['seal.json'], verifier_sha256=sha256(files[TRACE + 'verify.py'])))
    check_browser(files)
    outputs = loads(files[OBS + 'outputs.json'])
    lifecycle.exact(outputs['artifacts'][HTML], sha256(files[HTML]))
    lifecycle.exact(outputs['report_generator'], sha256(files[TRACE + 'report.py']))
    lifecycle.exact(week.check(), dict(
        status='PASS', schedules=42, appointments=668, passed=False,
        checks=dict(higher_net=False, no_fewer_clean=True, no_more_energy=False, no_more_overload=False)))


def assemble():
    files = parent.assemble()
    lifecycle.exact(sha256(archive(files)), PARENT)
    previous = loads(files['OMEGA-ASSET.json'])
    lifecycle.exact(previous['registered'], False)
    lifecycle.exact(previous['commitment'], omega_assets.metadata_commitment(previous['description']))
    for name in ('README.md', 'INVENTORY.json', 'OMEGA-ASSET.json'):
        files['PARENT-' + name] = files.pop(name)
    extra = sources()
    if files.keys() & extra.keys():
        raise ValueError('trace files overlap the prior release')
    files.update(extra)
    files[HTML] = app.render()
    files['README.md'] = QUICKSTART
    receipts(files)
    inventory = {name: sha256(data) for name, data in files.items()}
    files['INVENTORY.json'] = canonical(inventory) + b'\n'
    with TemporaryDirectory() as folder:
        page = Path(folder) / HTML
        page.write_bytes(files[HTML])
        implementation = omega_assets.artifact_commitment(page)
    gates = lifecycle.GATES | {'productivity.superiority': 'HOLD', 'operational_authority': False}
    document = {
        'schema': omega_assets.SCHEMA, 'type': 'flexible-compute-planner', 'version': 'test-trace-1',
        'implementation': implementation, 'capabilities': ['forecast', 'maintenance', 'stress-test'],
        'rights': digest('frontier-local-test-scope-v1', lifecycle.TERMS),
        'extensions': {'frontier.parent-description': previous['commitment'],
                       'frontier.parent-archive': PARENT, 'frontier.trial-freeze': FREEZE,
                       'frontier.inventory': sha256(files['INVENTORY.json']),
                       'frontier.seal': PINS['seal.json'], 'frontier.summary': PINS['summary.json'],
                       'frontier.transfer-result': PINS['transfer/result.json'],
                       'frontier.gates': gates, 'frontier.superiority-passed': False}}
    candidate = dict(description=document, commitment=omega_assets.metadata_commitment(document),
                     terms=lifecycle.TERMS, gates=gates, registered=False)
    files['OMEGA-ASSET.json'] = canonical(candidate) + b'\n'
    return files


def release(mode, path=None):
    files = assemble()
    candidate = loads(files['OMEGA-ASSET.json'])
    if mode == 'candidate':
        return candidate
    if mode not in ('build', 'verify') or path is None:
        raise ValueError('choose build or verify and provide a ZIP path')
    data = archive(files)
    if mode == 'build':
        with path.open('xb') as output:
            output.write(data)
    # Compare raw bytes. Never extract or execute a supplied archive.
    if read_bounded(path, len(data)) != data:
        raise ValueError('bundle differs from trusted trace rebuild')
    return dict(status='PASS', mode=mode, sha256=sha256(data), bytes=len(data), files=len(files),
                html_sha256=sha256(files[HTML]), candidate=candidate['commitment'], superiority=False)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    commands.add_parser('candidate')
    for mode in ('build', 'verify'):
        commands.add_parser(mode).add_argument('path', type=Path)
    args = parser.parse_args()
    try:
        print(canonical(release(args.mode, getattr(args, 'path', None))).decode('ascii'))
    except (OSError, ValueError, KeyError, TypeError, SubprocessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
