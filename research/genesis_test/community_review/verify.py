"""Run from the extracted evidence directory. Authenticate the archive and build digest first."""
from pathlib import Path
import sys,json,hashlib
base=Path(__file__).resolve().parent
def sha(data): return hashlib.sha256(data).hexdigest()
def require(ok):
    if not ok: raise ValueError('Evidence binding mismatch')
if len(sys.argv)!=2 or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
    raise SystemExit('python3 -ISB verify.py TRUSTED_BUILD_SHA256')
b=(base/'build.json').read_bytes()
require(sha(b)==sys.argv[1])
build=json.loads(b)
for name,h in build['inputs'].items():
    path=base/name
    require(path.resolve().is_relative_to(base) and not path.is_symlink() and sha(path.read_bytes())==h)
for path in base.rglob('*'):
    require(not path.is_symlink())
    if path.is_file() and path!=base/'build.json':
        require(str(path.relative_to(base)) in build['inputs'])
sys.path.insert(0,str(base/'audit'))
from review import check,read,raw
from lock import projection
lock=projection(build)
session=read(base/'session.json')
require(session['runtime']==sha(raw(lock)) and session['profile']==build['profile_sha256'])
require(session['binding']==sha(raw(dict(lock,profile_sha256=session['profile']))))
require(read(base/'runtime.json')==lock)
require(build['genesis_sha256']==sha(raw(read(base/'history.json')['genesis'])))
print(json.dumps(check(base,sys.argv[1]),sort_keys=True))
print('PASS isolated historical payment only. Community Genesis and public opening HOLD.')
