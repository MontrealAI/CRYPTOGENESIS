"""Reproducible overlay on the exact prequalified Passage inventory."""
from pathlib import Path
import hashlib,json,shutil,sys

HERE=Path(__file__).resolve().parent
BASE='d9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348'
def sha(b):
    return hashlib.sha256(b).hexdigest()

def build(src,dst):
    inv=(src.parent/'PASSAGE.json').read_bytes()
    if sha(inv)!=BASE:
        raise ValueError('Wrong wallet base')
    spec=json.loads(inv)
    dst.mkdir(mode=0o700)
    for name,pin in spec['files'].items():
        data=(src/name).read_bytes()
        if sha(data)!=pin:
            raise ValueError(name)
        path=dst/'web'/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    path=dst/'web/phone.js'
    js=path.read_text()
    def change(old,new):
        nonlocal js
        if js.count(old)!=1:
            raise ValueError('Base changed: '+old[:20])
        js=js.replace(old,new)
    change("pending=await store('pending')","""pending=await store('pending')
  if(pending?.id&&!pending.grant){
   say('start')
   await locatePending(pending.id)
  }""")
    change("await store('pending',null);pending=null;showProof(p);say('final')",
           "await finishPending(p)")
    change("Unconfirmed · Check this request. Do not send again.","Cannot verify yet · Payment pending. Do not send again.")
    change("Sans confirmation · Revérifiez cette demande. Ne renvoyez rien.","Vérification impossible · Paiement en attente. Ne renvoyez rien.")
    change("pending={item,id};","pending={item,id,chain:cfg.pins.chain,nonce:item.body.nonce};")
    # Only a deliberate retry may re-offer the exact persisted item.
    change("if(!pending.queued&&!pending.lookupOnly)await reserve();await resume()", """
   if(pending.lookupOnly||pending.queued){say('stuck');return}
   if(!pending.grant){
    const {id,item}=pending
    allow(writable()&&item?.body?.kind==='transfer'&&item.body.actor===view.address&&
      item.body.nonce===view.nonce&&item.body.chain_id===cfg.pins.chain&&
      await shaHex(enc.encode(canon(item)))===id)
    if(!confirm(tr('Still pending. Retry this exact signed payment?', 'Toujours en attente. Renvoyer ce même paiement signé ?')+'\\n'+id)){
     say('stuck');return
    }
   }
   await reserve();await resume()
  """)
    change("selected:pending?.id||null", "selected:pending?.id||(await store('lastPayment'))?.id||null")
    change("if(pending)say('stuck')\n else if(msg==='start')", """if(pending)say('stuck')
 else if(!receipt&&view){
  const old=await store('lastPayment')
  const verified=old?.chain===cfg.pins.chain&&view.activity.find(e=>e.id===old.id&&e.sender===view.address)
  if(verified){showProof(verified);say('final')}
  else if(msg==='start')say(view.known?'':source==='saved'?'absent':'ready')
 }
 else if(msg==='start')""")
    path.write_text(js+'\n'+(HERE/'recovery.js').read_text())
    spec['files']['phone.js']=sha(path.read_bytes())
    buf=(json.dumps(spec,sort_keys=True,indent=2)+'\n').encode()
    (dst/'PASSAGE.json').write_bytes(buf)
    return sha(buf)
if __name__=='__main__':
    print(build(*map(Path,sys.argv[1:])))
