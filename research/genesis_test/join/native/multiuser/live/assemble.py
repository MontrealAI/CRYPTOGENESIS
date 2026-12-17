"""Reproduce the room and a separate operator kit from PR 200."""
import os, sys, shutil, hashlib, json, subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parent/'inherit'
os.environ['JOIN_REGISTRY']='1'
sys.path.insert(0,str(base))
sys.path[:0]=[str(base/'journey'),str(base/'survive')]
from compare import laboratory
from adapter import adapt
def edit(path,a,b):
    s=path.read_text()
    if s.count(a)!=1: raise ValueError(a)
    path.write_text(s.replace(a,b))
def kit(dest):
    laboratory(dest)
    adapt(dest)
    edit(dest/'lab.js',",'seat-f'",'')
    edit(dest/'lab.js',"await call(before,'start',tx)", """await call(before,'start',tx)
 if(tx.body.kind==='transfer'){
  const duplicate=await call(before,'retry',tx)
  need(duplicate.every(x=>x.accepted&&x.duplicate&&x.id===duplicate[0].id))
  window.retryVotes=duplicate.length
 }""")

    stream=(base/'survive/stream.py').read_text()
    stream=stream.replace("or 'native_compute' in data['genesis']", "or 'evolution_registry' not in data['genesis']")
    stream=stream.replace("self.ready = False\n\n    def summary", "self.ready = False\n        self.events = []\n\n    def summary")
    stream=stream.replace("            if tx['kind'] not in", """            p = tx['payload']
            terms = p.get('input',{})
            self.events.append(dict(txid=txid, block=advanced.tip, height=height,
                issued=when, proof=settlement, signed=sorted(block['certificate']),
                action=p.get('action',p.get('stage',tx['kind'])), who=tx['actor'],
                dest=p.get('to',p.get('account',terms.get('job',p.get('incoming','')))),
                fee=p.get('fee',0),amount=p.get('amount',terms.get('amount')),
                state=execution['state_root'],job=advanced.state.get('compute',{}).get('jobs',{}).get(WORK)))
            if tx['kind'] not in""")
    field=dest/'field.py'
    edit(field,"    self._fresh()\n    accounts=current.state", "    self.rows=rows\n    self._fresh()\n    accounts=current.state")
    with field.open('a') as f:
        f.write('\n'+(here/'operations.py').read_text().split('# Ordinary Jobs only.')[1].split('\n',1)[1])
        f.write('\n'+stream+'\n'+(here/'observer.py').read_text())
    shutil.copy(base/'survive/stream.js',dest)
    edit(dest/'stream.js',"   if((i+1)%16===0)state.heap.push([i+1,await w('heap_bytes')])","")
    edit(dest/'stream.js',"   for(const ref of refs)batch.push(await get(ref))","   batch.push(...await Promise.all(refs.map(get)))")
    # The timeline uses the exact manifest already authenticated by streamTo.
    edit(dest/'stream.js',"selected=null,progress}","selected=null,progress,onManifest}")
    edit(dest/'stream.js',"  return await w('finish_stream',n,prior)",
         "  const result=await w('finish_stream',n,prior)\n  onManifest?.(m)\n  return result")
    for name in ['phone.js','index.html']:
        shutil.copy(here/name,dest/('wallet.html' if name=='index.html' else name))
    edit(dest/'phone.js',r'/\/v\/([a-f0-9]{64})\/$/.exec(location.pathname)?.[1]',"location.hash.slice(1)")
    edit(dest/'phone.js',"fetch('session.json',","fetch('/session/'+scope,")
    edit(dest/'phone.js',"fetch('/chain.json',{credentials:'omit',redirect:'error',cache:'no-store'})).json()", "fetch('/session/'+scope,{credentials:'omit',redirect:'error',cache:'no-store'})).json()")
    edit(dest/'phone.js',"'/proof/#receipt/'+receipt.cid", "'/#receipt/'+scope+'/'+receipt.cid")
    edit(dest/'phone.js',"IPFS '+bytes","CID '+bytes")
    edit(dest/'phone.js',"Checking IPFS blocks","Checking proof blocks")
    edit(dest/'phone.js',"blocs IPFS","blocs de preuve")
    edit(dest/'phone.js',"WebSocket ↓","HTTPS ↓")
    edit(dest/'phone.js',"let fr=navigator.language.startsWith('fr')","let fr=new URLSearchParams(location.search).has('fr')")
    edit(dest/'wallet.html',"<header>", """<header><a id="back" href="/">Live</a>""")
    edit(dest/'phone.js',"'use strict'", """'use strict'
document.getElementById('back').href='/'+location.search+'#room/'+location.hash.slice(1)""")
    edit(dest/'phone.js'," allow(cfg.expiry>Date.now()", """ const lease=await jsonRead('/feed/'+scope)
 if(lease.closed!==false||!Number.isInteger(lease.online)||lease.online<3||lease.online>4||
    !Number.isSafeInteger(lease.beat)||Math.abs(Date.now()-lease.beat)>45000||
    !Number.isSafeInteger(lease.until)||lease.until<=Date.now()||
    !Array.isArray(lease.entries)||!lease.entries.length||lease.entries.length>=40){say('closed');return}
 cfg.expiry=lease.until
 allow(cfg.expiry>Date.now()""")
    edit(dest/'phone.js','Private trial · Session ends ','TEST · Refresh access by ')
    edit(dest/'phone.js','Essai privé · Fin de séance ','TEST · Renouveler l’accès avant ')
    network=dest/'network.js'
    network.write_text(network.read_text().split('const remoteRoom=')[0]+(here/'transport.js').read_text())
    for name in ['watch.js','watch.css','watch.html']:
        shutil.copy(here/name,dest/('index.html' if name=='watch.html' else name))
    from private import prepare
    prepare(dest)
def public(root,site,bind):
    output=site/'dist'
    if output.exists():shutil.rmtree(output)
    client=output/'client'
    client.mkdir(parents=True)
    for name in ['py','core.zip','port.py','field.py','strict.py','journal.js','worker.js','pq.js','runtime.js','network.js','peers.js','mesh.js','stream.js','wallet.html','phone.css','phone.js','watch.js','watch.css','index.html']:
        (shutil.copytree if name=='py' else shutil.copy)(root/name,client/name)
    (output/'server').mkdir()
    (output/'server/index.js').write_text((here/'relay.js').read_text().replace('__OWNER_HASH__',bind))
    (output/'.openai').mkdir()
    shutil.copy(site/'.openai/hosting.json',output/'.openai')
    sums={str(p.relative_to(output)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.rglob('*')) if p.is_file()}
    (site/'build.json').write_text(json.dumps(sums,sort_keys=True,indent=2)+'\n')
    print('Build',hashlib.sha256((site/'build.json').read_bytes()).hexdigest())
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    kit(root)
    if len(sys.argv)>2:public(root,Path(sys.argv[2]),sys.argv[3])
