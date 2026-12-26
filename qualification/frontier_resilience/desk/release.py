"""Build or compare an unsigned FRONTIER TEST bundle from a trusted clean checkout."""

from argparse import ArgumentParser
from io import BytesIO
import json
import os
from pathlib import Path
import re
from subprocess import CalledProcessError, check_output
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.research_storage import read_bounded, sha256
from sovereign_compute import omega_assets

from .. import lifecycle, successor
from . import build, replay, validate


ROOT = Path(__file__).resolve().parents[3]
DESK = 'qualification/frontier_resilience/desk/'
OBS = 'evidence/frontier-resilience/desk/'
HTML = 'FRONTIER-Omega.html'
GUIDE = 'docs/FRONTIER-OPERATIONS.md'
FREEZE = validate.FREEZE

# The existing field planner imports the native metadata and ledger modules.
# Package only their Python import closure, with no native binaries or key stores.
MODULES = {
    'cryptogenesis': '''__init__ archive browser_access certified_time codec crypto custody economic_amount
        evm_storage evm_storage_tree extensions financial_gate founder_continuity frontier_adapter
        frontier_research history history_renewal ledger native_accounts network node pre_genesis_continuity
        public_observations research research_storage sdk sov_constitution state_pages state_proof submission
        wallet wallet_storage''',
    'sovereign_compute': '''__init__ evm frontier isolated_vm native native_jobs native_sdk omega_assets
        omega_capital omega_commerce omega_meter omega_protocol ordinary_job_archive portable_runtime prague
        prague_client prague_resources prague_state_intent prague_temporal_intent productive_meter
        productive_peak proof_bundle wasm_memory wide_economy''',
    'qualification': 'frontier_capture_productive frontier_dispatch productive_frontier',
    'tests': '''__init__ test_frontier_alternatives test_frontier_batch_controls test_frontier_benchmark
        test_frontier_dispatch test_frontier_durations test_frontier_field test_frontier_margin
        test_frontier_oracle test_frontier_report test_frontier_resilience test_frontier_resilience_lifecycle
        test_frontier_sparse test_frontier_successor''',
}
REQUIRED = {f'{package}/{name}.py' for package, names in MODULES.items() for name in names.split()}
REQUIRED.update({GUIDE, 'docs/FRONTIER-RESILIENCE.md', 'docs/FRONTIER-MARGIN.md', 'docs/FRONTIER-DISPATCH.md',
                 'docs/OMEGA-ASSETS.md', 'docs/WALLET-LICENCE.md', 'tests/test_frontier_desk.py',
                 'tests/test_frontier_desk_replay.py', 'qualification/frontier_capture_inputs/ATTRIBUTION.md',
                 'qualification/productive_meter_inputs/ATTRIBUTION.md'})
REQUIRED.update(DESK + f for f in ('release.py', 'build.py', 'replay.py', 'interface.js', 'screen.css',
                                    'validate.py', 'browser.cjs', 'check-engine.cjs', 'report.py',
                                    'shell.html', 'inputs/ATTRIBUTION.md'))
REQUIRED.update(OBS + f for f in ('browser.json', 'exhaustive.json', 'validation.json', 'summary.json',
                                   'decisions.json', 'timings.json'))
PATHS = ('qualification/frontier_resilience/', 'qualification/frontier_capture_inputs/',
         'qualification/productive_meter_inputs/', 'evidence/frontier-resilience/', 'tests/test_frontier_desk*.py')

QUICKSTART = """# FRONTIER Ω · Offline TEST

Open [FRONTIER-Omega.html](FRONTIER-Omega.html) in a browser. Start with a public example.
Read the [guide](docs/FRONTIER-OPERATIONS.md) before using your own data. Keep exports private.
They include the input readings and the request.

Ouvrez [FRONTIER-Omega.html](FRONTIER-Omega.html) dans un navigateur. Essayez un exemple public.
Consultez le [guide](docs/FRONTIER-OPERATIONS.md) avant d’utiliser vos données. Gardez vos exports
confidentiels. Ils contiennent vos relevés et votre demande.

Optional local replay / Vérification locale facultative • Linux, Python 3.12+

```sh
python3 -BS -m qualification.frontier_resilience.desk.replay export.json
```

An unsigned TEST candidate grants no new rights. No machine control or financial activation.
Cette candidature TEST non signée ne confère aucun nouveau droit. Aucune commande de machine
ni activation financière. [Data sources / Sources](qualification/frontier_resilience/desk/inputs/ATTRIBUTION.md)

Verify the complete ZIP from a separate trusted checkout at the same release revision.
Vérifiez le ZIP complet depuis une copie de confiance distincte de la même révision.

```sh
python3 -BS -m qualification.frontier_resilience.desk.release verify FILE.zip
```
""".encode('utf-8')


