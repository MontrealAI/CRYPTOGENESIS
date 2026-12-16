"""Build the unsigned field extension without rewriting a single mesh1 member."""
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

BASE_SHA256 = '997de417378a08b5ab05085020ccef6288bdbb8454e1e580de8ccb3deafe59e4'
HERE = Path(__file__).resolve().parent
PREFIX = 'research/genesis_test/join/native/multiuser/live/continuous/mesh/field/'
FILES = 'cli.mjs field.mjs gate.mjs transport.mjs routes.mjs tests.mjs audit.py'.split()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(source, output):
    if digest(source.read_bytes()) != BASE_SHA256:
        raise ValueError('Wrong downloaded NODE kit')
    with ZipFile(source) as z:
        entries = {p:z.read(p) for p in z.namelist()}
    manifest = entries['SHA256SUMS'].decode().splitlines()
    if len(entries)!=4170 or len(manifest)!=4169:
        raise ValueError('Wrong inventory')
    for line in manifest:
        expected,name=line.split('  ',1)
        if digest(entries[name])!=expected:
            raise ValueError(name)
    extra={PREFIX+f:(HERE/f).read_bytes() for f in FILES}
    for f in ('field.sh','FIELD.md'):
        extra[f]=(HERE/f).read_bytes()
    extra['FIELD.sha256']=''.join(digest(b)+'  '+p+'\n' for p,b in sorted(extra.items())).encode()
    if entries.keys() & extra.keys():
        raise ValueError('Would overwrite original kit')
    with ZipFile(output,'x') as z:
        for name,data in sorted({**entries,**extra}.items()):
            info=ZipInfo(name)
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=6)
    print(digest(output.read_bytes()),output.name)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
