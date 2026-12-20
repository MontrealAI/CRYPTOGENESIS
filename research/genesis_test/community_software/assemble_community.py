"""Assemble inert TEST software from explicit input paths. No execution of the inputs."""
import hashlib
import io
import json
import tarfile
from pathlib import Path

VALIDATOR = 'sovereign-validator-TEST.tar.gz'
OUTPUT = 'community-00001-TEST.tar'
VALIDATOR_SHA = 'a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33'
MANIFEST_SHA = '37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626'
ADAPTERS = {
    'controls/research/genesis_test/ohio_review/local_lock.py': '5d9ea59e6fa461fc57b257d3efc490b958068cfcb52615940ba16f2a20fe6692',
    'controls/research/genesis_test/ohio_review/preflight.py': '22f3f6093ee49d6c094b98d1ab8451236f2130975269d8beebd2b55b2b8c5c1b',
    'controls/research/genesis_test/trial_grants/trial_grants.py': 'e5013e7beeaa49094a445b4578f1c47943656e110fdf7f138709978b7719796b',
    'progress/research/genesis_test/private_progress/progress.py': 'a0817934ca027672209a40435f82b21497d980cdc12aac979446c46a30c67fe8',
}
SITE = {
    "community/fr.html": "5ca02fef029dd03cba425091ef07853addedee0a54b4c554b84a0268b1c6dcff",
    "community/index.html": "d48db89c956995541effb9ebe41376d57e032311282239cbdd0e4e845a096306",
    "community/runtime/core.zip": "4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380",
    "community/runtime/field.py": "7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19",
    "community/runtime/port.py": "d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658",
    "community/runtime/pq.js": "be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f",
    "community/runtime/py/hashlib-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": "4a6971a70bf547ad93f011e121392803ce1595e62e8b3ca719ffa3ec91384722",
    "community/runtime/py/lzma-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": "51b77233960d4353deee46bd23b39ebfd53039835693f7dc2fa8858c88e8eee8",
    "community/runtime/py/openssl-1.1.1w.zip": "20b92cd9b9adb1a739af9f93772b60c084203aacf63ae1b2353951bd80c97f08",
    "community/runtime/py/pyodide-lock.json": "9c45b916001a750f4102fc287494f3eab215909c7535c626a20db80fd6333e2c",
    "community/runtime/py/pyodide.asm.js": "6b4c90de5b7172873f04f21884d0e9d2274e305fe32116558fe3e4fbe3618d51",
    "community/runtime/py/pyodide.asm.wasm": "a50dd1843f805a0b7c45b61037ee0d7b26dfe85efe0e18ef95a34ad24e401f5f",
    "community/runtime/py/pyodide.js": "b4cb23a53aba19c221659b9fb40a2f18281d685691dc06647fb0afd0681baf98",
    "community/runtime/py/python_stdlib.zip": "16611534726e5d8ac2bd8f926410b2dcb8d6f49aa24913463533b457a2115c16",
    "community/runtime/py/sqlite3-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": "43061928762b03482676a1e11dcef99a003148e59fe914b6a3e41180c382cfc3",
    "community/runtime/py/ssl-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": "1af0b011a3043331a8a2a358832dcee736deff73a55ad0393222ea533942094a",
    "community/runtime/worker.js": "279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01",
    "community/verify.js": "cbe7f9f46f4f5d1060e971c5b3e07770a73a2bc58754cd63344af3032d59e7f3",
    "test-receipt/index.html": "2253d45f038fc2aed28a06a033f9adf09e2e7479602069e1874acc04ab8fc355"
}


def require(ok, name):
    if not ok:
        raise ValueError(name)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path, expected):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), path)
    data = p.read_bytes()
    require(digest(data) == expected, path)
    return data


def collect():
    raw = load(VALIDATOR, VALIDATOR_SHA)
    result = {VALIDATOR: raw}
    for name, pin in ADAPTERS.items():
        result['adapters/' + Path(name).name] = load(name, pin)
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        prefix = 'SOVEREIGN-Validator-TEST/'
        manifest = archive.extractfile(prefix + 'MANIFEST.json').read()
        require(digest(manifest) == MANIFEST_SHA, 'inner manifest')
        m = json.loads(manifest)
        require(m['activation'] is False and m['authority'] is None and
                m['genesis'] is None and m['modules'] == 770, 'scope')
        for path, pin in SITE.items():
            if path.startswith('community/runtime/'):
                inner = 'candidate/web/' + path.removeprefix('community/runtime/')
                blob = archive.extractfile(prefix + inner).read()
                require(digest(blob) == pin == m['files'][inner], path)
            else:
                blob = load('browser/' + path, pin)
            result['site/' + path] = blob
    require(b'const PROFILE = null' in result['site/community/verify.js'], 'active site')
    result['READ-ME.txt'] = (
        'Valueless TEST software only. No enrollment, signing authority, Genesis or live site.\n'
        'Private components require supervised integration and separate approval.\n'
        'Logiciel TEST sans valeur. Aucune inscription, autorisation de signer, genèse ou ouverture.\n'
    ).encode()
    index = dict(schema='community-test-software/1', activation=False, authority=None,
                 genesis=None, browser_profile=None, operational_qualification=False,
                 runtime=m['runtime'], source=m['source'], validator_manifest=MANIFEST_SHA,
                 files={k: digest(v) for k, v in result.items()})
    result['SOFTWARE.json'] = (json.dumps(index, sort_keys=True, separators=(',', ':'))+'\n').encode()
    return result


def build():
    payload = collect()
    with open(OUTPUT, 'xb') as stream, tarfile.open(fileobj=stream, mode='w', format=tarfile.GNU_FORMAT) as tar:
        for path, data in sorted(payload.items()):
            entry = tarfile.TarInfo(path)
            entry.size = len(data)
            entry.mode = 0o644
            tar.addfile(entry, io.BytesIO(data))
    print(digest(Path(OUTPUT).read_bytes()), OUTPUT)


if __name__ == '__main__':
    build()
