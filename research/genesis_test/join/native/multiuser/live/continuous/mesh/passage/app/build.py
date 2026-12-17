"""Deterministically extend the verified two-front client. No network, signer or service."""
from hashlib import sha256
from pathlib import Path
import json
import shutil
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from patch_watch import patch

pin='7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1'
def digest(p):return sha256(p.read_bytes()).hexdigest()
def inventory(p):
    if any(f.is_symlink() for f in p.rglob('*')):raise ValueError('Link in client')
    return {str(f.relative_to(p)):digest(f) for f in p.rglob('*') if f.is_file()}

def build(src,out):
    f=src/'FRONTS.json'
    if digest(f)!=pin or inventory(src)!={**json.loads(f.read_bytes())['files'],'FRONTS.json':pin}:
        raise ValueError('Wrong FRONTS')
    out.mkdir(mode=0o700)
    web=out/'web'
    shutil.copytree(src/'web',web)
    def edit(file,a,b):
        p=web/file
        s=p.read_text()
        if s.count(a)!=1: raise ValueError('Changed base '+a[:60])
        p.write_text(s.replace(a,b))
    def add(file,source):
        p=web/file
        p.write_text(p.read_text()+'\n'+(HERE/source).read_text())
    add('stream.js','passage.js')
    add('field.py','linked.py')
    edit('worker.js',"'wallet_history','wallet_view'","'linked_begin','linked_tip','linked_step','linked_end','wallet_history','wallet_view'")
    edit('room.js','n>0&&n<=512','Number.isSafeInteger(n)&&n>0')
    d='discovery.js'
    edit(d,'integer(d.height)&&d.height<=512&&cid(d.root)','integer(d.height)&&cid(d.root)')
    edit(d,'Array.isArray(f.entries)&&f.entries.length<=512&&', 'Array.isArray(f.entries)&&f.entries.length>0&&')
    edit(d,'     ok(Array.isArray(f.entries)',"""     if(f.schema==='node-native-feed-2'){
      const e=f.entries[0]
      ok(canon(f).length<=16384&&Array.isArray(f.entries)&&f.entries.length===1&&
       integer(e.height)&&e.height>=d.height&&e.chain===d.chain&&cid(e.cid)&&
       typeof e.tip==='string'&&e.tip.length<=512&&
       [e.ids,e.requests].every(list=>Array.isArray(list)&&list.length<=64&&list.every(hashID)))
      delete f.constraints
      return {base,f}
     }
     ok(Array.isArray(f.entries)""")
    edit(d,".sort((a,b)=>b.f.entries.length-a.f.entries.length||",
            ".sort((a,b)=>b.f.entries.at(-1).height-a.f.entries.at(-1).height||")
    edit(d,"   for(const other of valid)ok(other.f.entries.every", """   if(f.schema==='node-native-feed-2'){
    const head=f.entries[0]
    f.constraints=[]
    for(const other of valid.slice(1)){
     const e=other.f.entries.at(-1)
     ok(other.f.schema===f.schema&&(e.height!==head.height||e.cid===head.cid),'Conflicting tips')
     f.constraints.push({height:e.height,tip:e.tip,cid:e.cid})
    }
   }else for(const other of valid)ok(!other.f.schema&&other.f.entries.every""")
    edit(d,' return {init,routeFetch,proof,verified,checkRoot,authorizeFront,',
         ' return {init,routeFetch,proof,verified,checkRoot,authorizeFront,boundary:async()=>{const d=await current();return {height:d.height,root:d.root}},')
    patch(web)
    w='phone.js'
    edit(w,"routes.routeFetch('/chain.json',","routes.routeFetch('/session/'+routes.status().room,")
    edit(w,"+'#receipt/'+scope+'/'","+'#receipt/'+routes.status().room+'/'")
    edit(w,"   busy=true\n   try{await access(", "   busy=true;draw()\n   try{await access(")
    edit(w," $('home').hidden=readonly", " $('check').disabled=busy\n $('home').hidden=readonly")
    edit(w,'async function scanWallet(f,cid,prior){',"""async function scanWallet(f,cid,prior){
 if(f?.schema==='node-native-feed-2'||(!f&&prior?.linked)){
  if(!worker||!scan?.linked)await startReader()
  try{
   const next=await passage(worker,scan,cfg,cid,{feed:f,live:true,prior:prior&&!prior.linked?
    {...prior,legacy:true}:prior,selected:pending?.id||null,progress:syncProgress})
   const activity=next.mine.slice()
   const found=next.chosen
   if(found&&ordinary(found)&&[found.who,found.dest].includes(next.address)&&!activity.includes(found))activity.push(found)
   next.activity=activity.map(e=>({...paymentRow(e,[]),cid:e.cid}))
   delete next.events;delete next.mine
   await store('anchor',next.anchor)
   root=cid;view=next;bytes=scan.bytes
   return
  }finally{finishProgress()}
 }
 allow(!prior?.linked&&!scan?.linked)""")
    edit(w,'async function sync(requireCurrent=true){\n pause()',"""async function sync(requireCurrent=true){
 pause()
 if(view)draw()""")
    edit(w,"  if(health(f,Date.now())==='ready'){", """  if(scan?.linked){
   f=await refreshLease()
   allow(f.schema==='node-native-feed-2'&&f.entries[0].cid===root&&
    f.entries[0].tip===view.tip&&f.entries[0].height===view.height&&
    canon(f.entries[0].ids)===canon(scan.events.filter(x=>x.height===view.height).map(x=>x.txid)))
  }
  if(health(f,Date.now())==='ready'){""")
    edit(w,'  const cid=p.cid||root,raw=await routes.proof(cid),m=manifestOf(raw)',"""  const cid=p.cid||root,raw=await routes.proof(cid)
  if(JSON.parse(raw).schema==='node-native-chunk-1'){
   const r=await passage(reader,cursor(),cfg,cid,{selected:p.id,progress:syncProgress})
   const e=r.chosen
   allow(e&&ordinary(e)&&(!p.settlement||p.settlement===e.proof))
   showProof({...paymentRow(e,[]),cid:e.cid},true);say('checked');return
  }
  const m=manifestOf(raw)""")
    edit(w,'finally{reader.close();busy=false;draw()}', 'finally{finishProgress();reader.close();busy=false;draw()}')
    edit(w," $('choice').hidden=readonly||!!view||!db"," $('choice').hidden=readonly||!!view||!db||!!syncPhase")
    edit(w,"let scan=null, leaseUntil=0","""let scan=null, leaseUntil=0, syncPhase=null
function syncProgress(h,n,phase){
 syncPhase={h,n,phase}
 const box=$('syncBox')
 box.hidden=false
 $('choice').hidden=true
 $('syncLabel').textContent=(phase==='locating'?tr('Finding proofs','Recherche des preuves'):
  tr('Verifying blocks','Vérification des blocs'))+' · '+h+' / '+n
 $('syncMeter').max=n;$('syncMeter').value=h
 $('syncHelp').textContent=tr('You can leave and come back. Saved proofs will be checked again.',
  'Vous pouvez quitter et revenir. Les preuves enregistrées seront revérifiées.')
}
function finishProgress(){syncPhase=null;$('syncBox').hidden=true}""")
    edit(w," say(msg)\n if(receipt)"," say(msg)\n if(syncPhase)syncProgress(syncPhase.h,syncPhase.n,syncPhase.phase)\n if(receipt)")
    edit('wallet.html','<p role="status"','''<section id="syncBox" hidden><strong id="syncLabel"></strong>
<progress id="syncMeter" value="0" max="1"></progress><small id="syncHelp"></small></section>
<p role="status"''')
    css=web/'phone.css'
    css.write_text(css.read_text()+'\n#syncBox{padding:1.2rem 0}#syncMeter{display:block;width:100%;height:.8rem;margin:.7rem 0;accent-color:#14705d}#syncHelp{display:block;line-height:1.5}\n')
    record=dict(schema='sovereign-browser-linked-test-1',fronts=pin,files=inventory(web))
    p=out/'PASSAGE.json'
    p.write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
    print(digest(p))

if __name__=='__main__':build(*map(Path,sys.argv[1:]))
