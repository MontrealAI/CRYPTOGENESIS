'use strict'
const $=id=>document.getElementById(id)
let fr=navigator.language.startsWith('fr')
const tr=(a,b)=>fr?b:a
const dictionary={
 balance:['Your balance','Votre solde'],get:['Get TEST','Obtenir des TEST'],send:['Send','Envoyer'],receive:['Receive','Recevoir'],verify:['Verify','Vérifier'],
 to:['Recipient address','Adresse du destinataire'],amount:['Amount in TEST','Montant en TEST'],copy:['Copy address','Copier l’adresse'],
 history:['Activity','Activité'],refresh:['Refresh','Actualiser'],link:['Copy link','Copier le lien'],check:['Verify receipt','Vérifier le reçu'],details:['Payment proof','Preuve de paiement'],
 resume:['Check again · same request','Revérifier la même demande'],recovery:['Recover this TEST wallet','Récupérer ce portefeuille TEST'],
 backup:['Show recovery code','Afficher le code'],restore:['Restore from code','Restaurer avec le code'],
 warning:['Keep this code private. It controls this wallet on this TEST chain. Save it before clearing browser data. A receipt recovers proof only. Never resend a missing payment blindly.','Gardez ce code secret. Il contrôle ce portefeuille sur cette chaîne TEST. Conservez-le avant d’effacer vos données. Un reçu ne rétablit que la preuve. Ne renvoyez pas un paiement sans le vérifier.'],
 network:['Network & verification','Réseau et vérification'],note:['Team-operated trial · TEST has no monetary value. Wallet keys stay on this device.','Essai géré par l’équipe · TEST sans valeur monétaire. Vos clés restent sur cet appareil.'],
 pending:['Pending','En attente'],final:['Finalized','Finalisé'],start:['Checking certified history…','Vérification de l’historique certifié…'],
 grant:['Claim submitted · Waiting for relay…','Demande transmise · En attente du relais…'],waiting:['Pending · Waiting for a certificate…','En attente du certificat…'],
 verifying:['Checking IPFS blocks and signatures…','Vérification des blocs IPFS et des signatures…'],
 renewed:['Another claim settled · Updating your request…','Une autre demande a abouti · Mise à jour de votre demande…'],
 done:['Finalized · 100 TEST received','Finalisé · 100 TEST reçus'],ready:['Get 100 TEST to start.','Obtenez 100 TEST pour commencer.'],
 checked:['✓ Receipt verified','✓ Reçu vérifié'],stuck:['Pending · Recheck this request. Do not send again.','En attente · Revérifiez cette demande. Ne renvoyez rien.'],
 fail:['Unable to verify. Reopen the invitation to check your wallet.','Vérification impossible. Rouvrez l’invitation pour vérifier le portefeuille.'],
 closed:['Window closed · Do not resend.','Séance terminée · Ne renvoyez rien.'],copied:['Copied','Copié'],invalid:['Check the recovery code and chain.','Vérifiez le code et la chaîne.'],
 occupied:['This wallet is busy in another tab.','Portefeuille utilisé dans un autre onglet.'],missing:['Receipt unavailable.','Reçu indisponible.'],
 empty:['No payments yet.','Aucun paiement.'],saved:['Wallet restored','Portefeuille restauré'],retry:['Check again','Revérifier']
}
const t=k=>tr(...dictionary[k])
let cfg,db,worker,channel,slot,view,root,receipt,checking=false,busy=true,msg='start',bytes=0
const memo=new Map(),scope=/\/v\/([a-f0-9]{64})\/$/.exec(location.pathname)?.[1]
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
async function vault(seed){
 const key=await crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt'])
 const iv=random(12)
 const box=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode(slot)},key,seed)
 await store('vault',{key,iv,box},'add')
 seed.fill(0)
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
 $('send').disabled=busy||!!pending||!valid||!view.accounts.includes(dest)||dest===view.address
}
let pending=null
function showProof(p,ok=false){
 receipt=p;checking=ok;$('proof').hidden=false
 $('outcome').textContent=t(ok?'checked':'final')
 $('sum').textContent=p.amount+' TEST'
 $('who').textContent=p.sender+' → '+p.to+' · '+tr('Fee ','Frais ')+p.fee+' TEST'
 $('cert').textContent=tr('Block ','Bloc ')+p.height+' · '+p.signed+tr(' validator signatures',' signatures de validation')
 $('ref').textContent=p.id+' · '+p.settlement+(p.cid?' · '+p.cid:'')
 $('check').hidden=ok
}
function draw(){
 document.documentElement.lang=fr?'fr':'en'
 $('lang').textContent=fr?'EN':'FR'
 document.querySelectorAll('[data-i]').forEach(el=>el.textContent=t(el.dataset.i))
 say(msg)
 if(receipt)showProof(receipt,checking)
 $('home').hidden=readonly
 $('resume').hidden=busy||readonly||(!pending&&msg!=='fail'&&msg!=='stuck')
 if(!pending)$('resume').textContent=t('retry')
 $('pendingid').textContent=pending?.id?t('pending')+' · '+pending.id:''
 if(!view)return
 $('balance').textContent=view.balance;$('account').textContent=view.address
 $('expiry').textContent=tr('Temporary chain · Until ','Chaîne temporaire · Jusqu’à ')+new Date(cfg.expiry).toLocaleTimeString(fr?'fr-CA':'en-CA',{hour:'2-digit',minute:'2-digit',timeZoneName:'short'})
 $('get').disabled=busy||view.known||!!pending
 $('pay').disabled=busy||!!pending||!view.known||view.balance<=view.fee
 $('pay').classList.toggle('emphasis',!$('pay').disabled)
 $('receive').disabled=!view.known
 $('dest').textContent=view.address
 $('backup').disabled=busy&&!pending?.id;$('refresh').disabled=busy
 $('restore').disabled=busy||view.known||!!pending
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
  detail.textContent=t('final')+' · #'+p.height;l.append(detail)
  r.textContent=(incoming?'+':'−')+p.amount+' TEST'+(grant?'':'  ›')
  b.append(l,r)
  if(!grant){b.disabled=busy;b.onclick=()=>{showProof(p);$('proof').scrollIntoView({block:'nearest'})}}
  events.append(b)
 }
 if(!view.activity.length)events.textContent=t('empty')
 $('stats').textContent='TEST · #'+view.height+' · Nonce '+view.nonce+' · IPFS '+bytes+' B · WebSocket ↓ '+channel.rx+' ↑ '+channel.tx+' B · '+root+' · '+cfg.pins.chain
 cost()
}
async function read(cid,fresh=false){
 const result=await fetchParts(location.origin,cid,undefined,fresh?new Map():memo)
 bytes+=result.bytes;return result.parts
}
async function sync(cid){
 if(!cid)cid=await channel.find('current',null,null,35000)
 const prior=await store('anchor')
 if(cid!==root||prior?.height!==view?.height){
  const next=await worker('sync_wallet',await read(cid),cfg.pins,prior)
  await store('anchor',{height:next.height,tip:next.tip})
  root=cid;view=next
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
  if(pending.lookupOnly){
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
 await worker('open_wallet',await read(cfg.pins.cid),cfg.pins)
 root=null;await sync()
 if(pending){try{await resume()}catch{say('stuck')}}
 else if(msg==='start')say(view.known?'':'ready')
}
async function verify(p){
 if(!p||busy)return
 busy=true;draw();say('verifying')
 try{
  const cid=p.cid||await channel.find(p.id,null,null,35000)
  const checked=await worker('check_receipt',await read(cid,true),cfg.pins,p.id)
  allow(checked.id===p.id&&(!p.settlement||p.settlement===checked.settlement))
  showProof({...checked,cid},true);say('checked')
 }catch{say('missing')}finally{busy=false;draw()}
}
async function copy(value){
 try{await navigator.clipboard.writeText(value);say('copied')}catch{window.prompt(tr('Copy','Copier'),value)}
}
$('get').onclick=()=>run(async()=>{
 say('start');await sync();if(view.known||pending)return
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
 if(pending||nonce!==view.nonce||!view.accounts.includes(dest)||!Number.isSafeInteger(n)||n<=0||n+view.fee>view.balance||dest===view.address){say(pending?'stuck':'');return}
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
$('link').onclick=()=>copy(location.origin+'/#view/'+cfg.room+'/'+receipt.id)
$('lang').onclick=()=>{fr=!fr;draw()}
async function codeFor(seed,id=''){
 const s=hex(seed)+(id?'-'+id:'')
 return 'TEST-'+s+'-'+(await shaHex(enc.encode(cfg.pins.chain+s))).slice(0,12)
}
$('backup').onclick=async()=>{
 try{
 const seed=await unlock();$('code').value=await codeFor(seed,pending&&!pending.grant?pending.id:'');seed.fill(0)
 $('code').type='text';$('code').select();setTimeout(hideCode,45000)
 }catch{hideCode();say('fail')}
}
function hideCode(){$('code').value='';$('code').type='password'}
$('recovery').ontoggle=()=>{if(!$('recovery').open)hideCode()}
$('restore').onclick=()=>run(async()=>{
 const code=$('code').value.trim();hideCode()
 if(view.known||pending||!/^TEST-[a-f0-9]{64}-(?:[a-f0-9]{64}-)?[a-f0-9]{12}$/.test(code))return say('invalid')
 const seed=unhex(code.split('-')[1])
 const id=code.split('-').length===4?code.split('-')[2]:''
 if(await codeFor(seed,id)!==code){seed.fill(0);return say('invalid')}
 const old=slot
 slot=cfg.pins.chain+':restore:'+hex(random(8))
 try{
  await vault(seed);await open()
  allow(view.known)
  if(id&&!view.activity.some(x=>x.id===id)){
   await store('pending',{id,lookupOnly:true},'add')
   pending={id,lookupOnly:true}
  }
  await storePointer(slot);say(pending?'stuck':'saved')
 }catch{
  slot=old;await open();say('invalid')
 }
})
let storePointer
async function boot(){
 draw()
 const raw=await (await fetch('session.json',{cache:'no-store'})).arrayBuffer()
 allow(await shaHex(raw)===scope)
 cfg=JSON.parse(new TextDecoder().decode(raw))
 allow(cfg.expiry>Date.now()&&cfg.pins.height===1&&cfg.source==='e555d866a85fbebf918fcf0761ec62bbf0dba388'&&cfg.launch==='pq-only-valueless-v1'&&cfg.rounds==='standard-dual-pq-rounds-v2'&&cfg.providers[0]===location.origin&&cfg.relays[0]===location.origin)
 if(readonly){worker=role();busy=false;await verify({id:shared[2],cid:shared[1]});return}
 channel=subscribe(cfg);channel.onqueued=id=>{if(pending?.id===id)say('waiting')}
 db=await new Promise((ok,no)=>{
  const req=indexedDB.open('join-test-wallet-v1',1)
  req.onupgradeneeded=()=>req.result.createObjectStore('keys')
  req.onsuccess=()=>ok(req.result);req.onerror=no
 })
 const base=cfg.pins.chain+':'+(sessionStorage.getItem('join-wallet')||'primary')
 slot=base;storePointer=async value=>{const active=slot;slot=base;try{await store('pointer',value)}finally{slot=active}}
 slot=await store('pointer')||base
 await access(async()=>{
  if(!await store('vault')){
   allow(!await store('anchor')&&!await store('pending'))
   await vault(random(32))
  }
  await open()
 })
 busy=false;draw()
 setInterval(()=>{if(!document.hidden&&!busy&&view&&Date.now()<cfg.expiry)run(async()=>{await sync();if(pending)say('stuck')})},24000)
 document.addEventListener('visibilitychange',()=>{if(document.hidden)hideCode();else if(!busy&&Date.now()<cfg.expiry)$('resume').click()})
 setTimeout(()=>{busy=true;channel.close();worker.close();say('closed');draw()},Math.max(0,cfg.expiry-Date.now()))
}
boot().catch(()=>{busy=false;say(cfg?.expiry<Date.now()?'closed':'fail');draw();$('resume').onclick=()=>location.reload()})
