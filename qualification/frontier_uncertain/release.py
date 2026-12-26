"""Build a deterministic unsigned comparison kit. Verify from a trusted clean checkout."""
from argparse import ArgumentParser
from io import BytesIO
import json
from pathlib import Path
import re
from subprocess import check_output, SubprocessError
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.research_storage import read_bounded, sha256
from qualification.frontier_resilience import lifecycle
from qualification.frontier_trace import release as parent
from sovereign_compute import omega_assets
from . import app, diagnostics, envelope, experiment, replay, windows, witness

ROOT = parent.ROOT
PARENT = '3d218f3dac66e4e59a345a88e3f0ab6cb550d4d42e18d1e57310814a45b8c8e5'
CODE = 'qualification/frontier_uncertain/'
OBS = 'evidence/frontier-uncertain/'
GUIDE = 'docs/FRONTIER-UNCERTAIN.md'
SOURCE = 'f94eff2d7c07de7eb062809396484a88dd39ef54'
SEAL = '7b803185bde4ff54598cfa10ba03455c2aceb40b'
PINS = {
    "browser-attempts.json": "7575f2b8bd88eb665aa5f9d56d80d3594a5e28d1768a0561b2e54d77f5ed4169",
    "browser-before-neighbor.json": "777efc9326ad72d5457ca884d8fe918801607f2f5b047ff577016de6ca0d35db",
    "browser.json": "ef5d5fdb6983d9b6cbb1f4be31dcad492b7b1a533291e7f2476858ac7be61773",
    "cost.json": "be6ac7ab59ac2d23f71da4eabcb04a3faf4d20833ecb374f77254a881c5b0c04",
    "diagnostics.json": "7eea4d46a379a1e841f08745428069c108d5482ac8cad9cb46fdd5dcbb4050a7",
    "interrupted-week-01.json": "583afd938bf21e4d9feb27b8f9db13c70985bc768d4f6a68b071dec7bd29ac40",
    "meter-browser-engine.json": "f3b87eec7757046b0d354158db1f0aaa16146186cd93b7909987b5e7b60124ed",
    "outputs.json": "e270f98687c38f0be8db0835cf6ae6fbb8cddf313c5f9e90e607daac4814ca05",
    "repeat.json": "7d9ea07aad0afef3271f2e69d0d7d061eb81f2fb7842f63c9077c8bb86956ba0",
    "rows.json": "0ba7b4fe2baf7da51716ceaef3f8958bc5e510c48297b55f2aff84cca8e07b3b",
    "seal.json": "318f359fe002747f04f8a033357bb0c6ec1cde9e8b9dae530ae289308e68d13c",
    "summary.json": "4baaf424db23196619f20b5d42de34d5b3910a15a95f74d543662cabf8bd4b69",
    "windows.csv": "029d7e5403ac21e563041c1d4a3a92d1befff4a142df426da01ee9a22a0833d9",
    "windows.json": "010c00d4d2d7399d300371b82562d57636906a0aefcedc66fc31bac880ad664c",
    "witness.json": "868815265b81578a6bf3e2cb9def6cfe256e530931aad8ff79b4e6a1a98df5bd"
}
README = """# FRONTIER Ω · Advisory TEST / TEST consultatif

Open [FRONTIER-Omega-Advisor.html](FRONTIER-Omega-Advisor.html) locally.
Try **Risk review** or audit the one-minute meter example. Compare the
fixed stop, the research policy and doing nothing. Keep exports private.
Use the [guide](docs/FRONTIER-UNCERTAIN.md) for limits, costs, evidence,
source credits and replay. The previous planner and failed trials remain
in the kit. No operating authority, expected savings or financial rights.

Ouvrez [FRONTIER-Omega-Advisor.html](FRONTIER-Omega-Advisor.html) hors ligne.
Essayez **Analyse du risque** ou vérifiez les mesures à la minute. Comparez
l’arrêt fixe, la règle expérimentale et l’inactivité. Gardez vos exports
confidentiels. Le [guide](docs/FRONTIER-UNCERTAIN.md) décrit les limites,
les coûts, les sources et la vérification. Les anciens essais défavorables
restent inclus. Aucune commande d’équipement ni activation financière.

[Previous release / Version antérieure](TRACE-README.md) ·
[Job data / Tâches](qualification/frontier_trace/data/ATTRIBUTION.md) ·
[Meter / Compteur](qualification/frontier_uncertain/envelope/README.md)
""".encode()


