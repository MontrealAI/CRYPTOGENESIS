"""Derive a distinct private integration tree. No network, operator or signing input."""
from pathlib import Path
from hashlib import sha256
import json
import shutil
import sys

HERE = Path(__file__).resolve().parent
BASE = 'f802c41a321f5cd5aae8837ebf0e62ada9e67e9805ea4e07c44cbf2feab004a5'


def digest(data):
    return sha256(data).hexdigest()


def inventory(root):
    paths = list(root.rglob('*'))
    if root.is_symlink() or any(p.is_symlink() or not (p.is_dir() or p.is_file()) for p in paths):
        raise ValueError('Unexpected file type')
    files = {str(p.relative_to(root)): digest(p.read_bytes()) for p in paths if p.is_file()}
    return (json.dumps(files, sort_keys=True, indent=2)+'\n').encode()


def build(source, target):
    if digest(inventory(source)) != BASE:
        raise ValueError('Expected the verified #200 c5c8ea9 browser tree')
    shutil.copytree(source, target)

    def change(file, a, b):
        path = target / file
        s = path.read_text()
        if s.count(a) != 1:
            raise ValueError((file, a))
        path.write_text(s.replace(a, b))

    def phone(a, b):
        change('phone.js', a, b)

    phone(" say('start');await sync();if(view.known||pending)return",
          " if(view.known||pending)return\n await reserve();if(view.known||pending)return")
    phone(" say('start');await sync()\n if(pending||nonce", " await reserve()\n if(pending||nonce")
    phone("say('start');await sync();if(pending)await resume();else if(msg==='start')",
          """say('start');await sync()
 if(pending){
  if(!pending.lookupOnly&&!pending.queued)await reserve()
  if(pending)await resume()
 }else if(msg==='start')""")
    phone("  pending.sent=true;await store('pending',pending)", """  allow(turn&&turnRoot===root)
  pending.sent=true;await store('pending',pending)""")
    phone(" finally{busy=false;draw()}\n}\nasync function open",
          " finally{await releaseTurn();busy=false;draw()}\n}\nasync function open")
    phone("boot().catch(", (HERE/'turn.js').read_text()+"\nboot().catch(")
    change('network.js', "headers:{'Content-Type':'application/json'}",
           "headers:{'Content-Type':'application/json','X-TEST-Turn':turn}")
    change('discovery.js', "  ok(res.ok,'Unavailable')", """  if(res.status===429&&options.method==='POST'&&url.endsWith('/turn/'+room)){
   await res.body?.cancel()
   return null
  }
  ok(res.ok,'Unavailable')""")
    change('discovery.js', "  ok(path==='/submit/'+room&&options.method",
        """  if(path==='/turn/'+room&&options.method==='POST'){
   ok(gateway&&d.gateways.includes(gateway))
   const data=await request(gateway+path,512,8000,options)
   return data===null?new Response(null,{status:429}):new Response(data)
  }
  ok(path==='/submit/'+room&&options.method""")
    # A dead first source must not impose one timeout per proof. Keep signed order
    # as a fallback, and retry after a short cooldown. No effect on verification.
    change('discovery.js',' let active=0', ' const cooling=new Map()\n let active=0')
    change('discovery.js','   for(const base of sources){',"""   const now=Date.now()
   for(const [key,t] of cooling)if(t<=now)cooling.delete(key)
   const order=[...sources].sort((a,b)=>Number(cooling.has(a))-Number(cooling.has(b)))
   for(const base of order){""")
    change('discovery.js',"     lastProof=base.startsWith", "     cooling.delete(base)\n     lastProof=base.startsWith")
    change('discovery.js',"    }catch{}\n   }\n   throw Error('Proof unavailable')",
        """    }catch{
     if(cooling.size>=12)cooling.delete(cooling.keys().next().value)
     cooling.set(base,Date.now()+30000)
    }
   }
   throw Error('Proof unavailable')""")
    change('watch.js',"  try{\n   const f=await jsonRead('/feed/'+room)",
           "  let reading=true\n  try{\n   const f=await jsonRead('/feed/'+room)\n   reading=false")
    change('watch.js','   release();waiting=true;lease=null;disable();',
           """   if(!reading||!latest||!verifiedTip||state?.height!==latest.roots.length)release()
   renewed=null;waiting=true;lease=null;disable();""")
    change('watch.js',"heading:['Shared timeline','Fil partagé']","heading:['Live blocks','Blocs en direct']")
    change('watch.js',"t('Ready · waiting for transactions','Prêt · en attente de transactions')",
           "t('Connected · quiet network','Connecté · réseau calme')")
    change('watch.js',"text('tag',cfg.purpose==='pilot'?t('TEST · PREFLIGHT','TEST · ESSAI'):t('TEST · ROOM','TEST · SALLE'))",
           "text('tag',t('TEST · Certified history','TEST · Historique certifié'))")
    # The pinned trust descriptor remains necessary. The *live* directory is
    # unnecessary for an exported proof that includes every independently checked CID.
    change('watch.js', 'x.room===STANDING&&hashID(x.tx)',
           'hashID(x.room)&&x.room===routes.status().room&&hashID(x.tx)')
    change('watch.js', "text('latest',t('Unable to verify','Vérification impossible'));text('info',invalid)",
           """text('latest',t('Network unavailable','Réseau indisponible'))
 text('info',routes.status().room?t('You can still verify a saved receipt on this device.',
 'Vous pouvez encore vérifier un reçu enregistré sur cet appareil.'):invalid)""")
    change('watch.js', "text('result',t('Verified locally','Vérifié localement')",
           "text('result',t('Verified locally · historical only','Vérifié localement · historique seulement')")
    change('watch.css', 'dialog{max-width:', 'dialog{overflow-wrap:anywhere;max-width:')
    change('watch.css', 'input{display:block;', 'input{font-size:16px;display:block;')
    change('phone.css', '#f5f5ef','#f6f7fb')
    change('phone.css', '#162f2b','#17182a')
    change('phone.css', '#356759','#49378b')
    change('phone.css', '#12382e','#19163d')
    change('phone.css', 'background:#164c3e;color:white;border-color:#164c3e',
           'background:#4937b1;color:white;border-color:#4937b1')
    change('wallet.html','#f5f5ef','#f6f7fb')
    change('phone.css', '#c7e2ce','#dbd8fb')
    change('phone.css', '#efda94','#9df1df')
    change('phone.css', 'body{margin:0;', 'body{margin:0;overflow-wrap:anywhere;')
    change('phone.css','button{touch-action:manipulation}',
           'button{touch-action:manipulation}:focus-visible{outline:3px solid #5384ff;outline-offset:4px}header a{color:#4937b1}')
    return inventory(target)


if __name__ == '__main__':
    sys.stdout.buffer.write(build(*map(Path, sys.argv[1:])))
