"""Inspect a freshly staged directory. Mutations only touch a disposable copy."""
from pathlib import Path
import shutil
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_profile as profile

def rejected(web):
    try:
        profile.verify(web)
    except ValueError:
        return
    raise AssertionError('accepted changed profile')

source = Path(sys.argv[1])
print(profile.verify(source))
with tempfile.TemporaryDirectory() as temp:
    web = shutil.copytree(source, Path(temp)/'web')
    for name in profile.trusted()['files']:
        path = web/name
        original = path.read_bytes()
        path.write_bytes(original+b'!')
        rejected(web)
        path.write_bytes(original)
    path = web/'core.zip'
    path.unlink()
    rejected(web)
    path.symlink_to((source/'core.zip').resolve())
    rejected(web)
    path.unlink()
    shutil.copyfile(source/'core.zip', path)
    (web/'extra.js').write_bytes(b'')
    rejected(web)
    (web/'extra.js').unlink()
    profile.verify(web)
print('29 alterations, missing core, linked core and extra file refused')
