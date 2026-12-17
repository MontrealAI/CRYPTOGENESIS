const FIRST_ROOT='bafkreiehgo6pnpdehh6ygrkctnl7lalsj25ma7edfz7oyfkvz575wprw5m'
const FIRST_TX='03135990bc2c834c13bda42d98fee99dd15423ece89cd63c39537e30b975cc30'
const retired=t('Read-only','Lecture seule')
async function launch(){
 current=route(location.hash)
 const {room,tx}=current
 const original=room===STANDING,home=original&&!tx
 el('pilot').hidden=!home
 el('join').hidden=true
 if(home)el('watch').setAttribute('aria-current','page')
 text('watch',t('Block 1','Bloc 1'))
 text('tag',room===PILOT?t('TEST · PREFLIGHT','TEST · ESSAI'):t('TEST · ARCHIVE','TEST · ARCHIVES'))
 text('heading',t('Certified history','Historique certifié'))
 text('info',original?t('This TEST chain ended at block 1. You can verify and save its receipt. Wallets and balances have not moved. No new payments or Jobs are available.',
   'Cette chaîne TEST s’est arrêtée au bloc 1. Vous pouvez vérifier et enregistrer son reçu. Aucun portefeuille ni solde n’a été transféré. Les paiements et mandats sont fermés.'):room===PILOT?archiveNotice:originNotice)
 if(original&&tx)requireStream(current.root===FIRST_ROOT&&tx===FIRST_TX,'Wrong original receipt')
 const response=await fetch('/session/'+room,{cache:'no-store',credentials:'omit',redirect:'error',signal:AbortSignal.timeout(15000)})
 requireStream(response.ok,'Unavailable')
 session=await response.text()
 const cfg=await validateSession(session,room)
 cfg.providers=[location.origin]
 const root=current.root||(original?FIRST_ROOT:room===PILOT?PILOT_ROOT:(await jsonRead('/feed/'+room)).entries.at(-1).cid)
 const state=cursor(),seen=new Set()
 const raw=await blockText(location.origin,root,state),m=manifestOf(raw)
 const roots=await Promise.all(m.seals.map((_,i)=>rawCID(enc.encode(canon(prefixAt(m,i+1))))))
 requireStream(roots[0]===cfg.pins.cid&&roots.at(-1)===root,'Wrong anchor')
 const w=role()
 window.addEventListener('pagehide',()=>w.close(),{once:true})
 try{
  await streamTo(w,state,cfg,root,{readBlock:ref=>ref===root?raw:blockText(location.origin,ref,state),
   progress:(h,n)=>status(t('Checking block ','Vérification du bloc ')+h+' / '+n)})
  const events=await w('events'),last=events.at(-1),selected=tx?events.find(e=>e.txid===tx):last
  requireStream(selected,'Missing receipt')
  if(original)requireStream(events.length===1&&selected.txid===FIRST_TX&&selected.height===1,'Wrong history')
  renderRows({events,last,selected,tx,room,roots,seen,cfg,root})
  status(retired)
 }finally{w.close()}
}
init()
launch().catch(()=>{
 status(retired);text('latest',t('Unable to verify','Vérification impossible'));text('info',invalid)
 line(el('info'),'button',retry).onclick=()=>location.reload()
})
