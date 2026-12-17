"""Reproducible unsigned Linux TEST reader. No profile directories or signing state."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from archive import check

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[7]
FILES = """archive.py browser.py crosscheck.py manage.mjs node-test.sh
package-lock.json package.json package.py panel.mjs peer.mjs prepare.mjs sources.json
sync.mjs test.mjs trial.mjs README.md GOSSIPSUB-LICENSE DENQUE-LICENSE
evidence/h13.json evidence/h96.json evidence/tests.txt""".split()
BASE = """exercise.py continuous/gateway.py continuous/proof_mirror.py continuous/archive_replay.py
continuous/ingress.py continuous/replica.py continuous/local_tls.sh continuous/evidence/work-client.json
continuous/evidence/earnings.json""".split()
PINS = {'node_modules':'632bfadacf6a1621466bc9f8cdc0ac8e10c30ec22e41416379ba32b85fe6634a',
        '.vendor':'4693deeca09366723bdcc74cdcad66a6caff81c96f80323c4a3ade6e0d50032c'}


def build(kit, small, long, output):
    entries = {}
    def add(p):
        entries[str(p.relative_to(ROOT))] = p.read_bytes()

    for f in FILES:
        add(HERE/f)
    for f in BASE:
        add(HERE.parents[1]/f)
    add(HERE.parents[3]/'web/port.py')
    add(ROOT/'qualification/sovereign_key_recovery/english.txt')
    for name, expected in PINS.items():
        h = sha256()
        for f in sorted((HERE/name).rglob('*')):
            if f.is_file() and not f.is_symlink() and not f.name.endswith('.pyc'):
                add(f)
                h.update(str(f.relative_to(HERE)).encode()+b'\0'+sha256(f.read_bytes()).digest())
        if h.hexdigest() != expected:
            raise ValueError('Dependency tree changed ' + name)
    if sha256(kit.read_bytes()).hexdigest() != '61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd':
        raise ValueError('Core digest')
    with ZipFile(kit) as z:
        for name in z.namelist():
            entries[name] = z.read(name)
    for name, path in [('h13', small), ('h96', long)]:
        report = json.loads((HERE/'evidence'/f'{name}.json').read_bytes())
        anchor = json.loads((path/'anchor.json').read_bytes())
        result = check(path, anchor['pins'], report['root'])
        if (result['first'] != report['first'] or result['last'] != report['last']
                or result['accounts'] != report['accounts'] or result['profile_pin'] != report['profile_pin']):
            raise ValueError('Wrong history')
        entries[name+'.json'] = json.dumps(dict(root=report['root'],pins=anchor['pins']),
                                           sort_keys=True,indent=2).encode()+b'\n'
        for k in result['objects']:
            entries[name+'/'+k] = (path/k).read_bytes()
    entries['START.md'] = (HERE/'README.md').read_bytes()
    entries['node.sh'] = ("""#!/bin/sh
set -eu
cd "$(dirname "$0")"
base=$PWD
case "${1:-}" in
 h13|h96) id=$1 ;;
 *) echo 'Usage: sh node.sh h13|h96 audit|read|mirror|copy [absolute destination]' >&2; exit 2 ;;
esac
shift
action=${1:-audit}
if [ "$#" -gt 0 ]; then shift; fi
cd """ + str(HERE.relative_to(ROOT)) + """
exec sh node-test.sh "$action" "$base/$id" "$base/$id.json" "$@"
""").encode()
    entries['SHA256SUMS'] = ''.join(sha256(buf).hexdigest()+'  '+name+'\n'
                                     for name,buf in sorted(entries.items())).encode()
    with ZipFile(output, 'x') as z:
        for name, data in sorted(entries.items()):
            info = ZipInfo(name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=6)
    print(sha256(output.read_bytes()).hexdigest(), output.name, len(entries))


if __name__ == '__main__':
    build(*map(Path,sys.argv[1:]))
