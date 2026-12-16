"""Create a sibling web client, refusing any unreviewed upstream change."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
UI="""<details class="proofRoutes"><summary><span lang="en">Network paths</span><span lang="fr">Chemins réseau</span></summary>
<p lang="en">Your browser verifies receipts. Nodes can serve public proofs. Only admitted validators vote.</p>
<p lang="fr">Votre navigateur vérifie les reçus. Les nœuds peuvent fournir les preuves publiques. Seuls les validateurs admis votent.</p>
<label><input id="shareProofs" type="checkbox" disabled autocomplete="off">
<span lang="en">Share verified proofs while visible. Peers may see your network address.</span>
<span lang="fr">Partager les preuves vérifiées pendant la consultation. Les pairs pourraient voir votre adresse réseau.</span></label>
<p id="pathInfo"></p></details>"""
CSS="""
.proofRoutes{margin:1rem auto;padding:1rem;border:1px solid #90a6bb;border-radius:16px;font-size:.94rem;overflow-wrap:anywhere}
.proofRoutes summary{cursor:pointer;font-weight:650}
.proofRoutes input{width:1.25em;height:1.25em;vertical-align:middle}
html[lang=en] .proofRoutes [lang=fr],html[lang=fr] .proofRoutes [lang=en]{display:none}
#status{overflow-wrap:anywhere;white-space:normal}
"""


def hashes(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def build(source, dest):
    if hashes(source)!=json.loads((HERE.parent/'evidence/work-client.json').read_bytes()):
        raise ValueError('Incorrect participant build')
    shutil.copytree(source,dest)
    def edit(name,a,b,n=1):
        p=dest/name
        s=p.read_text()
        if s.count(a)!=n:
            raise ValueError((name,a,s.count(a)))
        p.write_text(s.replace(a,b))

    shutil.copy(HERE/'discovery.js',dest)
    for name in ('watch.css','phone.css'):
        with (dest/name).open('a') as f:
            f.write(CSS)
    for name in ('index.html','wallet.html'):
        edit(name,'</main>',UI+'</main>')
        edit(name,'<script src="room.js">','<script src="discovery.js"></script><script src="room.js">')
    edit('index.html','<script src="mesh.js">','<script src="peers.js"></script><script src="mesh.js">')
    # Only the anonymous signal topic, no native round or intent traffic.
    bus=(HERE.parents[3]/'web/network.js').read_text().split('class Bus{')[1].split('async function pinHistory')[0]
    bus=bus.replace('const count=directPeer?.forward(key,data)||0','const count=0')
    with (dest/'network.js').open('a') as f:
        f.write('\nclass Bus{'+bus)
    edit('peers.js',"if(m.kind!=='block'&&m.kind!=='native')return","if(m.kind!=='block')return")
    edit('peers.js',"if(!['round','intent'].includes(key))return 0","return 0")
    for name,n in [('network.js',2),('stream.js',1),('room.js',1),('phone.js',3),('watch.js',1)]:
        edit(name,'await fetch(','await routes.routeFetch(',n)
    edit("stream.js","endpoint(base)+'/ipfs/'","'/ipfs/'")
    edit("network.js","if(health(data,Date.now())!=='ready')throw Error('Paused')","if(health(data,Date.now())!=='ready'){config.expiry=0;throw Error('Paused')}")
    mesh=dest/'mesh.js'
    s=mesh.read_text()
    a=s.index("   if(typeof directPeer")
    b=s.index(" const root=JSON.parse",a)
    mesh.write_text(s[:a]+"""   if(memo.has(cid))return memo.get(cid)
   const text=await routes.proof(cid)
   bytes+=enc.encode(text).length
   if(memo.size>=96)memo.delete(memo.keys().next().value)
   memo.set(cid,text)
   return text
 }
"""+s[b:])
    edit('mesh.js','const root=JSON.parse(await get(cid))','const root=manifestOf(await get(cid))')
    p='phone.js'
    edit(p,'async function boot(){','async function boot(){\n await routes.init()')
    edit(p,"enablePeers(cfg,'observer')","allow(cfg.purpose==='continuous-test'&&!cfg.direct)")
    edit(p,"location.origin+'/#receipt/'","location.origin+'/?net='+networkPin+'#receipt/'")
    edit(p,"pending?.queued?t('pending')","pending?.id?(pending.queued?t('pending'):tr('Unconfirmed','Sans confirmation'))",2)
    edit(p,"value===undefined?'readonly':'readwrite')","value===undefined?'readonly':'readwrite',{durability:'strict'})")
    edit(p,"allow(health(f,Date.now())==='ready')","if(health(f,Date.now())!=='ready'){cfg.expiry=0;throw Error('Paused')}")
    edit(p,"const next=await worker('sync_current',await read(cid),cfg.pins,prior,bundle)","""const m=manifestOf(await routes.proof(cid))
  await routes.checkRoot(m)
  const next=await worker('sync_current',await read(cid),cfg.pins,prior,bundle)""")
    edit(p,'root=cid;view=next','root=cid;view=next;await routes.verified(cid,m)')
    edit(p,"  showProof({...checked,cid},true)","  await routes.verified(cid,manifestOf(await routes.proof(cid)))\n  showProof({...checked,cid},true)")
    edit(p,"if(pending.lookupOnly||pending.sent){","""if(pending.sent&&!pending.lookupOnly&&!grant&&item?.body?.kind==='transfer'&&!pending.queued){
   // An explicit Resume first reconciles native history under the wallet lock.
   // Only the original signed bytes, same ID and unused nonce may be offered.
   await sync()
   if(!pending)return
   allow(pending.id===id&&item.body.nonce===view.nonce&&item.body.chain_id===cfg.pins.chain&&
     item.body.actor===view.address&&await shaHex(enc.encode(canon(item)))===id)
  }else if(pending.lookupOnly||pending.sent){""")
    w='watch.js'
    edit(w,"const base=location.origin+t('?en','?fr')","const base=location.origin+t('?en','?fr')+'&net='+networkPin")
    edit(w,"location.origin+t('?fr','?en')+location.hash","location.origin+t('?fr','?en')+'&net='+networkPin+location.hash")
    edit(w,"t('?en','?fr')+'#'+STANDING","t('?en','?fr')+'&net='+networkPin+'#'+STANDING")
    edit(w,"'Join with a wallet','Participer avec un portefeuille'","'Join TESTnet','Rejoindre le réseau TEST'")
    edit(w,"t('Connected','Connecté')","lease.pending?t('Pending','En attente'):t('Ready · waiting for transactions','Prêt · en attente de transactions')")
    edit(w," current=route(location.hash)"," await routes.init()\n current=route(location.hash)")
    edit(w,'  const roots=await Promise.all(m.seals.map','  await routes.checkRoot(m,!live)\n  const roots=await Promise.all(m.seals.map')
    edit(w,'  if(tx)show(selected)','  await routes.verified(root,m)\n  if(tx)show(selected)')
    edit(w,"   if(hint)matchFeed(hint,latest.events,latest.roots,cfg.pins.chain)","""   if(hint)matchFeed(hint,latest.events,latest.roots,cfg.pins.chain)
   await routes.verified(root,latest.m)""")
    edit(w,'latest={roots,events}', 'latest={roots,events,m}')
    return hashes(dest)


if __name__=='__main__':
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