def sources():
    def git(*args, payload=None):
        return check_output(['git', '--no-optional-locks', *args], cwd=ROOT, input=payload)
    if git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('use a clean trusted checkout')
    paths = (CODE, OBS, GUIDE, 'tests/test_frontier_uncertain*.py')
    names = git('ls-files', '-z', '--', *paths).decode('ascii').split('\0')[:-1]
    files = {}
    objects = BytesIO(git('cat-file', '--batch', payload=''.join('HEAD:'+s+'\n' for s in names).encode()))
    for name in names:
        path = ROOT / name
        if (not re.fullmatch(r'[a-zA-Z0-9_/-][a-zA-Z0-9_./-]*\.(py|md|json|csv|js|cjs|css|html)', name)
                or path.resolve() != path or any(p.startswith('.') for p in Path(name).parts)):
            raise ValueError('unexpected source path')
        header = objects.readline().split()
        if len(header) != 3 or header[1] != b'blob':
            raise ValueError('missing committed source')
        raw = read_bounded(path, 8*1024*1024)
        if objects.read(int(header[2])) != raw or objects.read(1) != b'\n':
            raise ValueError('working bytes differ from committed file')
        files[name] = raw
    if GUIDE not in files or CODE+'release.py' not in files or 'tests/test_frontier_uncertain_policy.py' not in files:
        raise ValueError('missing guide, release or policy checks')
    return files


def prior(path):
    if path is None:
        files = parent.assemble()
    else:
        # Optional local cache. Never open an unpinned input as a ZIP.
        raw = read_bounded(path, 4_404_373)
        lifecycle.exact(sha256(raw), PARENT)
        with ZipFile(BytesIO(raw)) as z:
            files = {s:z.read(s) for s in z.namelist()}
        for s, data in (parent.parent.sources() | parent.sources()).items():
            if files.get(s) != data:
                raise ValueError('parent checkout changed')
    lifecycle.exact(sha256(parent.archive(files)), PARENT)
    return files


def check_browser(files):
    b = json.loads(files[OBS+'browser.json'])
    lifecycle.exact([b['status'], b['offline'], b['errors'], b['external_requests'],
                     b['script_sha256'], b['html_sha256'], b['meter_csv_sha256'], b['meter_blocks']],
                    ['PASS', True, 0, 0, sha256(files[CODE+'browser.cjs']), sha256(files[app.HTML]),
                     sha256(files[CODE+'envelope/envelope.csv']), 5472])
    for k in ('open_us', 'import_ready_us', 'import_through_download_us', 'meter_import_through_download_us'):
        if type(b[k]) is not int or b[k] <= 0:
            raise ValueError('bad timing receipt')
    if b['import_through_download_us'] < b['import_ready_us']:
        raise ValueError('time order')
    q = app.example()
    for key, method, request in [('decision', 'guard', q), ('control', 'direct', q), ('neighbor', 'neighbor', q),
                                 ('untagged', 'guard', dict(q, tags={}))]:
        payload = replay.export(request, method)
        lifecycle.exact(sha256(payload), b[key+'_sha256'])
        replay.check_forecast(request, json.loads(payload)['plan'])


