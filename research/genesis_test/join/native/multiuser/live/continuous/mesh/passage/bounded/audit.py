"""Read-only check of the combined TEST inputs. No authority or network inferred."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]


def need(ok, why):
    if not ok:
        raise ValueError(why)


def check(path, digest):
    need(path.is_file() and not path.is_symlink() and path.resolve() == path, 'Direct file required')
    with path.open('rb') as f:
        need(file_digest(f,'sha256').hexdigest() == digest, 'Different bytes for '+path.name)


def tree(directory, index, pin):
    check(index, pin)
    files = json.loads(index.read_bytes())['files']
    paths = list(directory.rglob('*'))
    need(not any(p.is_symlink() for p in paths), 'Unexpected link')
    need({str(p.relative_to(directory)) for p in paths if not p.is_dir() and p != index}
         == set(files), 'Different file list')
    for name, digest in files.items():
        check(directory/name, digest)
    return files


def audit(pin, fronts, passage, node, assets):
    manifest = HERE/'inputs.json'
    check(manifest,pin)
    inputs = json.loads(manifest.read_bytes())
    for key, digest in inputs['source_sha256'].items():
        check(BASE/key, digest)
    check(node,inputs['node']['sha256'])
    need(node.stat().st_size == inputs['node']['bytes'], 'NODE length')
    for key, digest in inputs['release_inputs'].items():
        check(assets/key,digest)
    f = tree(fronts, fronts/'FRONTS.json', inputs['fronts_sha256'])
    need(f['relay.py'] == inputs['shared_admission']['sha256'], 'Different admission relay')
    w = tree(passage/'web', passage/'PASSAGE.json', inputs['browser_sha256'])
    need(json.loads((passage/'PASSAGE.json').read_bytes())['fronts'] == inputs['fronts_sha256'],
         'Different participant base')
    print('PASS', len(f), 'front build files,', len(w), 'participant files,',
          len(inputs['source_sha256']), 'source pins, NODE archive and',len(inputs['release_inputs']),
          'Debian release inputs')
    print('HOLD. File identity only. No field assignment, signature or release.')


if __name__ == '__main__':
    audit(sys.argv[1], *(Path(p).absolute() for p in sys.argv[2:]))
