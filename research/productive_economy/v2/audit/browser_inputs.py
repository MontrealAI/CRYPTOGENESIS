import hashlib,zlib,base64,json,sys,io,zipfile
from contextlib import contextmanager
from pathlib import Path
R=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
b64=lambda b:base64.b64encode(b).decode('ascii')
ARCHIVE_SHA='8cd20b08843f7cb860387dc6d88e6ebb0c00e59cf84277520c4e6dc305560fde'
@contextmanager
def recorded_trial(root=R):
 """Read a local trial or its pinned public archive, without extracting any files."""
 path=root/'native/run'
 if path.is_dir():
  yield path
  return
 raw=(root/'native/Native-TEST-56.zip').read_bytes()
 if sha(raw)!=ARCHIVE_SHA:
  raise ValueError('wrong 56-block archive')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  yield zipfile.Path(z,at='run/')

def generate(name,trial=None):
 if trial is None:
  with recorded_trial() as source:
   return generate(name,source)
 terms=(R/'work/terms.json').read_bytes()
 assert sha(terms)=='e618d299873bc49416ca7c64f1efcc4e26ff135f98cea98996729fa72faff176'
 meta=json.loads(terms)['batches'][name]
 rows=[];streams={}
 for f,m in sorted(meta.items()):
  raw=(R/'work/inputs'/name/f).read_bytes()
  assert len(raw)==m['bytes'] and sha(raw)==m['sha256']
  b=zlib.compress(raw,9);streams[f]=b64(b)
  rows.append(dict(name=f,sha256=m['sha256'],bytes=len(raw),len=len(b),zsha=sha(b)))
 packet=(trial/name/'repair.bin').read_bytes()
 return [dict(sha=sha(packet),list=rows),streams,b64(packet)]
if __name__=='__main__':print(json.dumps({n:generate(n) for n in sys.argv[1] or 'ABC'}))
