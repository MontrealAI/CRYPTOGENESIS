"""Apply the wallet-only follow-up to a separately authenticated two-front build."""
from hashlib import sha256
import json
from pathlib import Path
import sys

BASE = '7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1'
WALLETS = {
    '26937318c4c8baa353b91e1fbfca87bbf0a044bab0cf9f931bd7275a32d48323',  # integration1
    '6b9fa307ba82fe57200e77ab7ee89b7562c758dcb1b8bba4820a74111ff2391b',  # two-front
}


def digest(data):
    return sha256(data).hexdigest()


def corrected(data):
    if digest(data) not in WALLETS:
        raise ValueError('Wrong wallet')
    code = data.decode()
    changes = [
        ("routes.routeFetch('/chain.json',", "routes.routeFetch('/session/'+routes.status().room,"),
        ("+'#receipt/'+scope+'/'", "+'#receipt/'+routes.status().room+'/'"),
        (" $('home').hidden=readonly", " $('check').disabled=busy&&(!renewing||!!waitingProof)\n $('home').hidden=readonly"),
        (" $('verify').disabled=busy||!view.activity.length",
         " $('verify').disabled=(busy&&(!renewing||!!waitingProof))||!view.activity.length"),
        ("""async function verify(p){
 if(!p||busy)return
 busy=true;draw();say('verifying')
 const reader=role()
 try{""",
         """// A renewal can overlap a real user tap. Retain one immutable public
// selection only. No wallet, signing, submission or retry operation is queued.
let renewing=false,waitingProof=null
async function verify(p){
 if(!p)return
 if(busy){
  if(renewing&&!waitingProof){
   waitingProof=Object.freeze({...p})
   say('verifying');draw()
  }
  return
 }
 busy=true;draw();say('verifying')
 let reader
 try{
  reader=role()"""),
        ("}catch{say('missing')}finally{reader.close();busy=false;draw()}",
         "}catch{say('missing')}finally{reader?.close();busy=false;draw()}"),
        ("""   busy=true
   try{await access(async()=>{await sync(false);if(pending&&writable())say('stuck')})}
   catch{pause();say('closed')}
   finally{busy=false;draw()}""",
         """   busy=true;renewing=true;pause();draw()
   try{await access(async()=>{await sync(false);if(pending&&writable())say('stuck')})}
   catch{pause();say('closed')}
   finally{
    const selected=waitingProof
    waitingProof=null;renewing=false;busy=false
    if(selected)await verify(selected)
    else draw()
   }"""),
        ("if(view&&!writable()&&!busy&&(", "if(view&&!writable()&&("),
        ("{pause();say('closed');draw()}", "{pause();if(!busy)say('closed');draw()}"),
    ]
    for before, after in changes:
        if code.count(before)!=1:
            raise ValueError('Unrecognized site '+before[:50])
        code = code.replace(before,after)
    return code.encode()


def build(src, out):
    data = (src/'FRONTS.json').read_bytes()
    if digest(data)!=BASE:
        raise ValueError('Wrong base')
    manifest = json.loads(data)
    out.mkdir(mode=0o700)
    for name, pin in manifest['files'].items():
        data = (src/name).read_bytes()
        if digest(data)!=pin:
            raise ValueError('Changed source '+name)
        if name=='web/phone.js':
            data=corrected(data)
            manifest['files'][name]=digest(data)
        dest=out/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
    manifest['receipt_parent']=BASE
    data=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
    (out/'FRONTS.json').write_bytes(data)
    print(digest(data))


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
