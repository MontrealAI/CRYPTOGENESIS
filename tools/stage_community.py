"""Private disconnected #283 build. Run after verifying GitHub attestation 83987794.
Après vérification de l’attestation, préparer la copie privée hors ligne.
python3 -ISB tools/stage_community.py sovereign-validator-TEST.tar.gz /tmp/private-review
Use a new destination outside the checkout. Aucun déploiement ni portefeuille.
"""
import argparse
import io
import json
import tarfile
import zipfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = '4a6eae01aa42c2e1abd8017e78f0235f6a3527d4d73a2bef744b9fd25a043875'
MANIFEST = 'efd549f58a6523f253d8542e4548cb6961d36061154acc6724eba74bd6369829'
PAGES = {
    'index.html': '951c0c51bf4b0b51ad510d918c9420abecc00d24f4ed74ecbabda864358327b1',
    'fr.html': 'dc61fce2408951de974125e437e8a71008e1d1bc848409cf306f420ad32a49f5',
    'verify.js': 'e1f398e36fa49745342516e47010fe236054420b19c7302b30f78359a2303f85',
}


def check(condition, name):
    if not condition:
        raise ValueError(name)


def digest(data):
    return sha256(data).hexdigest()


def build(archive, out):
    check(not out.is_relative_to(ROOT) and not out.exists(), 'use a new external directory')
    pages = {name: (ROOT/'community'/name).read_bytes() for name in PAGES}
    check({k: digest(v) for k, v in pages.items()} == PAGES, 'review entrance changes')
    js = pages['verify.js'].decode()
    check('const PROFILE = null' in js, 'offline only')
    inventory, _ = json.JSONDecoder().raw_decode(js.split('const INVENTORY = ', 1)[1])
    check(len(inventory) == 15, 'browser inventory')
    check(archive.stat().st_size == 30989446, 'archive size')
    data = archive.read_bytes()
    check(digest(data) == ARCHIVE, 'release digest')
    # Read the pinned bytes once. Never extract archive paths or import release code.
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tar:
        files = {m.name.removeprefix('SOVEREIGN-Validator-TEST/'): tar.extractfile(m).read()
                 for m in tar if m.isfile()}
    manifest = files.pop('MANIFEST.json')
    check(digest(manifest) == MANIFEST, 'manifest')
    m = json.loads(manifest)
    check(len(files) == 1448 and {k: digest(v) for k, v in files.items()} == m['files'], 'payload')
    check(m['source'] == 'f1451c5747db481977bc0b1bf2aac89130108ad7', 'source')
    check(digest(files['candidate/runtime.json']) == m['runtime'], 'runtime')
    prefix = 'candidate/baseline/'
    native = {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix) and k.endswith('.py')}
    with zipfile.ZipFile(io.BytesIO(files['candidate/web/core.zip'])) as core:
        check(len(native) == len(core.namelist()) == 770, 'module count')
        check(all(core.read(k) == v for k, v in native.items()), 'module mismatch')
    for path, pin in inventory.items():
        blob = files['candidate/web/' + path]
        check([len(blob), digest(blob)] == pin, path)
        pages['runtime/' + path] = blob
    reader = (ROOT/'test-receipt/index.html').read_bytes()
    check(digest(reader) == '2253d45f038fc2aed28a06a033f9adf09e2e7479602069e1874acc04ab8fc355',
          'review historical reader changes')
    pages = {'community/' + k: v for k, v in pages.items()}
    pages['test-receipt/index.html'] = reader
    out.mkdir(mode=0o700)
    for path, blob in pages.items():
        target = out/path
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open('xb') as stream:
            stream.write(blob)
    print(json.dumps(dict(profile=None, runtime=m['runtime'], release=ARCHIVE,
                          files={k: digest(v) for k, v in pages.items()}), sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    build(args.archive, args.out.resolve())