def receipts(files):
    if not PINS or any(sha256(files[OBS + key]) != val for key, val in PINS.items()):
        raise ValueError('changed evidence')
    outputs = json.loads(files[OBS+'outputs.json'])
    lifecycle.exact([outputs['html'], outputs['generator']],
                    [sha256(files[app.HTML]), sha256(files[CODE+'report.py'])])
    check_browser(files)
    result = experiment.run('verify')
    independent = witness.verify()
    experiment.require(experiment.encode(independent) == experiment.encode(experiment.read(experiment.FOLDER/'witness.json')))
    experiment.require(independent['gate'] == result['gate'] and independent['prices_checked'] == 56)
    experiment.require(experiment.encode(diagnostics.build()) == files[OBS+'diagnostics.json'].rstrip(b'\n'))
    envelope.verify()
    windows.verify()
    return result['gate']


def assemble(cache=None):
    files = prior(cache)
    previous = loads(files['OMEGA-ASSET.json'])
    lifecycle.exact(previous['registered'], False)
    lifecycle.exact(previous['commitment'], omega_assets.metadata_commitment(previous['description']))
    for name in ('OMEGA-ASSET.json', 'INVENTORY.json', 'README.md'):
        files['TRACE-'+name] = files.pop(name)
    extra = sources()
    if extra.keys() & files.keys():
        raise ValueError('unexpected overlapping source')
    files.update(extra)
    files[app.HTML] = app.render()
    files['README.md'] = README
    passed = receipts(files)
    inventory = {name: sha256(raw) for name, raw in files.items()}
    files['INVENTORY.json'] = canonical(inventory) + b'\n'
    gates = lifecycle.GATES | {'operational_authority': False, 'productivity.superiority': 'HOLD'}
    with TemporaryDirectory() as scratch:
        page = Path(scratch)/app.HTML
        page.write_bytes(files[app.HTML])
        implementation = omega_assets.artifact_commitment(page)
    doc = dict(schema=omega_assets.SCHEMA, type='flexible-compute-planner', version='test-uncertainty-1',
               implementation=implementation, capabilities=['forecast', 'maintenance', 'meter-audit', 'stress-test'],
               rights=digest('frontier-local-test-scope-v1', lifecycle.TERMS),
               extensions={'frontier.gates': gates, 'frontier.parent-description': previous['commitment'],
                           'frontier.parent-archive': PARENT, 'frontier.inventory': sha256(files['INVENTORY.json']),
                           'frontier.freeze': SOURCE, 'frontier.seal-commit': SEAL,
                           'frontier.seal': PINS['seal.json'], 'frontier.summary': PINS['summary.json'],
                           'frontier.meter': envelope.RESULT, 'frontier.transfer': PINS['windows.json'],
                           'frontier.simulation-passed': passed})
    record = dict(description=doc, commitment=omega_assets.metadata_commitment(doc),
                  registered=False, gates=gates, terms=lifecycle.TERMS)
    files['OMEGA-ASSET.json'] = canonical(record) + b'\n'
    return files


def release(mode, path, cache=None):
    files = assemble(cache)
    candidate = loads(files['OMEGA-ASSET.json'])
    if mode == 'candidate':
        return candidate
    if mode not in ('build', 'verify') or path is None:
        raise ValueError('choose build or verify with a ZIP path')
    raw = parent.archive(files)
    if mode == 'build':
        with path.open('xb') as stream:
            stream.write(raw)
    if read_bounded(path, len(raw)) != raw:
        raise ValueError('archive differs from trusted rebuild')
    return dict(status='PASS', mode=mode, files=len(files), bytes=len(raw), sha256=sha256(raw),
                candidate=candidate['commitment'], html_sha256=sha256(files[app.HTML]), registered=False)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['candidate', 'build', 'verify'])
    parser.add_argument('path', type=Path, nargs='?')
    parser.add_argument('--parent-zip', type=Path, help='optional exact #369 archive')
    args = parser.parse_args()
    try:
        print(canonical(release(args.mode, args.path, args.parent_zip)).decode('ascii'))
    except (KeyError, ValueError, TypeError, OSError, SubprocessError) as exc:
        parser.error(str(exc))
