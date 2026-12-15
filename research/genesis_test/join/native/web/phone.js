'use strict'
const $=id=>document.getElementById(id)
let fr=navigator.language.startsWith('fr')
const tr=(en,frText)=>fr?frText:en
const metrics={entry:performance.now(),timeOrigin:performance.timeOrigin,ipfs:0,wsDown:0,wsUp:0}
const scope=/\/v\/([a-f0-9]{64})\/$/.exec(location.pathname)?.[1]
if(scope){
 const prep=JSON.parse(sessionStorage.getItem('join-load')||'null')
 if(prep&&performance.getEntriesByType('navigation')[0]?.type!=='reload')
   Object.assign(metrics,{appBytes:prep.bytes,usableMs:Date.now()-prep.started})
}
const copy={
 returning:['Already sent? Open your saved payment or receipt link. Don’t send again.','Déjà envoyé ? Ouvrez votre lien de paiement ou de reçu. Ne renvoyez rien.'],
 storage:['Payment paused. Reopen this invitation to check the original payment. Do not send again.','Paiement suspendu. Rouvrez cette invitation pour vérifier le paiement initial. Ne renvoyez rien.'],
 get:['Get TEST','Obtenir des TEST'],send:['Send','Envoyer'],verify:['Verify','Vérifier'],
 intro:['Try a payment','Essayer un paiement'],
 sub:['Start with 100 TEST in this tab.','Commencez avec 100 TEST dans cet onglet.'],
 balance:['Your balance','Votre solde'],to:['Send to','Destinataire'],amount:['Amount','Montant'],
 check:['Verify receipt','Vérifier le reçu'],copy:['Copy link','Copier le lien'],
 note:['TEST has no cash value.','Les TEST n’ont aucune valeur monétaire.'],
 network:['Network & tools','Réseau et outils'],operator:['Inspect history or run local validators','Historique et validateurs locaux'],
 retry:['Try again','Réessayer'],verified:['✓ Receipt verified','✓ Reçu vérifié'],
 absent:['Wallet unavailable. A saved payment or receipt link can still recover its public record. Do not send again.','Portefeuille indisponible. Un lien de paiement ou de reçu conservé permet de retrouver la preuve publique. Ne renvoyez rien.'],
 off:['This trial is offline.','Cet essai est hors ligne.'],
 preparing:['Checking the network…','Vérification du réseau…'],
 funding:['Getting your TEST…','Obtention de vos TEST…'],
 sending:['Sending…','Envoi…'],pending:['Pending','En attente'],final:['Finalized','Finalisé'],
 verifyWait:['Checking receipt…','Vérification du reçu…'],
 bad:['Receipt unavailable','Reçu indisponible'],
 unavailable:['The payment could not be verified.','Impossible de vérifier le paiement.'],
 later:['Waiting for a certificate. Check again without resending.','En attente du certificat. Vérifiez à nouveau sans renvoyer.'],
 copied:['Link copied','Lien copié'],manual:['Select and copy the link below.','Sélectionnez et copiez le lien ci-dessous.'],
 open:['Keep this tab open to use your TEST.','Gardez cet onglet ouvert pour utiliser vos TEST.'],
 recipient:['Test recipient','Destinataire TEST'],lost:['Connection interrupted. Check the payment before trying again.','Connexion interrompue. Vérifiez le paiement avant de réessayer.']
}
const t=k=>tr(...copy[k])
let cfg,reader,channel,proof,terms,txid,rootCID,paid,recipient,amount,balance,shared=false
let stage='welcome',state='',message='',busy=false,verified=false,retry=null,stats=''
const destinations=id=>id==='recipient'?t('recipient'):id
const safe=/^[a-zA-Z0-9_-]{1,64}$/
function updateCost(){
 const n=Number($('amount').value),fee=terms.fee
 const valid=/^[1-9][0-9]*$/.test($('amount').value)&&n+fee<=balance
 $('cost').textContent=valid?tr('Fee '+fee+' TEST · Total '+(n+fee)+' TEST','Frais de '+fee+' TEST · Total de '+(n+fee)+' TEST'):
   tr('Enter 1 to '+(balance-fee)+' TEST.','Entrez de 1 à '+(balance-fee)+' TEST.')
 $('send').textContent=busy?t('sending'):t('send')+(valid?' '+n+' TEST':'')
 $('send').disabled=busy||!valid
 $('to').disabled=$('amount').disabled=busy
}
function draw(){
 document.documentElement.lang=fr?'fr':'en'
 $('lang').textContent=fr?'EN':'FR'
 $('lang').ariaLabel=fr?'English':'Français'
 document.querySelectorAll('[data-i]').forEach(e=>e.textContent=t(e.dataset.i))
 const step=stage==='welcome'?0:stage==='form'||state==='pending'?1:2
 ;['one','two','three'].forEach((id,i)=>{
   $(id).classList.toggle('past',i<step)
   if(i===step)$(id).setAttribute('aria-current','step');else $(id).removeAttribute('aria-current')
 })
 for(const k of ['welcome','form','payment'])$(k).hidden=stage!==k
 $('get').disabled=busy||!!retry||message==='absent'||message==='storage'
 if(busy&&stage==='welcome')$('get').textContent=t(proof?'funding':'preparing')
 if(stage==='form'){
   $('funds').textContent=balance+' TEST'
   for(const opt of $('to').options)opt.textContent=destinations(opt.value)
   updateCost()
 }
 const final=state==='final'
 $('outcome').textContent=state?t(state):''
 $('symbol').className=final?'':state==='bad'?'alert':'wait'
 $('symbol').textContent=final?'✓':state==='bad'?'!':'···'
 $('sum').textContent=amount?amount+' TEST':''
 $('who').textContent=recipient?tr('To ','À ')+destinations(recipient)+(paid?' · '+tr('Fee ','Frais ')+paid.fee+' TEST':''):''
 $('actions').hidden=!final
 $('verify').hidden=verified
 $('verify').disabled=busy
 if(busy)$('verify').textContent=t('verifyWait')
 $('proof').hidden=!verified
 if(verified)$('details').textContent=tr('Block ','Bloc ')+paid.height+' · '+paid.signed+tr(' validator signatures',' signatures de validation')
 $('message').textContent=message?t(message):''
 $('retry').hidden=!retry||busy
 $('connection').textContent=cfg?tr('Browser peers · IPFS recovery','Pairs du navigateur · Récupération IPFS'):t('off')
 $('stats').textContent=stats
 $('privacy').textContent=tr('Direct peers may see your network address and the public data you request.','Les pairs directs peuvent voir votre adresse réseau et les données publiques demandées.')
 $('direct').hidden=!cfg?.direct
 $('direct').textContent=directPeer?tr('Disable direct peers','Désactiver les connexions directes'):tr('Enable direct peers','Activer les connexions directes')
 $('identity').textContent=paid?'ID · '+txid+' · '+tr('Receipt','Reçu')+' · '+paid.settlement:''
}
function fail(msg,action){
 busy=false;message=msg;retry=action
 if(stage==='payment'&&state!=='pending'&&state!=='final')state='bad'
 draw()
}
function transport(endpoint){
 const url=new URL(endpoint)
 if(url.username||url.password||url.search||url.hash||url.pathname!=='/'||
    (url.protocol!=='https:'&&!(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname))))throw Error('Private route required')
 return url.origin
}
async function config(){
 const res=await fetch('session.json',{cache:'no-store',redirect:'error',credentials:'omit'})
 if(!res.ok)throw Error('Trial unavailable')
 const raw=await res.arrayBuffer()
 if(scope&&await shaHex(raw)!==scope)throw Error('Commission mismatch')
 const obj=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw))
 if(!['field-1','join-native-session-1'].includes(obj.format)||!Number.isInteger(obj.pins.height)||obj.pins.height<1)throw Error('Trial pins')
 if(obj.format==='field-1'){
   if(!scope)throw Error('Missing commission')
   obj.relays.forEach(endpoint);obj.providers.forEach(endpoint)
   if(obj.providers.length<2||obj.relays.length<2)throw Error('Route set')
 }else obj.provider=transport(obj.provider)
 return obj
}
const encode=v=>new TextEncoder().encode(v)
function canonical(v){
 if(Array.isArray(v))return '['+v.map(canonical).join(',')+']'
 if(v&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}'
 return JSON.stringify(v)
}
async function append(seal,checkpoint){
 for(const [key,data] of [['seals',seal],['checkpoints',checkpoint]]){
   const raw=canonical(data)
   proof.parts[key].push(raw)
   proof.root[key].push(await rawCID(encode(raw)))
 }
 return rawCID(encode(canonical(proof.root)))
}
function closeBus(){
 if(channel?.rx!==undefined){
   metrics.wsDown+=channel.rx;metrics.wsUp+=channel.tx
   stats=metrics.ipfs+' B IPFS · ↓ '+metrics.wsDown+' B · ↑ '+metrics.wsUp+' B WebSocket'
 }
 channel?.close();channel=null
}
async function fieldFund(){
 enablePeers(cfg,"observer")
 const historic=await readFromAny(cfg.providers,cfg.pins.cid,cfg.pins.height)
 metrics.ipfs+=historic.bytes
 const rows=await reader('recover',historic.parts,cfg.pins)
 if(!historic.parts.receipts||!rows.at(-1).settlements.length||
    canonical(rows.at(-1).ids)!==canonical(cfg.pins.ids))throw Error('Missing prior receipt')
 await retainHistory(historic)
 metrics.recovered=performance.now()
 proof=historic
 terms=await reader('terms')
 draw()
 channel=subscribe(cfg)
 await channel.connected()
 const latest=await channel.find('current',null,null,15000)
 if(latest!==cfg.pins.cid){
   const extension=await readFromAny(cfg.providers,latest)
   metrics.ipfs+=extension.bytes
   await reader('refresh',extension.parts)
   await retainHistory(extension)
 }
 const request=await reader('grant')
 const id=await shaHex(enc.encode(canon(request.body)))
 const cid=await channel.find(id,'request',request)
 proof=await readFromAny(cfg.providers,cid)
 metrics.ipfs+=proof.bytes
 balance=await reader('check_grant',proof.parts,cfg.pins,request.body)
 await retainHistory(proof)
 metrics.funded=performance.now()
 closeBus()
}
async function fieldSend(item){
 channel=subscribe(cfg)
 await channel.connected()
 rootCID=await channel.find(txid,'intent',item)
 proof=await readFromAny(cfg.providers,rootCID)
 metrics.ipfs+=proof.bytes
 reader.close()
 const observer=role()
 try{
   paid=await observer('receipt',proof.parts,cfg.pins,txid)
   if(paid.id!==txid||paid.amount!==amount||paid.to!==recipient)throw Error('Mismatched receipt')
 }finally{observer.close()}
 await retainHistory(proof)
 metrics.finalized=performance.now()
 closeBus()
}
async function fund(){
 if(busy)return
 busy=true;message='';retry=null;draw()
 try{
   cfg=await config()
   reader=role()
   if(cfg.format==='field-1')await fieldFund()
   else{
   proof=await recover(reader,cfg.provider,cfg.pins)
   stats=proof.bytes+' B · '+proof.ms+' ms'
   terms=await reader('terms')
   draw()
   channel=await socket(cfg.provider.replace(/^http/,'ws')+'/mesh')
   channel.send('policy',await reader('create'))
   const body=await channel.take('offer')
   channel.send('consent',await reader('consent',body))
   const [registration,seal,cp]=await channel.take('funded')
   if(canonical(registration.body)!==canonical(body))throw Error('Wrong account')
   const result=await reader('include',seal,cp,registration)
   balance=result.balance
   await append(seal,cp)
   }
   $('to').replaceChildren(...terms.recipients.map(id=>new Option(destinations(id),id)))
   stage='form';busy=false;message='open';draw()
 }catch{
   channel?.close();reader?.close()
   fail(cfg?'absent':'off',cfg?null:()=>location.reload())
   if(cfg)$('get').disabled=true
 }
}
function share(path){
 if(!scope)return route(path)
 const url=new URL('../../',location.href)
 url.hash=scope+'/'+path
 return url.href
}
function route(path){
 const url=new URL('./',location.href)
 url.hash=path
 return url.href
}
async function send(){
 if(busy||$('send').disabled)return
 amount=Number($('amount').value);recipient=$('to').value
 if(!terms.recipients.includes(recipient)||!Number.isSafeInteger(amount)||amount<1||amount+terms.fee>balance)return
 busy=true;message='';draw()
 try{
   const item=await reader('send',recipient,amount)
   txid=await reader('identify',item)
   if(scope){
     try{await reservePayment(scope,cfg.pins.chain,txid,item)}
     catch{
       reader.close();stage='payment';state='bad'
       fail('storage',()=>location.reload())
       return
     }
   }
   history.replaceState(null,'',route('payment/'+txid))
   state='pending';stage='payment';draw()
   metrics.intent=performance.now()
   if(cfg.format==='field-1')await fieldSend(item)
   else{
   channel.send('payment',item)
   const [seal,cp]=await channel.take('settled')
   const result=await reader('include',seal,cp,item)
   if(result.id!==txid)throw Error('Wrong payment')
   rootCID=await append(seal,cp)
   paid={...result,fee:terms.fee}
   }
   history.replaceState(null,'',route('receipt/'+rootCID+'/'+txid))
   await rememberReceipt(scope,txid,rootCID)
   state='final';busy=false;draw()
 }catch{fail(txid?'later':'lost',()=>location.reload())}
 finally{channel?.close();reader?.close()}
}
async function verify(){
 if(busy)return
 busy=true;retry=null;message='';draw()
 const check=role()
 try{
   if(!cfg)cfg=await config()
   if(!directPeer&&cfg.format==='field-1')enablePeers(cfg,'observer')
   let cid=rootCID||cfg.latest
   if(!cid&&scope){
     const local=await paymentSlot(scope).catch(()=>null)
     if(local?.id===txid&&/^bafkrei[a-z2-7]{52}$/.test(local.cid))cid=local.cid
   }
   if(!cid&&cfg.format==='field-1'){
     channel=subscribe(cfg)
     try{
       await channel.connected()
       // Retry only the exact already-authorized public envelope, after a lookup.
       const item=await storedIntent(scope,cfg.pins.chain,txid).catch(()=>null)
       if(!item){message='absent';draw()}
       channel.send('lookup',txid)
       await delay(1200)
       cid=await channel.find(txid,item?'intent':null,item,60000)
     }
     finally{closeBus()}
   }
   if(!cid)throw Error('Not available yet')
   let parts=proof?.parts
   if(!parts){
     const start=performance.now()
     const fetched=cfg.format==='field-1'?await readFromAny(cfg.providers,cid):await fetchParts(cfg.provider,cid)
     metrics.ipfs+=fetched.bytes
     proof=fetched;parts=fetched.parts
     stats=fetched.bytes+' B · '+Math.round(performance.now()-start)+' ms'
   }
   const row=await check('receipt',parts,cfg.pins,txid)
   if(!safe.test(row.to)||row.id!==txid||paid&&row.settlement!==paid.settlement)throw Error('Different receipt')
   await retainHistory(proof)
   metrics.verified=performance.now()
   message='';paid=row;amount=row.amount;recipient=row.to;verified=true;rootCID=cid
   history.replaceState(null,'',route('receipt/'+rootCID+'/'+txid))
   await rememberReceipt(scope,txid,rootCID)
   state='final';busy=false;draw()
 }catch{
   if(!rootCID)cfg=null
   fail(state==='pending'?(message==='absent'?'absent':'later'):'unavailable',state==='final'?null:verify)
 }finally{check.close()}
}
async function copyLink(){
 if(state!=='final'||!rootCID||!txid)return
 const link=share('receipt/'+rootCID+'/'+txid)
 try{await navigator.clipboard.writeText(link);message='copied'}
 catch{$('fallback').hidden=false;$('fallback').value=link;$('fallback').select();message='manual'}
 draw()
}
$('lang').onclick=()=>{fr=!fr;draw()}
$('get').onclick=fund
$('send').onclick=send
$('amount').oninput=updateCost
$('verify').onclick=verify
$('copy').onclick=copyLink
$('retry').onclick=()=>retry?.()
addEventListener('pageshow',e=>{if(e.persisted&&state==='pending')location.reload()})
document.addEventListener('visibilitychange',()=>{
 if(!document.hidden&&state==='pending'&&!busy)verify()
})
addEventListener('hashchange',()=>location.reload())
async function resume(){
 if(scope&&!location.hash){
   busy=true;draw()
   try{
     const saved=await paymentSlot(scope)
     if(saved!==undefined){
       if(!/^[a-f0-9]{64}$/.test(saved?.id)||saved.cid!==undefined&&!/^bafkrei[a-z2-7]{52}$/.test(saved.cid))throw Error('Unreadable payment record')
       const path=saved.cid?'receipt/'+saved.cid+'/'+saved.id:'payment/'+saved.id
       history.replaceState(null,'',route(path))
     }
   }catch{
     busy=false;message='storage';retry=()=>location.reload();draw()
     return
   }
   busy=false
 }
 if(location.hash){
 stage='payment'
 const receipt=/^#receipt\/(bafkrei[a-z2-7]{52})\/([a-f0-9]{64})$/.exec(location.hash)
 const pending=/^#payment\/([a-f0-9]{64})$/.exec(location.hash)
 if(receipt||pending){
   shared=true;rootCID=receipt?.[1];txid=receipt?.[2]||pending[1]
   state=receipt?'verifyWait':'pending';verify()
 }else{state='bad';message='absent'}
 }
 draw()
}
resume()

$('direct').onclick=()=>{
 if(directPeer){
   directPeer.close();directPeer=null;sessionStorage.setItem('direct','off')
 }else{sessionStorage.removeItem('direct');enablePeers(cfg,'observer')}
 draw()
}
document.querySelector('details').ontoggle=async()=>{
 const report=await directPeer?.report()
 $('path').textContent=report?.selected.some(p=>p.path==='direct')?tr('Direct peer connected','Pair direct connecté'):tr('Relay or IPFS','Relais ou IPFS')
}
