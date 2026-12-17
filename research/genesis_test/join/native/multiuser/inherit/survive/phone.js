'use strict'
const $=id=>document.getElementById(id)
let fr=navigator.language.startsWith('fr')
const tr=(a,b)=>fr?b:a
const dictionary={
 balance:['Your balance','Votre solde'],get:['Get TEST','Obtenir des TEST'],send:['Send','Envoyer'],receive:['Receive','Recevoir'],verify:['Verify','Vérifier'],
 to:['Recipient address','Adresse du destinataire'],amount:['Amount in TEST','Montant en TEST'],copy:['Copy address','Copier l’adresse'],
 history:['Activity','Activité'],refresh:['Refresh','Actualiser'],link:['Copy receipt link','Copier le lien du reçu'],check:['Verify receipt','Vérifier le reçu'],details:['Payment proof','Preuve de paiement'],
 resume:['Check again · same request','Revérifier la même demande'],recovery:['Recover this TEST wallet','Récupérer ce portefeuille TEST'],
 welcome:['Your TEST wallet','Votre portefeuille TEST'],
 intro:['Choose how to start. Only use valueless TEST here.','Choisissez comment commencer. Utilisez uniquement des TEST sans valeur.'],
 create:['Create wallet','Créer un portefeuille'],restore:['Restore wallet','Restaurer un portefeuille'],
 file:['Encrypted backup','Sauvegarde chiffrée'],legacy:['Or enter an earlier TEST code','Ou saisissez un ancien code TEST'],
 password:['Private passphrase · 16+ characters','Phrase secrète · 16 caractères ou plus'],
 backup:['Save encrypted backup','Enregistrer la sauvegarde chiffrée'],
 warning:['Keep the file and its unique passphrase separately. Never share either. An older backup may omit a pending payment. Check activity before sending.','Gardez le fichier et sa phrase secrète unique séparément. Ne les partagez jamais. Une ancienne sauvegarde peut omettre un paiement en attente. Vérifiez l’activité avant tout envoi.'],
 network:['Network & verification','Réseau et vérification'],note:['Team-operated trial · TEST has no monetary value. Wallet keys stay on this device.','Essai géré par l’équipe · TEST sans valeur monétaire. Vos clés restent sur cet appareil.'],
 pending:['Pending','En attente'],final:['Finalized','Finalisé'],start:['Checking certified history…','Vérification de l’historique certifié…'],
 grant:['Claim submitted · Waiting for relay…','Demande transmise · En attente du relais…'],waiting:['Pending · Waiting for a certificate…','En attente du certificat…'],
 verifying:['Checking IPFS blocks and signatures…','Vérification des blocs IPFS et des signatures…'],
 renewed:['Another claim settled · Updating your request…','Une autre demande a abouti · Mise à jour de votre demande…'],
 done:['Finalized · 100 TEST received','Finalisé · 100 TEST reçus'],ready:['Get 100 TEST to start.','Obtenez 100 TEST pour commencer.'],
 checked:['✓ Receipt verified','✓ Reçu vérifié'],stuck:['Pending · Recheck this request. Do not send again.','En attente · Revérifiez cette demande. Ne renvoyez rien.'],
 fail:['Unable to verify. Reopen the invitation to check your wallet.','Vérification impossible. Rouvrez l’invitation pour vérifier le portefeuille.'],
 closed:['Window closed · Do not resend.','Séance terminée · Ne renvoyez rien.'],copied:['Copied','Copié'],invalid:['Check your file, passphrase or TEST code.','Vérifiez votre fichier, votre phrase secrète ou votre code TEST.'],
 occupied:['This wallet is busy in another tab.','Portefeuille utilisé dans un autre onglet.'],missing:['Receipt unavailable.','Reçu indisponible.'],
 empty:['No payments yet.','Aucun paiement.'],saved:['Wallet restored · Checkpoint verified','Portefeuille restauré · Point de contrôle vérifié'],retry:['Check again','Revérifier']
}
const t=k=>tr(...dictionary[k])
let cfg,db,worker,channel,slot,view,root,receipt,checking=false,busy=true,msg='start',bytes=0
let stream,receiptGate=null
const scope=/\/v\/([a-f0-9]{64})\/$/.exec(location.pathname)?.[1]
const shared=location.hash.slice(1).split('/'),readonly=shared[0]==='receipt'
const random=n=>crypto.getRandomValues(new Uint8Array(n))
const hex=a=>Array.from(a,v=>v.toString(16).padStart(2,'0')).join('')
const unhex=s=>Uint8Array.from(s.match(/../g),v=>parseInt(v,16))
function say(k){if($('pendingid'))$('pendingid').textContent=pending?.id?t('pending')+' · '+pending.id:'';msg=k;$('status').textContent=k?t(k):''}
function allow(x){if(!x)throw Error('Verification')}
const short=x=>x?.length>16?x.slice(0,9)+'…'+x.slice(-5):x
function store(key,value,mode='put'){
 return new Promise((ok,no)=>{
  const tx=db.transaction('keys',value===undefined?'readonly':'readwrite')
  const s=tx.objectStore('keys'),id=slot+':'+key
  const req=value===undefined?s.get(id):value===null?s.delete(id):s[mode](value,id)
  tx.oncomplete=()=>ok(req.result);tx.onabort=tx.onerror=()=>no(Error('Storage'))
 })
}
async function vault(seed,restore={}){
 const key=await crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt'])
 const iv=random(12)
 const box=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode(slot)},key,seed)
 seed.fill(0)
 await new Promise((resolve,reject)=>{
  const tx=db.transaction('keys','readwrite'),s=tx.objectStore('keys')
  tx.oncomplete=resolve;tx.onabort=tx.onerror=()=>reject(Error('Restore'))
  s.add({key,iv,box},slot+':vault')
  if(restore.anchor)s.add(restore.anchor,slot+':anchor')
  if(restore.required)s.add(restore.required,slot+':required')
  if(restore.id)s.add({lookupOnly:true,id:restore.id},slot+':pending')
 })
}
async function unlock(){
 const {key,iv,box}=await store('vault')
 return new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv,additionalData:enc.encode(slot)},key,box))
}
async function access(fn){
 if(!navigator.locks)throw Error('Locks')
 return navigator.locks.request(slot,{ifAvailable:true},async lock=>lock?fn():say('occupied'))
}
function cost(){
 if(!view)return
 const a=$('amount').value,n=Number(a),dest=$('to').value.trim(),fee=view.fee
 const valid=/^[1-9][0-9]*$/.test(a)&&Number.isSafeInteger(n)&&n+fee<=view.balance
 $('cost').textContent=tr('Fee ','Frais ')+fee+' TEST · '+(valid?'Total '+(n+fee)+' TEST':tr('Available to send ','Disponible ')+Math.max(0,view.balance-fee)+' TEST')
 $('send').disabled=busy||!!receiptGate||!!pending||!valid||!view.accounts.includes(dest)||dest===view.address
}
let pending=null
function showProof(p,ok=false){
 receipt=p;checking=ok;$('proof').hidden=false
 $('outcome').textContent=t(ok?'checked':'final')
 $('sum').textContent=p.amount+' TEST'
 $('who').textContent=p.sender+' → '+p.to+' · '+tr('Fee ','Frais ')+p.fee+' TEST'
 $('cert').textContent=tr('Block ','Bloc ')+p.height+' · '+p.signed+tr(' validator signatures',' signatures de validation')
 $('ref').textContent=p.id+' · '+p.settlement+(p.cid?' · '+p.cid:'')
 $('check').hidden=ok; $('link').hidden=!ok||!p.cid
}
function draw(){
 document.documentElement.lang=fr?'fr':'en'
 $('lang').textContent=fr?'EN':'FR'
 document.querySelectorAll('[data-i]').forEach(el=>el.textContent=t(el.dataset.i))
 say(msg)
 if(receipt)showProof(receipt,checking)
 $('home').hidden=readonly||!view
 $('choice').hidden=readonly||!!view||!db
 for(const id of ['create','restore','importNow'])$(id).disabled=busy
 $('resume').hidden=busy||readonly||(!pending&&msg!=='fail'&&msg!=='stuck')
 if(!pending)$('resume').textContent=t('retry')
 $('pendingid').textContent=pending?.id?t('pending')+' · '+pending.id:''
 if(!view)return
 $('confirmed').textContent=tr('Certified block ','Bloc certifié ')+view.height+' · Nonce '+view.nonce
 $('balance').textContent=view.balance;$('account').textContent=view.address
 $('expiry').textContent=tr('Private trial · Session ends ','Essai privé · Fin de séance ')+new Date(cfg.expiry).toLocaleTimeString(fr?'fr-CA':'en-CA',{hour:'2-digit',minute:'2-digit',timeZoneName:'short'})
 $('get').disabled=busy||!!receiptGate||view.known||!!pending
 $('pay').disabled=busy||!!receiptGate||!!pending||!view.known||view.balance<=view.fee
 $('pay').classList.toggle('emphasis',!$('pay').disabled)
 $('receive').disabled=!view.known
 $('dest').textContent=view.address
 $('backup').disabled=busy;$('refresh').disabled=busy

 $('history').hidden=$('recovery').hidden=false
 $('accounts').replaceChildren(...view.accounts.filter(x=>x!==view.address).map(x=>new Option(x,x)))
 const peers=view.accounts.filter(x=>x.startsWith('guest-')&&x!==view.address)
 $('peers').replaceChildren(...peers.map(x=>{
  const b=document.createElement('button');b.textContent=short(x);b.title=x;b.onclick=()=>{$('to').value=x;cost()};return b
 }))
 const events=$('events');events.replaceChildren()
 const payments=view.activity.filter(p=>p.kind==='transfer').reverse()
 $('verify').disabled=busy||!payments.length
 for(const p of [...view.activity].reverse()){
  const incoming=p.to===view.address,grant=p.kind==='sponsor_account'
  const b=document.createElement(grant?'div':'button');b.className='row'
  const l=document.createElement('span'),r=document.createElement('span'),detail=document.createElement('small')
  l.textContent=grant?t('get'):short(incoming?p.sender:p.to)
  detail.textContent=t('final')+' · #'+p.height+' · '+short(p.id);l.append(detail)
  r.textContent=(incoming?'+':'−')+p.amount+' TEST'+(grant?'':'  ›')
  b.append(l,r)
  if(!grant){b.disabled=busy;b.onclick=()=>{verify(p);$('proof').scrollIntoView({block:'nearest'})}}
  events.append(b)
 }
 if(!view.activity.length)events.textContent=t('empty')
 $('stats').textContent=view.head+' · '+(directPeer?.stats.chunkRx?'WebRTC '+directPeer.stats.chunkRx+' B · ':'')+tr('Relay','Relais')+' · TEST · #'+view.height+' · Nonce '+view.nonce+' · IPFS '+bytes+' B · WebSocket ↓ '+channel.rx+' ↑ '+channel.tx+' B · '+root+' · '+cfg.pins.chain
 cost()
}
function checkpoint(v){
 const {height,tip,head,address,balance,nonce}=v
 return {height,tip,head,address,balance,nonce}
}
function progress(h,total){
 $('status').textContent=t('verifying')+' '+h+' / '+total
}
async function independent(p){
 const verifier=role(),stats=cursor(),cid=p.cid||root
 try{
  const {found}=await streamTo(verifier,stats,cfg,cid,{selected:p.id,progress})
  allow(found?.id===p.id&&(!p.settlement||p.settlement===found.settlement))
  return {...found,cid}
 }finally{bytes+=stats.bytes;verifier.close()}
}
async function sync(cid){
 if(!cid)cid=await channel.find('current',null,null,35000)
 const prior=await store('anchor')
 const start=stream.bytes
 const next=await streamTo(worker,stream,cfg,cid,{prior,live:true,progress})
 bytes+=stream.bytes-start
 await store('anchor',checkpoint(next))
 root=cid;view=next
 receiptGate=await store('required')
 if(receiptGate){
  const proof=await independent(receiptGate)
  allow(proof.sender===view.address&&proof.height<=view.height)
  await store('required',null)
  receiptGate=null;showProof(proof,true)
 }
 pending=await store('pending')
 if(pending?.grant&&view.known){
  await store('pending',null);pending=null;say('done')
 }else if(pending?.id){
  const p=view.activity.find(x=>x.id===pending.id)
  if(p){
   await store('pending',null);pending=null;showProof(p);say('final')
  }
 }
 draw()
}
async function resume(){
 const deadline=Date.now()+210000
 while(pending&&Date.now()<deadline){
  let {item,id,grant}=pending
  if(pending.lookupOnly||(!grant&&pending.sent)){
   say('waiting');await sync(await channel.find(id,null,null,45000))
   if(pending)say('stuck')
   return
  }
  if(grant){
   if(view.known)throw Error('Already enrolled')
   if(!item||pending.at!==view.tip){
    say(item?'renewed':'grant')
    item=await worker('grant');id=await shaHex(enc.encode(canon(item.body)))
    pending={grant:true,id,item,at:view.tip}
    await store('pending',pending)
   }
  }else{
   allow(item.body.actor===view.address&&item.body.chain_id===cfg.pins.chain&&item.body.nonce===view.nonce&&await shaHex(enc.encode(canon(item)))===id)
  }
  say(grant?'grant':'pending')
  if(!grant){pending.sent=true;await store('pending',pending)}
  const next=await channel.find(id,grant?'request':'intent',item,100000,grant?root:null)
  say('verifying');await sync(next)
 }
 if(pending)say('stuck')
}
async function run(fn){
 if(busy)return
 busy=true;draw()
 try{allow(Date.now()<cfg.expiry);await access(fn)}
 catch{say(Date.now()>=cfg.expiry?'closed':pending?'stuck':'fail')}
 finally{busy=false;draw()}
}
async function open(){
 worker?.close();worker=role()
 await worker('unlock',await unlock(),cfg.pins.chain)
 stream=cursor()
 root=null;await sync()
 if(pending)say('stuck')
 else if(msg==='start')say(view.known?'':'ready')
}
async function verify(p){
 if(!p||busy)return
 busy=true;draw();say('verifying')
 try{
  showProof(await independent(p),true);say('checked')
 }catch{say('missing')}finally{busy=false;draw()}
}
async function copy(value){
 try{await navigator.clipboard.writeText(value);say('copied')}catch{window.prompt(tr('Copy','Copier'),value)}
}
$('get').onclick=()=>run(async()=>{
 say('start');await sync();if(receiptGate||view.known||pending)return
 pending={grant:true};await store('pending',pending,'add');await resume()
})
$('refresh').onclick=$('resume').onclick=()=>run(async()=>{
 say('start');await sync();if(pending)await resume();else if(msg==='start')say(view.known?'':'ready')
})
$('pay').onclick=()=>{$('address').hidden=true;$('form').hidden=false;$('proof').hidden=true;receipt=null;cost();$('to').focus()}
$('to').oninput=$('amount').oninput=cost
$('send').onclick=()=>run(async()=>{
 const dest=$('to').value.trim(),n=Number($('amount').value),nonce=view.nonce
 say('start');await sync()
 if(receiptGate||pending||nonce!==view.nonce||!view.accounts.includes(dest)||!Number.isSafeInteger(n)||n<=0||n+view.fee>view.balance||dest===view.address){say(pending?'stuck':'');return}
 const item=await worker('send',dest,n),id=await worker('identify',item)
 allow(item.body.payload.to===dest&&item.body.payload.amount===n&&item.body.payload.fee===view.fee)
 pending={item,id};await store('pending',pending,'add')
 $('form').hidden=true;$('amount').value='';$('to').value=''
 await resume()
})
$('receive').onclick=()=>{$('address').hidden=!$('address').hidden;$('form').hidden=true}
$('copy').onclick=()=>copy(view.address)
$('verify').onclick=()=>verify(view.activity.filter(x=>x.kind==='transfer').at(-1))
$('check').onclick=()=>verify(receipt)
$('link').onclick=()=>copy(location.origin+'/proof/#receipt/'+receipt.cid+'/'+receipt.id)
$('lang').onclick=()=>{fr=!fr;draw()}
async function codeFor(seed,id=''){
 const s=hex(seed)+(id?'-'+id:'')
 return 'TEST-'+s+'-'+(await shaHex(enc.encode(cfg.pins.chain+s))).slice(0,12)
}
function clearPrivate(){
 for(const id of ['savePass','code','file','pass'])$(id).value=''
}
async function cryptKey(pass,salt){
 allow(pass.length>=16&&pass.length<=1024)
 const material=await crypto.subtle.importKey('raw',enc.encode(pass),'PBKDF2',false,['deriveKey'])
 return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',iterations:600000,salt},material,
     {name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
const backupContext=v=>enc.encode('JOIN-1 TEST backup v'+v+' / '+cfg.pins.chain)
$('backup').onclick=()=>run(async()=>{
 const pass=$('savePass').value
 clearPrivate()
 if(pass.length<16)return say('invalid')
 const salt=random(16),iv=random(12),key=await cryptKey(pass,salt)
 const seed=await unlock()
 let payload
 try{
  const last=await store('pending')
  const payment=view.activity.filter(x=>x.kind==='transfer'&&x.sender===view.address).at(-1)
  const required=receiptGate||(payment?{id:payment.id,cid:root,settlement:payment.settlement}:null)
  payload=enc.encode(JSON.stringify({seed:hex(seed),id:last?.id&&!last.grant?last.id:'',
      anchor:checkpoint(view),required}))
  const cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:backupContext(2)},key,payload)
  const blob=new Blob([JSON.stringify({version:2,salt:hex(salt),iv:hex(iv),box:hex(new Uint8Array(cipher))})],{type:'application/json'})
  const link=document.createElement('a')
  link.download='SOVEREIGN-TEST-backup.json'
  link.href=URL.createObjectURL(blob)
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
 }finally{seed.fill(0);payload?.fill(0)}
})
async function recoverSeed(){
 const file=$('file').files[0],pass=$('pass').value,code=$('code').value.trim()
 clearPrivate()
 if(file){
  allow(!code&&file.size<=8192)
  const {version,salt,iv,box}=JSON.parse(await file.text())
  allow([1,2].includes(version)&&/^[a-f0-9]{32}$/.test(salt)&&/^[a-f0-9]{24}$/.test(iv)&&/^(?:[a-f0-9]{2})+$/.test(box)&&(version===2||box.length===160))
  const key=await cryptKey(pass,unhex(salt))
  const raw=new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv:unhex(iv),additionalData:backupContext(version)},key,unhex(box)))
  if(version===2){
   try{
    const v=JSON.parse(new TextDecoder().decode(raw))
    allow(/^[a-f0-9]{64}$/.test(v.seed)&&(!v.id||/^[a-f0-9]{64}$/.test(v.id))&&v.anchor?.height)
    return {...v,seed:unhex(v.seed)}
   }finally{raw.fill(0)}
  }
  const seed=raw.slice(0,32),id=raw.subarray(32).some(Boolean)?hex(raw.subarray(32)):''
  raw.fill(0)
  return {seed,id}
 }
 allow(/^TEST-[a-f0-9]{64}-(?:[a-f0-9]{64}-)?[a-f0-9]{12}$/.test(code))
 const seed=unhex(code.split('-')[1]),id=code.split('-').length===4?code.split('-')[2]:''
 if(await codeFor(seed,id)!==code){seed.fill(0);throw Error('Invalid backup')}
 return {seed,id}
}
$('restore').onclick=()=>{$('import').hidden=false;$('file').focus()}
$('importNow').onclick=()=>run(async()=>{
 allow(!view&&!await store('vault')&&!await store('pending')&&!await store('anchor'))
 let restored
 try{restored=await recoverSeed()}catch{return say('invalid')}
 await vault(restored.seed,restored)
 await open()
 say(pending?'stuck':'saved')
})
$('create').onclick=()=>run(async()=>{
 allow(!view&&!await store('vault')&&!await store('anchor')&&!await store('pending'))
 clearPrivate()
 await vault(random(32))
 await open()
 say('ready')
})
$('recovery').ontoggle=()=>{if(!$('recovery').open)$('savePass').value=''}
async function boot(){
 draw()
 if(readonly){
  allow(shared.length===3&&/^[0-9a-f]{64}$/.test(shared[2])&&/^bafkrei[a-z2-7]{52}$/.test(shared[1]))
  // The operator supplies a fixed, public trust anchor independently of the link.
  const response=await fetch('/chain.json',{credentials:'omit',redirect:'error',cache:'no-store'})
  allow(response.ok)
  cfg=await response.json()
  allow(cfg.pins.height===1)
  busy=false;await verify({id:shared[2],cid:shared[1]})
  return
 }
 const raw=await (await fetch('session.json',{cache:'no-store'})).arrayBuffer()
 allow(await shaHex(raw)===scope)
 cfg=JSON.parse(new TextDecoder().decode(raw))
 allow(cfg.expiry>Date.now()&&cfg.pins.height===1&&cfg.source==='e555d866a85fbebf918fcf0761ec62bbf0dba388'&&cfg.launch==='pq-only-valueless-v1'&&cfg.rounds==='standard-dual-pq-rounds-v2'&&cfg.providers.length>0&&cfg.relays.length>0&&[...cfg.providers,...cfg.relays].every(endpoint))
 const anchor=await (await fetch('/chain.json',{credentials:'omit',redirect:'error',cache:'no-store'})).json()
 allow(canon(anchor.pins)===canon(cfg.pins))

 channel=subscribe(cfg);channel.onqueued=id=>{if(pending?.id===id)say('waiting')}
 db=await new Promise((ok,no)=>{
  const req=indexedDB.open('join-test-wallet-v1',1)
  req.onupgradeneeded=()=>req.result.createObjectStore('keys')
  req.onsuccess=()=>ok(req.result);req.onerror=no
 })
 slot=cfg.pins.chain+':'+(sessionStorage.getItem('join-wallet')||'primary')
 slot=await store('pointer')||slot
 await access(async()=>{
  if(await store('vault'))await open()
  else{allow(!await store('anchor')&&!await store('pending'));say('')}
 })
 busy=false;draw()
 setInterval(()=>{if(!document.hidden&&!busy&&view&&Date.now()<cfg.expiry)run(async()=>{await sync();if(pending)say('stuck')})},24000)
 document.addEventListener('visibilitychange',()=>{if(document.hidden)clearPrivate();else if(view&&!busy&&Date.now()<cfg.expiry)$('refresh').click()})
 window.addEventListener('pagehide',clearPrivate)
 function expire(){
  const left=cfg.expiry-Date.now()
  if(left>0)return setTimeout(expire,Math.min(left,2147483647))
  busy=true;clearPrivate();channel.close();directPeer?.close();worker?.close();say('closed');draw()
 }
 expire()
}
boot().catch(()=>{busy=true;say(cfg?.expiry<Date.now()?'closed':'fail');draw();$('resume').hidden=false;$('resume').onclick=()=>location.reload()})
