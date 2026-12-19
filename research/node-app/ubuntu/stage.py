"""Add the existing static TEST verifier to a freshly built desktop directory."""
from pathlib import Path
from hashlib import sha256
import json
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from build import assemble

site,kit=map(Path,sys.argv[1:])
inventory=(site/'STATIC.json').read_bytes()
if sha256(inventory).hexdigest()!='f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470':
    raise ValueError('Unexpected client')
assets={}
(kit/'native/py').mkdir(parents=True)
for name,digest in json.loads(inventory)['files'].items():
    if not name.startswith('py/') and name not in (
            'worker.js','pq.js','journal.js','field.py','core.zip','port.py','strict.py'):
        continue
    data=(site/'site'/name).read_bytes()
    if sha256(data).hexdigest()!=digest:
        raise ValueError(name)
    if name=='worker.js':
        # Only historical replay. No wallet operations or transferable secrets.
        data=data.split(b'let failed=false')[0]+b"""
let failed=false
onmessage=async ({data})=>{
  try{
    if(failed||!['linked_begin','linked_tip','linked_step','linked_end'].includes(data[0])||
       (data[0]==='linked_begin' && data[3]!==false))throw Error('Read only')
    const py=await ready
    py.globals.set('request',JSON.stringify(data))
    const result=py.runPython('json.dumps(dispatch(*json.loads(request)))')
    postMessage({result:JSON.parse(result)})
  }catch(e){failed=true;postMessage({error:String(e)})}
}
"""
    (kit/'native'/name).write_bytes(data)
    assets[name]=sha256(data).hexdigest()
(kit/'native.json').write_text(json.dumps(assets,sort_keys=True))
(kit/'index.html').write_bytes(assemble(desktop=True,native=True))
