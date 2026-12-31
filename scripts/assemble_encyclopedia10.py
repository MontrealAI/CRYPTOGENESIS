"""Offline assembly exclusively from a locked set of flat, untrusted data parts."""
from pathlib import Path
import json,hashlib,sys,zipfile,shutil
def verify(ok,what):
    if not ok: raise ValueError(what)
def checksum(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def assemble(parts,manifest,pin,dest):
    verify(checksum(manifest)==pin,'manifest hash')
    records=json.loads(manifest.read_bytes())['assets']
    wanted={x['name']:x for x in records}
    verify(len(wanted)==len(records)==11,'expected eleven assets')
    verify(all(k==Path(k).name and k.startswith('Omega-') for k in wanted),'unsafe filename')
    dest.mkdir(mode=0o700)
    name='Omega-Encyclopedia-v8.8.8-10-Collection.zip'
    bundle=dest/name
    with bundle.open('xb') as o:
        for part in sorted(parts.glob('collection.part-*')):
            verify(part.is_file() and not part.is_symlink(),'nonregular file')
            with part.open('rb') as f:shutil.copyfileobj(f,o)
    def check(file):
        record=wanted[file.name]
        verify(file.stat().st_size==record['bytes'] and checksum(file)==record['sha256'],file.name)
        print(record['sha256'],file.name)
    check(bundle)
    with zipfile.ZipFile(bundle) as z:
        verify(len(z.infolist())==11 and set(z.namelist())==(set(wanted)-{name})|{'START-ICI.md'},'ZIP members')
        for key in sorted(set(wanted)-{name}):
            with z.open(key) as f,(dest/key).open('xb') as o:shutil.copyfileobj(f,o)
            check(dest/key)
        verify(z.testzip() is None,'CRC')
if __name__=='__main__':
    _,parts,manifest,sha,dst=sys.argv
    assemble(Path(parts),Path(manifest),sha,Path(dst))
