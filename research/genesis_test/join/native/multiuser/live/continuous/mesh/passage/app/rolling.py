"""Wallet catch-up while another browser extends the verified history."""
from hashlib import sha256
from pathlib import Path
import json
import shutil
import sys

def roll(base,target):
    p=base/'PASSAGE.json'
    sha=lambda f:sha256(f.read_bytes()).hexdigest()
    if sha(p)!='899fb42e1a740a412c0938d82744018b82825f7dda4cd760de44b6c22e8e4b9f':raise ValueError('Wrong base')
    info=json.loads(p.read_bytes())
    def files(folder):
        if any(f.is_symlink() for f in folder.rglob('*')):raise ValueError('Unexpected link')
        return {str(f.relative_to(folder)):sha(f) for f in folder.rglob('*') if f.is_file()}
    if files(base/'web')!=info['files']:raise ValueError('Unconfirmed bytes')
    target.mkdir(mode=0o700)
    web=target/'web'
    shutil.copytree(base/'web',web)
    def edit(name,a,b):
        f=web/name
        text=f.read_text()
        if text.count(a)!=1:raise ValueError(a)
        f.write_text(text.replace(a,b))
    edit('wallet.html','<small id="syncHelp"></small>', '''<small id="syncHelp"></small>
<p><a id="syncReceipt" target="_blank" rel="noreferrer noopener" hidden></a></p>''')
    w='phone.js'
    edit(w," const box=$('syncBox')",""" const box=$('syncBox')
 const grant=scan?.grant
 const early=$('syncReceipt')
 early.hidden=!grant||readonly
 if(grant&&!readonly){
  early.href='/?'+tr('en','fr')+'&net='+networkPin+'#receipt/'+scope+'/'+grant.cid+'/'+grant.txid
  early.textContent=tr('Check my original grant in another tab','Vérifier mon attribution initiale dans un autre onglet')
 }""")
    edit(w,"  if(pending?.grant&&view.known){","""  // Catch up to a moving tip with the same authenticated worker.
  // Keep the balance hidden and never sign while another block is pending.
  if(scan?.linked){
   for(;;){
    f=await refreshLease()
    allow(f.schema==='node-native-feed-2')
    const e=f.entries[0]
    if(e.cid===root){
     allow(e.height===view.height&&e.tip===view.tip&&
      canon(e.ids)===canon(scan.events.filter(x=>x.height===view.height).map(x=>x.txid)))
     const ns=cfg.pins.cid,b=await routes.boundary()
     allow(canon(await linkedStore.get('floors',ns))===canon(view.anchor))
     for(const a of [...f.constraints,{height:b.height,cid:b.root,legacy:true}]){
      allow(Number.isSafeInteger(a.height)&&a.height>0&&a.height<=view.height)
      const id=a.legacy?await migrateRoot(a.cid,a.height,scan):a.cid
      allow(await linkedStore.get('slots',[ns,a.height])===id)
     }
     break
    }
    allow(e.height>view.height)
    await scanWallet(f,e.cid,view.anchor)
   }
  }
  if(pending?.grant&&view.known){""")
    edit(w,"""  if(scan?.linked){
   f=await refreshLease()
   allow(f.schema==='node-native-feed-2'&&f.entries[0].cid===root&&
    f.entries[0].tip===view.tip&&f.entries[0].height===view.height&&
    canon(f.entries[0].ids)===canon(scan.events.filter(x=>x.height===view.height).map(x=>x.txid)))
  }
""","")
    edit(w,"  if(view&&!writable()&&!busy&&","  if(view&&!writable()&&")
    # Do not require a newly issued witness before showing an already verified receipt.
    edit(w,"function finishProgress(){syncPhase=null;$('syncBox').hidden=true}","""function finishProgress(){
 syncPhase=null
 $('syncBox').hidden=true
 $('syncReceipt').removeAttribute('href')
}""")
    info.update(files=files(web),previous=sha(p))
    record=target/'PASSAGE.json'
    record.write_text(json.dumps(info,sort_keys=True,indent=2)+'\n')
    print(sha(record))

if __name__=='__main__':roll(*map(Path,sys.argv[1:]))
