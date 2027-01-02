"""Build a reproducible, offline TEST-only folder archive from the pinned public #462 tree."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_STORED
import hashlib,json,sys
if not __debug__:raise RuntimeError('Assertions required')
home=Path(__file__).resolve().parent
parent=home.parent/'successor'
def digest(x):return hashlib.sha256(x).hexdigest()
def build(path):
 names=['binding.py','basis.py','terms.py','rehearse.py','book.json','potential.py','enumerate_book.py']
 files={f'native/{n}':(parent/'native'/n).read_bytes() for n in names}
 for f in ['economics/menu.json','constitution/changes.json','main/pins.json']:
  files['base/'+f]=(parent/'base'/f).read_bytes()
 for file,sha in json.loads(files['base/main/pins.json'])['blobs'].items():
  b=(parent/'base/main'/file).read_bytes()
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==sha
  files['base/main/'+file]=b
 files['gate.py']=(parent/'finance/gate.py').read_bytes()
 pin={n:digest(b) for n,b in sorted(files.items())}
 assert pin==json.loads((home/'inherited.json').read_text())
 for n in ['build.py','inherited.json','engine.py','run.py','observer.py','assurance.py','README.md']:
  files[n]=(home/n).read_bytes()
 files['MANIFEST.json']=json.dumps({k:digest(v) for k,v in sorted(files.items())},indent=2).encode()+b'\n'
 with ZipFile(path,'x') as z:
  for n,b in sorted(files.items()):
   a=ZipInfo(n,(2027,1,1,0,0,0));a.external_attr=0o100644<<16;a.create_system=3
   z.writestr(a,b,compress_type=ZIP_STORED)
 print(digest(path.read_bytes()),digest(files['MANIFEST.json']))
if __name__=='__main__':build(Path(sys.argv[1]))
