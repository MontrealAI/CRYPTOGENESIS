"""Produce a portable static historical reader. No roster, signing or session APIs."""
from pathlib import Path
import json,hashlib,shutil,tempfile,sys
from compose import build,here
from reconcile import reconstruct


def prepare(folder,target,builder=build):
    run,doc,n=reconstruct(folder)
    pins=json.loads((folder/'anchor.json').read_bytes())
    catalog=[]
    for row in run['blocks']:
        i=row['height']-1
        tx=doc['seals'][i]['native_block']['body']['transactions'][0]['body']
        if tx['kind']=='transfer' or (tx['kind']=='compute' and tx['payload']['action'].startswith('job_')):
            catalog.append(dict(h=i+1,cid=row['cid'],id=row['ids'][0]))
    height=run['blocks'][-1]['height']
    assert height==27 and n==109, 'Incomplete trial. Keep the prefix offline.'
    shutil.copytree(here/'public',target)
    (target/'catalog.js').write_text('const chain='+json.dumps(dict(height=height,pins=pins,receipts=catalog))+'\n')
    blocks=target/'ipfs'
    blocks.mkdir()
    for row in run['blocks']:
        m=json.loads((folder/'blocks'/row['cid']).read_text())
        for name in [row['cid'],m['profile'],*m['seals'],*m['checkpoints'],*m['receipts']]:
            if not (blocks/name).exists():
                shutil.copy(folder/'blocks'/name,blocks)
    assert len(list(blocks.iterdir()))==n
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)
        built=builder(src)
        used=json.loads((folder/'build.json').read_bytes())
        assert built==used, 'Different installed kit'
        for name in ['strict.py','core.zip','pq.js','runtime.js','stream.js','mesh.js']:
            shutil.copy(src/name,target)
        shutil.copytree(src/'py',target/'py')
        network=(src/'network.js').read_text().split('const remoteRoom=')[0]
        (target/'network.js').write_text(network)
        port=(src/'port.py').read_text().split('def refuse_cases(')[0]
        port=port[:port.index('    def generate(')] + port[port.index('    def check_public('):]
        port=port[:port.index('        name, key = material.decode()')] + """        raise ValueError('Signing unavailable')
""" + port[port.index('if sys.platform == "emscripten":'):]
        (target/'port.py').write_text(port)
        field=(src/'field.py').read_text()
        helpers=field[field.index('ORDINARY = {'):field.index('def dispatch(op,*args):',field.index('ORDINARY = {'))]
        helpers=helpers.replace('participant_dispatch = dispatch','')
        reader=field[field.index('from collections import deque'):field.index('operator_dispatch = dispatch')]
        reader=reader.replace('class Stream(Reader):','class Stream:').replace('self.keys = fresh() if live else None',"""if live:
            raise ValueError('Historical reads only')
        self.keys = None""").replace("visitor_id(policy(self.keys)) if live else 'sponsor'","'sponsor'")
        (target/'field.py').write_text(helpers+reader+'''
actor=None
def dispatch(op,*args):
    global actor
    if op=='begin_stream' and actor is None:
        actor=Stream(*args)
        return True
    if op=='feed':
        return actor.feed(*args)
    if op=='finish_stream':
        return actor.finish_stream(*args)
    raise ValueError('Read only')
''')
        worker=(src/'worker.js').read_text()
        header=worker.split('let failed=')[0].replace(",'journal.js'",'')
        (target/'worker.js').write_text(header+'''
let stopped=false
onmessage=async ({data})=>{
 try{
  if(stopped)throw Error('Stopped')
  const py=await ready
  if(data[0]==='heap_bytes'){postMessage({result:py._module.HEAPU8.byteLength});return}
  py.globals.set('request',JSON.stringify(data))
  postMessage({result:JSON.parse(py.runPython('json.dumps(dispatch(*json.loads(request)))'))})
 }catch(e){stopped=true;postMessage({error:String(e)})}
}
''')
    files={f.relative_to(target).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
           for f in sorted(target.rglob('*')) if f.is_file()}
    (target/'SHA256SUMS').write_text(''.join(v+'  '+k+'\n' for k,v in files.items()))
    print(len(files),hashlib.sha256((target/'SHA256SUMS').read_bytes()).hexdigest())


if __name__=='__main__':
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
