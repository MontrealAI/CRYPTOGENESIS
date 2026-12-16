'use strict'
const el=id=>document.getElementById(id)
const fr=new URLSearchParams(location.search).has('fr')||(!location.search&&navigator.language.startsWith('fr'))
const t=(a,b)=>fr?b:a
const text=(k,s)=>el(k).textContent=s
const base=location.origin+t('?en','?fr')
const link=(room,cid,id)=>base+'#receipt/'+room+'/'+cid+'/'+id
const pilotLink=base+'#room/'+PILOT
const actions={
 admit_capability:['Storage expanded','Stockage augmenté'],transfer:['Payment','Paiement'],sponsor_account:['Grant','Attribution'],compute:['Compute activated','Calcul activé'],
 commerce:['Commerce activated','Commerce activé'],replace_validator:['Validator replaced','Validateur remplacé'],
 job_commission:['Job funded','Mandat financé'],job_submit:['Work submitted','Travail remis'],job_review:['Review recorded','Évaluation enregistrée'],
 job_accept:['Work accepted','Travail accepté'],job_settle:['Job settled','Mandat réglé'],
 job_cancel:['Cancelled','Annulé'],job_refund:['Refund','Remboursement'],job_dispute:['Dispute','Contestation']
}
function line(parent,kind,s){const n=document.createElement(kind);n.textContent=s;parent.append(n);return n}
const title=e=>(Object.hasOwn(actions,e.action)?t(...actions[e.action]):e.action)+(e.amount!=null?' · '+e.amount+' TEST':'')
const short=x=>x.length>17?x.slice(0,9)+'…'+x.slice(-5):x
const when=ms=>new Date(ms).toLocaleString(fr?'fr-CA':'en-CA',{dateStyle:'medium',timeStyle:'medium'})
const detail=e=>(e.who==='governance'?t('Governance','Gouvernance'):short(e.who))+(e.dest?' → '+short(e.dest):'')+t(' · Fee ',' · Frais ')+e.fee+' TEST'
function status(s,ok=false){text('status',s);el('status').classList.toggle('good',ok)}
const paused=t('Finality paused','Finalité suspendue')
const loading=t('Checking proofs','Vérification des preuves')
const verified=t('Finalized','Finalisé')
const retry=t('Check again','Revérifier')
const invalid=t('Verification failed. Check the link or the proof file.','Échec de la vérification. Vérifiez le lien ou le fichier de preuve.')
const liveNotice=t('TEST has no monetary value. Four validators share one host. Only certified changes appear here.','TEST sans valeur monétaire. Quatre validateurs partagent le même hôte. Seules les opérations certifiées apparaissent ici.')
const archiveNotice=t('Separate preflight history. These receipts show completed tests. They do not change the standing chain.','Historique distinct de l’essai. Ces reçus attestent les essais terminés et ne modifient pas la chaîne actuelle.')
const originNotice=t('This receipt is historical. It verifies a past state and says nothing about current availability.','Ce reçu confirme un état passé. Il ne garantit pas la disponibilité actuelle.')
const sources=t('Source','Code source')
const max=48*1024*1024
let current,waiting=true,verifiedTip,session,lease,deadline,readerBusy=false
function disable(){
 el('join').setAttribute('aria-disabled','true');el('join').removeAttribute('href')
}
function renderStatus(){
 if(current?.room!==STANDING||current.root||waiting)return
 const state=health(lease,Date.now(),deadline)
 disable()
 if(state==='ready'&&verifiedTip&&lease.entries.at(-1).cid===verifiedTip){
  el('join').href='/wallet.html'+t('?en','?fr')+'#'+STANDING
  el('join').removeAttribute('aria-disabled');status(t('Connected','Connecté'),true);text('info',liveNotice);return
 }
 status(paused)
 const reason={
  stale:t('The validator signal is stale.','Le signal des validateurs est périmé.'),
  closed:t('The signing session has ended.','La séance de signature est terminée.'),
  quorum:t('Fewer than three validators are available.','Moins de trois validateurs sont disponibles.'),
  full:t('This preview reached its limit.','Cet aperçu a atteint sa limite.')
 }
 text('info',(reason[state]||t('Checking the latest block.','Vérification du dernier bloc.'))+' '+t('You can verify receipts. Please keep pending payments and do not resend them.','Vous pouvez vérifier les reçus. Conservez les paiements en attente sans les renvoyer.'))
}
function stamp(label,value,parent=el('facts')){line(parent,'small',label);line(parent,'code',value)}
function init(){
 document.documentElement.lang=fr?'fr':'en'
 text('lang',t('FR','EN'));el('lang').onclick=()=>location.href=location.origin+t('?fr','?en')+location.hash
 el('watch').href=el('brand').href=base
 const labels={watch:['Watch live','Suivre en direct'],join:['Join with a wallet','Participer avec un portefeuille'],verify:['Verify','Vérifier'],
  tag:['TEST · NETWORK','TEST · RÉSEAU'],label:['Latest verified block','Dernier bloc vérifié'],heading:['Shared timeline','Fil partagé'],
  archive:['Original archive','Archives originales'],evidence:['Test results','Résultats'],network:['Chain identity & verification','Identité de la chaîne et vérification'],
  past:['RECORDED PREFLIGHT','ESSAI ENREGISTRÉ'],story:['Follow a 40 TEST Job','Suivre un mandat de 40 TEST'],
  summary:['A validator changed while the funds were locked. Check the payment, the settlement or all 12 certified blocks on this separate history.','Un validateur a changé pendant que les fonds étaient bloqués. Vérifiez le paiement, le règlement ou les 12 blocs certifiés de cet essai distinct.'],
  readtitle:['Verify a receipt','Vérifier un reçu'],explain:['No wallet required. Use a receipt link or a public proof file. Never upload a wallet backup.','Aucun portefeuille requis. Utilisez un lien de reçu ou un fichier de preuve public. Ne fournissez jamais votre sauvegarde de portefeuille.'],
  inputlabel:['Receipt link','Lien du reçu'],filelabel:['Check a saved proof on this device','Vérifier une preuve sur cet appareil'],open:['Verify link','Vérifier le lien']}
 for(const [k,pair] of Object.entries(labels))text(k,t(...pair))
 text('source',sources)
 for(const [name,href] of [
  [t('Payment','Paiement'),link(PILOT,'bafkreibnirqq4bab6qpgnor2cleut4yxn5hetwnp22h22abvwnkxaihdt4','2bde54a373153bc231a4a5357fba58e44bef0e96fedf6ffedb104cbd72e38976')],
  [t('Settlement','Règlement'),link(PILOT,'bafkreibpqxazzewgnwjli4vsjp3qixi23at6twisjldlrmug36a6vugfvq','223122c3b03420d526d21d14a6c60a2bab3d9d67443da991ede517bbf171281e')],
  [t('All 12 blocks','Les 12 blocs'),pilotLink]
 ])line(el('examples'),'a',name).href=href
 el('verify').onclick=()=>{text('result','');el('reader').showModal()}
 el('open').onclick=()=>{
  try{
   const u=new URL(el('url').value.trim())
   if(u.origin!==location.origin||!route(u.hash).tx)throw Error()
   location.href=base+u.hash
  }catch{text('result',invalid)}
 }
 el('file').onchange=async()=>{
  const file=el('file').files[0];el('file').value=''
  if(readerBusy||!file)return
  readerBusy=true
  try{
   text('result',loading);requireStream(file.size<=max,'Size')
   const x=JSON.parse(await file.text())
   const e=await localVerify(x)
   text('result',t('Verified locally','Vérifié localement')+' · #'+e.height+' · '+title(e)+' · '+detail(e)+' · '+e.txid+' · '+t('Chain ','Chaîne ')+JSON.parse(x.session).pins.chain)
  }catch{text('result',invalid)}
  finally{readerBusy=false}
 }
 window.addEventListener('hashchange',()=>location.reload())
 status(loading);text('latest',t('Reading certified history…','Lecture de l’historique certifié…'))
}
async function validateSession(raw,room){
 requireStream(typeof raw==='string'&&raw.length<=16384&&await shaHex(enc.encode(raw))===room,'Room')
 const cfg=JSON.parse(raw)
 requireStream(cfg.pins.height===1&&rawID(cfg.pins.cid)&&cfg.launch==='pq-only-valueless-v1'&&cfg.rounds==='standard-dual-pq-rounds-v2','Profile')
 return cfg
}
async function localVerify(x){
 requireStream(x.format==='sovereign-test-proof-1'&&[STANDING,PILOT].includes(x.room)&&hashID(x.tx)&&rawID(x.root),'Unknown proof')
 const cfg=await validateSession(x.session,x.room)
 async function readBlock(cid){
  const s=x.blocks[cid]
  requireStream(rawID(cid)&&typeof s==='string'&&enc.encode(s).length<=1048576&&await rawCID(enc.encode(s))===cid,'CID')
  return s
 }
 const m=manifestOf(await readBlock(x.root))
 requireStream(await rawCID(enc.encode(canon(prefixAt(m,1))))===cfg.pins.cid,'Wrong anchor')
 requireStream(Object.keys(x.blocks).length===references(m).length+1,'Extra block')
 const w=role()
 try{
  await streamTo(w,cursor(),cfg,x.root,{readBlock})
  const e=(await w('events')).find(e=>e.txid===x.tx)
  requireStream(e,'Transaction');return e
 }finally{w.close()}
}
async function download(button,e){
 const {room,root,tx}=current
 button.disabled=true;button.textContent=loading
 try{
  const stats=cursor(),blocks={}
  blocks[root]=await blockText(location.origin,root,stats)
  const refs=references(manifestOf(blocks[root]))
  for(let i=0;i<refs.length;i+=4)await Promise.all(refs.slice(i,i+4).map(async k=>{blocks[k]=await blockText(location.origin,k,stats)}))
  const json=JSON.stringify({format:'sovereign-test-proof-1',session,room,tx,root,blocks})
  const blob=new Blob([json],{type:'application/json'})
  requireStream(blob.size<=max,'Size')
  const a=document.createElement('a');a.href=URL.createObjectURL(blob)
  a.download='SOVEREIGN-TEST-'+e.height+'-'+tx.slice(0,12)+'.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);button.textContent=t('Save again','Enregistrer à nouveau')
 }catch{button.textContent=retry}
 finally{button.disabled=false}
}
function show(e){
 const p=el('proof');p.hidden=false;p.replaceChildren()
 line(p,'h2',t('Receipt verified','Reçu vérifié')+' · #'+e.height)
 line(p,'p',title(e)+' · '+detail(e))
 const buttons=line(p,'div','');buttons.className='buttons'
 const copy=line(buttons,'button',t('Copy receipt link','Copier le lien'))
 copy.onclick=async()=>{try{await navigator.clipboard.writeText(location.href);copy.textContent=t('Copied','Copié')}catch{prompt('URL',location.href)}}
 if([STANDING,PILOT].includes(current.room)){
  const save=line(buttons,'button',t('Save proof','Enregistrer la preuve'));save.id='download';save.onclick=()=>download(save,e)
 }
 if(current.room===PILOT)line(buttons,'a',t('Full preflight','Essai complet')).href=pilotLink
 stamp('Transaction',e.txid,p)
 const info=line(p,'details','');line(info,'summary',t('Inspect proof','Examiner la preuve'))
 for(const [label,value] of [[t('Block','Bloc'),e.block],[t('Settlement proof','Preuve de règlement'),e.proof],[t('State','État'),e.state],[t('Signers','Signataires'),e.signed.join(', ')],[t('History CID','CID de l’historique'),current.root]]){
  stamp(label,typeof value==='string'?value:JSON.stringify(value),info)
 }
}
async function launch(){
 current=route(location.hash)
 const {room,tx}=current,live=room===STANDING&&!tx,historical=room===PILOT
 if(live)el('watch').setAttribute('aria-current','page')
 el('pilot').hidden=!live
 el('join').hidden=!live
 if(historical||!live)text('tag',historical?t('TEST · PREFLIGHT','TEST · ESSAI'):t('TEST · HISTORY','TEST · HISTORIQUE'))
 if(!live){
  text('heading',t('Certified history','Historique certifié'))
  text('info',historical?archiveNotice:originNotice)
 }
 const response=await fetch('/session/'+room,{cache:'no-store',credentials:'omit',redirect:'error',signal:AbortSignal.timeout(15000)})
 requireStream(response.ok,'Unavailable')
 session=await response.text()
 const cfg=await validateSession(session,room)
 cfg.providers=[location.origin]
 let w=null,state,latest,seen=new Set()
 function release(){w?.close();w=null;state=null}
 window.addEventListener('pagehide',release)
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
 async function check(root,hint){
  if(verifiedTip&&root===verifiedTip){
   if(hint)matchFeed(hint,latest.events,latest.roots,cfg.pins.chain)
   waiting=false
   return
  }
  disable();waiting=true;status(loading)
  if(!w){w=role();state=cursor()}
  const raw=await blockText(location.origin,root,state),m=manifestOf(raw)
  const roots=await Promise.all(m.seals.map((_,i)=>rawCID(enc.encode(canon(prefixAt(m,i+1))))))
  requireStream(roots[0]===cfg.pins.cid&&roots.at(-1)===root,'Wrong anchor')
  if(latest)enforcePrefix(roots,{height:latest.roots.length,cid:latest.roots.at(-1)})
  await streamTo(w,state,cfg,root,{readBlock:ref=>ref===root?raw:blockText(location.origin,ref,state),
   progress:(h,n)=>status(t('Catching up','Synchronisation')+' · '+h+' / '+n)})
  const events=await w('events'),last=events.at(-1),selected=tx?events.find(e=>e.txid===tx):last
  requireStream(selected,'Missing receipt')
  if(hint)matchFeed(hint,events,roots,cfg.pins.chain)
  if(live){
   const key='verified-prefix:'+room
   let prior=null
   try{prior=localStorage.getItem(key)}catch{}
   enforcePrefix(roots,JSON.parse(prior))
   try{localStorage.setItem(key,JSON.stringify({height:roots.length,cid:root}))}catch{}
  }
  if(tx)show(selected)
  const rows=[]
  for(const e of [...events].reverse()){
   const a=document.createElement('a')
   a.className='row';a.href=link(room,roots[e.height-1],e.txid)
   const l=line(a,'span','#'+e.height+'  '+title(e));line(l,'small',detail(e))
   if(e.job&&e.action.startsWith('job_')){
    const names={open:['Open','Ouvert'],submitted:['Submitted','Remis'],approved:['Approved','Approuvé'],accepted:['Accepted','Accepté'],settled:['Settled','Réglé']}
    line(l,'small',t('Escrow ','Entiercement ')+e.job.escrow+' TEST · '+(Object.hasOwn(names,e.job.status)?t(...names[e.job.status]):e.job.status))
   }
   const r=line(a,'span',verified+' ✓');line(r,'small',short(e.txid))
   rows.push(a);seen.add(e.txid)
  }
  el('events').replaceChildren(...rows)
  if(tx)text('label',t('Receipt for block','Reçu du bloc'))
  text('height','#'+selected.height);text('latest',title(selected))
  text('time',t('Certified ','Certifié le ')+when(selected.issued*1000)+' · '+selected.signed.length+' signatures')
  text('count',seen.size+t(' verified',seen.size===1?' opération vérifiée':' opérations vérifiées'))
  el('facts').replaceChildren()
  stamp(t('Chain','Chaîne'),cfg.pins.chain);stamp(t('Network anchor','Ancrage du réseau'),room)
  stamp(t('Verified root CID','CID racine vérifié'),root)
  stamp(t('Last certificate','Dernier certificat'),last.signed.join(', '))
  stamp(t('Checked on this device','Vérification sur cet appareil'),(2+3*roots.length)+t(' proof objects',' objets de preuve'))
  line(el('facts'),'p',live?liveNotice:originNotice)
  deadline=(last.issued+3600)*1000
  verifiedTip=root;latest={roots,events};waiting=false
 }
 if(!live){
  try{
   const root=current.root||(historical?PILOT_ROOT:(await jsonRead('/feed/'+room)).entries.at(-1).cid)
   await check(root);status(t('Verified history','Historique vérifié'),true)
  }finally{release()}
  return
 }
 setInterval(renderStatus,2500)
 for(;;){
  try{
   const [pointer,f]=await Promise.all([jsonRead('/current'),jsonRead('/feed/'+room)])
   requireStream(pointer.room===room&&f.entries.length<=40,'Wrong standing chain')
   const pending=hashID(f.pending)?f.pending:null
   el('pending').hidden=!pending||seen.has(pending)
   if(pending)text('pending',t('Pending · ','En attente · ')+pending)
   await check(f.entries.at(-1).cid,f)
   el('pending').hidden=!pending||seen.has(pending)
   lease=f
   if(health(lease,Date.now(),deadline)!=='ready')release()
   renderStatus()
  }catch{
   release();waiting=true;lease=null;disable();status(paused)
   text('info',t('Cannot verify the latest feed. Keeping the last verified state and checking again.','Impossible de vérifier le flux. Conservation du dernier état vérifié et nouvelle tentative en cours.'))
  }
  await delay(!document.hidden&&lease&&health(lease,Date.now(),deadline)==='ready'?1800:15000)
 }
}
init()
launch().catch(()=>{
 waiting=true;disable();status(paused);text('latest',t('Unable to verify','Vérification impossible'));text('info',invalid)
 line(el('info'),'button',retry).onclick=()=>location.reload()
})