def sources():
    """Reject staged changes and compare selected bytes directly to HEAD blobs."""
    def git(*args, data=None):
        return check_output(['git', '--no-optional-locks', *args], cwd=ROOT, input=data,
                            env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'})

    if git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('use a clean release checkout')
    names = git('ls-files', '-z', '--', *PATHS, *sorted(REQUIRED)).decode('ascii').split('\0')[:-1]
    if not REQUIRED.issubset(names):
        raise ValueError('incomplete release checkout')
    for name in names:
        if (not re.fullmatch(r'[A-Za-z0-9_/-][A-Za-z0-9_./-]*\.(py|md|json|css|html|js|cjs|mjs|csv|csv.gz)', name)
                or any(p.startswith('.') or p == '__pycache__' for p in name.split('/'))):
            raise ValueError('unexpected tracked release path')
    refs = ''.join(f'HEAD:{name}\n' for name in names).encode('ascii')
    committed = BytesIO(git('cat-file', '--batch', data=refs))
    payload = {}
    for name in names:
        header = committed.readline().split()
        path = ROOT / name
        if len(header) != 3 or header[1] != b'blob' or path.resolve() != path:
            raise ValueError('expected ordinary tracked source files')
        data = read_bounded(path, 16 * 1024 * 1024)
        if committed.read(int(header[2])) != data or committed.read(1) != b'\n':
            raise ValueError(f'checkout differs from committed bytes in {name}')
        payload[name] = data
    return payload


def check_browser(files, browser):
    """Match each actual local download checksum to its recomputed decision."""
    lifecycle.exact([browser['schema'], browser['decisions_sha256'], browser['script_sha256'],
                     browser['matched_cases'], browser['offline'], browser['external_requests'], browser['page_errors']],
                    ['sovereign.frontier.desk-browser.v1', sha256(files[OBS + 'decisions.json']),
                     sha256(files[DESK + 'browser.cjs']), 24, True, 0, 0])
    rows = json.loads(files[OBS + 'decisions.json'])
    for i, (row, report) in enumerate(zip(rows, browser['observations'], strict=True)):
        data = files[DESK + 'inputs/' + row['source'] + '.csv'].decode('ascii')
        doc = {'schema': replay.SCHEMA, 'csv': data, 'request': row['request'], 'result': row['result']}
        lifecycle.exact([report['index'], report['decision_sha256']], [i, sha256(canonical(doc))])
        a, b = report['ready_us'], report['downloaded_us']
        if type(a) is not int or type(b) is not int or not 0 < a <= b:
            raise ValueError('invalid browser observations')
    checks = loads(files[OBS + 'exhaustive.json'])
    lifecycle.exact([checks['passed'], checks['version'], checks['randomDays'], checks['denseDays']],
                    [True, sha256(files[DESK + 'engine.js']), 500, 24])


def receipts(files):
    """Bind both TEST readbacks to the same rendered HTML and frozen trial."""
    summary = loads(files[OBS + 'summary.json'])
    validation = loads(files[OBS + 'validation.json'])
    browser = loads(files[OBS + 'browser.json'])
    for record in (browser, validation):
        lifecycle.exact([record['status'], record['html_sha256']], ['PASS', sha256(files[HTML])])
    lifecycle.exact([summary['outcomes'], validation['matched_cases'], validation['freeze']],
                    [24, 24, FREEZE])
    lifecycle.exact(summary['freeze'], FREEZE)
    source = ('trial.py', 'engine.js', 'observe.cjs', 'controls.py', 'protocol.json', 'inputs/sources.json')
    lifecycle.exact(summary['source'], {n: sha256(files[DESK + n]) for n in source})
    observed = {n: sha256(files[OBS + n]) for n in ('decisions.json', 'timings.json')}
    lifecycle.exact(summary['files'], observed)
    lifecycle.exact([validation['decisions_sha256'], validation['timing_sha256']],
                    [observed['decisions.json'], observed['timings.json']])
    lifecycle.exact(validation, validate.validate())
    check_browser(files, browser)
    return summary['freeze']


def assemble():
    files = sources()
    files[HTML] = build.render()
    files['README.md'] = QUICKSTART
    freeze = receipts(files)
    parent = successor.verify()
    lifecycle.exact(parent['local_test_routes'], ['batch', 'priority', 'single'])
    inventory = {name: sha256(data) for name, data in files.items()}
    files['INVENTORY.json'] = canonical(inventory) + b'\n'
    with TemporaryDirectory() as folder:
        page = Path(folder) / HTML
        page.write_bytes(files[HTML])
        implementation = omega_assets.artifact_commitment(page)
    document = {
        'schema': omega_assets.SCHEMA, 'type': 'flexible-compute-planner', 'version': 'test-desk-1',
        'implementation': implementation, 'capabilities': ['maintenance', 'priority', 'reserve-sensitivity'],
        'rights': digest('frontier-local-test-scope-v1', lifecycle.TERMS),
        'extensions': {'frontier.parent-description': parent['commitment'], 'frontier.trial-freeze': freeze,
                       'frontier.inventory': sha256(files['INVENTORY.json']),
                       'frontier.validation': inventory[OBS + 'validation.json']}}
    candidate = {'description': document, 'commitment': omega_assets.metadata_commitment(document),
                 'terms': lifecycle.TERMS, 'gates': lifecycle.GATES, 'registered': False}
    files['OMEGA-ASSET.json'] = canonical(candidate) + b'\n'
    return files


def archive(files):
    """Store sorted entries with constant metadata. No compressor-version dependency."""
    stream = BytesIO()
    with ZipFile(stream, 'w') as bundle:
        for name in sorted(files):
            entry = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, files[name])
    return stream.getvalue()


def release(mode, path=None):
    files = assemble()
    candidate = loads(files['OMEGA-ASSET.json'])
    if mode == 'candidate':
        return candidate
    data = archive(files)
    if mode == 'build':
        with path.open('xb') as output:
            output.write(data)
    # The supplied ZIP is never opened as an archive, extracted or executed.
    if read_bounded(path, len(data)) != data:
        raise ValueError('bundle differs from trusted rebuild')
    return {'status': 'PASS', 'mode': mode, 'sha256': sha256(data), 'bytes': len(data),
            'files': len(files), 'html_sha256': sha256(files[HTML]), 'candidate': candidate['commitment']}


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    commands.add_parser('candidate')
    for mode in ('build', 'verify'):
        commands.add_parser(mode).add_argument('path', type=Path)
    args = parser.parse_args()
    try:
        print(canonical(release(args.mode, getattr(args, 'path', None))).decode('ascii'))
    except (OSError, ValueError, KeyError, TypeError, CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
