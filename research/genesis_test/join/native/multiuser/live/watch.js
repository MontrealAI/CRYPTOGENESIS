'use strict'
const el=id=>document.getElementById(id)
const fr=new URLSearchParams(location.search).has('fr')||(!location.search&&navigator.language.startsWith('fr'))
const t=(a,b)=>fr?b:a
let [mode,room,proof,id]=location.hash.slice(1).split('/')
const receipt=mode==='receipt',valid=/^[0-9a-f]{64}$/.test(room)
const base=location.origin+t('?en','?fr')
const roomURL=valid?base+'#room/'+room:base
const actions={
 admit_capability:['Storage expanded','Stockage augmenté'],transfer:['Payment','Paiement'],sponsor_account:['Grant','Attribution'],compute:['Compute activated','Calcul activé'],
 commerce:['Commerce activated','Commerce activé'],replace_validator:['Validator replaced','Validateur remplacé'],
 job_commission:['Job funded','Mandat financé'],job_submit:['Work submitted','Travail remis'],job_review:['Review recorded','Évaluation enregistrée'],
 job_accept:['Work accepted','Travail accepté'],job_settle:['Job settled','Mandat réglé'],
 job_cancel:['Cancelled','Annulé'],job_refund:['Refund','Remboursement'],job_dispute:['Dispute','Contestation'],
}
const text=(k,s)=>el(k).textContent=s
function line(parent,kind,s){const n=document.createElement(kind);n.textContent=s;parent.append(n);return n}
const title=e=>(actions[e.action]?t(...actions[e.action]):e.action)+(e.amount!=null?' · '+e.amount+' TEST':'')
const short=x=>x.length>17?x.slice(0,9)+'…'+x.slice(-5):x
const when=e=>new Date(e.issued*1000).toLocaleString(fr?'fr-CA':'en-CA')
const detail=e=>short(e.who)+(e.dest?' → '+short(e.dest):'')+t(' · Fee ',' · Frais ')+e.fee+' TEST'
function status(s,ok=false){text('status',s);el('status').classList.toggle('active',ok)}
const paused=t('Finality paused','Finalité suspendue')
const offline=t('Stale feed · ','Flux périmé · ')+paused
const closed=t('Finality paused · Read only','Finalité suspendue · Lecture seule')
const loading=t('Catching up','Synchronisation')
const waiting=t('Waiting for a session','En attente d’une séance')
const verified=t('Finalized','Finalisé')
const notice=t('TEST preview · No monetary value or guaranteed persistence. Four browser validators share one host. Only verified certificates advance the feed.','Aperçu TEST · Sans valeur monétaire ni garantie de conservation. Quatre validateurs de navigateur sur un même hôte. Seuls les certificats vérifiés font avancer le flux.')
const fail=t('Verification stopped. Keep the last verified block and check the connection.','Vérification suspendue. Conservez le dernier bloc vérifié et vérifiez la connexion.')
document.documentElement.lang=fr?'fr':'en'
text('lang',t('FR','EN'))
el('lang').onclick=()=>location.href=location.origin+t('?fr','?en')+location.hash
el('watch').href=roomURL
text('watch',t('Watch live','Suivre en direct'))
text('join',t('Join with a wallet','Participer avec un portefeuille'))
text('tag',receipt?t('TEST · RECEIPT','TEST · REÇU'):t('TEST · ROOM','TEST · SALLE'))
text('label',t('Latest verified block','Dernier bloc vérifié'))
text('heading',t('Shared timeline','Fil partagé'))
text('info',notice)
text('archive',t('Read-only archive','Archives en lecture seule'))
text('latest',waiting)
text('time',t('No activity is simulated.','Aucune activité simulée.'))
status(waiting)
window.addEventListener('hashchange',()=>location.reload())
function show(e){
 const p=el('proof');p.hidden=false;p.replaceChildren()
 line(p,'h2',t('Receipt verified','Reçu vérifié')+' · #'+e.height)
 line(p,'p',title(e)+' · '+detail(e))
 for(const [label,value] of [[t('Transaction','Transaction'),e.txid],[t('Block','Bloc'),e.block],[t('Settlement proof','Preuve de règlement'),e.proof],[t('State','État'),e.state],[t('Signers','Signataires'),e.signed.join(', ')],[t('History CID','CID de l’historique'),proof]]){
  line(p,'small',label);line(p,'code',typeof value==='string'?value:JSON.stringify(value))
 }
 const copy=line(p,'button',t('Copy receipt link','Copier le lien'))
 copy.onclick=async()=>{try{await navigator.clipboard.writeText(location.href);copy.textContent=t('Copied','Copié')}catch{prompt('URL',location.href)}}
}
let lastBeat=0,latestRoot,stopped=false,seen=new Set(),syncing=false
const state=cursor()
async function launch(){
 if(!valid){
  if(location.hash)throw Error('Wrong link')
  status(paused)
  text('latest',t('No active session','Aucune séance active'))
  text('info',t('This address stays the same. Join when validators are online. Historical receipts remain available below.','Cette adresse reste la même. Participez lorsque les validateurs sont en ligne. Les reçus historiques restent accessibles ci-dessous.'))
  for(;;){
   try{room=(await jsonRead('/current')).room;if(/^[0-9a-f]{64}$/.test(room))break}catch{}
   await delay(12000)
  }
  text('info',notice)
 }
 status(loading)
 const raw=await (await fetch('/session/'+room,{cache:'no-store',redirect:'error',credentials:'omit'})).arrayBuffer()
 requireStream(await shaHex(raw)===room,'Different room')
 const cfg=JSON.parse(new TextDecoder().decode(raw))
 requireStream(cfg.providers.length===1&&cfg.providers[0]===location.origin&&cfg.pins.height===1,'Route')
 text('about',t('Chain','Chaîne'));line(el('about'),'code',cfg.pins.chain)
 text('latest',t('Verifying certificates…','Vérification des certificats…'));const w=role()
 let events=[]
 async function advance(root){
  if(latestRoot===root)return
  status(loading);syncing=true
  const manifest=JSON.parse(await blockText(location.origin,root,state))
  await streamTo(w,state,cfg,root,{progress:(h,n)=>status(loading+' · '+h+' / '+n)})
  events=await w('events')
  const last=events.at(-1)
  if(receipt){const e=events.find(e=>e.txid===id);requireStream(e,'Missing transaction');show(e)}
  const rows=[]
  for(const e of [...events].reverse()){
   const prefix={...manifest}
   for(const name of ['seals','checkpoints','receipts'])prefix[name]=prefix[name].slice(0,e.height)
   const cid=await rawCID(enc.encode(canon(prefix)))
   const a=document.createElement('a')
   a.className='row';a.href=base+'#receipt/'+room+'/'+cid+'/'+e.txid
   const l=line(a,'span','#'+e.height+'  '+title(e));line(l,'small',detail(e))
   if(e.job&&e.action.startsWith('job_'))line(l,'small',t('Escrow ','Entiercement ')+e.job.escrow+' TEST · '+e.job.status)
   const r=line(a,'span',verified+' ✓');line(r,'small',short(e.txid))
   rows.push(a);seen.add(e.txid)
  }
  el('events').replaceChildren(...rows)
  text('height','#'+last.height);text('latest',title(last))
  text('time',t('Certified ','Certifié le ')+when(last)+' · '+last.signed.length+t(' signatures',' signatures'))
  text('count',seen.size+t(' verified',' vérifiées'))
  latestRoot=root;syncing=false
 }
 if(receipt){
  try{await advance(proof);status(t('Verified history','Historique vérifié'),true)}
  finally{w.close()}
  return
 }
 el('join').href='/wallet.html'+t('?en','?fr')+'#'+room
 setInterval(()=>{if(!stopped&&lastBeat&&Date.now()-lastBeat>45000){status(offline);el('join').hidden=true}},2000)
 for(;;){
  let f
  try{f=await jsonRead('/feed/'+room)}catch{status(offline);el('join').hidden=true;await delay(3500);continue}
  lastBeat=f.beat
  const pending=f.pending
  el('pending').hidden=!pending||seen.has(pending)
  if(pending)text('pending',t('Pending · ','En attente · ')+pending)
  await advance(f.entries.at(-1).cid)
  el('pending').hidden=!pending||seen.has(pending)
  stopped=f.closed||Date.now()>=(f.until||cfg.expiry)
  const stale=Math.abs(Date.now()-lastBeat)>45000
  const ready=!stopped&&!stale&&f.online>=3&&f.entries.length<40
  status(stopped?closed:stale?offline:ready?t('Connected','Connecté'):paused,ready)
  el('join').hidden=!ready
  if(stopped){await delay(12000);continue}
  await delay(document.hidden?7000:1800)
 }
}
launch().catch(()=>{status(paused);text('info',fail);el('join').hidden=true})
