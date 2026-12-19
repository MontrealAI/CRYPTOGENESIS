import { makeWords, deriveKeys } from './keys.mjs'
import { verifyProfile, verifyCheckpoint, verifyWitness, freshCheckpoint } from './checkpoint.mjs'
import { verifySettlement, transactionPattern } from './settlement.mjs'
import { dualKeys, verifyQuorum } from './authority.mjs'
import { integer, canonical, check, fields, matches, accountPattern, commitmentPattern, parseWire, transcript, shaHex, encode, digest } from './wire.mjs'
import { receivingCard, address, reviewRegistration, authorizeRegistration,
  reviewTransfer, authorizeTransfer, findAccount } from './wallet.mjs'

const $ = id => document.getElementById(id)
const fr = document.documentElement.lang === 'fr'
const t = (en, french) => fr ? french : en
const now = () => BigInt(Math.floor(Date.now()/1000))
const pin = document.querySelector('meta[name=profile]').content
const primary = document.querySelector('meta[name=gateway]').content
const alternate = document.querySelector('meta[name=alternate]')?.content
const site = document.querySelector('meta[name=wallet-origin]')?.content
let gateway=primary, gatewayTimer
const first = document.querySelector('meta[name=first]').content
const anchorHash = document.querySelector('meta[name=checkpoint]')?.content
const storeKey = 'sovereign-test:head:'+new URL('.',location.href).pathname
let anchor, savedAtOpen, seenRecord=false
const pending = t('Pending · Finality unverified.','En attente · Finalité non vérifiée.')
const labels = {
  lang: ['Français','English'],
  scope: ['PRIVATE TEST · NO MONETARY VALUE','TEST PRIVÉ · SANS VALEUR MONÉTAIRE'],
  title: ['Your first TEST payment','Votre premier paiement TEST'],
  create: ['Create a TEST wallet','Créer un portefeuille TEST'],
  restore: ['Recover a TEST wallet','Récupérer un portefeuille TEST'],
  warning: ['Only use the TEST code from this network.','Utilisez uniquement le code TEST de ce réseau.'],
  recover: ['Recover','Récupérer'],
  save: ['Save this private TEST code offline before leaving. Never share it.',
    'Conservez ce code TEST privé hors ligne avant de quitter. Ne le communiquez jamais.'],
  mine: ['Your address','Votre adresse'],
  fund: ['Get 100 TEST','Obtenir 100 TEST'],
  refresh: ['Check balance','Vérifier le solde'],
  payee: ['Recipient · use the demo address or paste a funded TEST address',
    'Destinataire · adresse de démonstration ou adresse TEST déjà financée'],
  quantity: ['Amount in TEST · fee 9 TEST','Montant en TEST · frais de 9 TEST'],
  send: ['Review payment','Vérifier le paiement'],
  retry: ['Retry the same request','Réessayer la même demande'],
  proof: ['Proof (JSON)','Preuve (JSON)'],
  share: ['Receipt link','Lien du reçu'],
  meaning: ['This browser checked inclusion in the block, validator certificates and seat changes through a fresh witnessed checkpoint. Full ledger verification requires offline replay.',
    'Ce navigateur a vérifié la transaction dans son bloc, les certificats et les changements de validateurs jusqu’au dernier point de contrôle attesté. La vérification complète du registre exige une relecture hors ligne.'],
  details: ['TEST chain and profile pin','Chaîne TEST et empreinte du profil'],
  policy: ['Valueless TEST. One grant per address, subject to daily availability. No rewards, SOV conversion or validator admission.',
    'TEST sans valeur. Un versement par adresse, sous réserve du plafond quotidien. Aucune récompense, conversion en SOV ou admission de validateurs.']
}
for(const [id, pair] of Object.entries(labels)) $(id).textContent=t(...pair)
$('lang').href=(fr?'./index.html':'./fr.html')+location.hash
document.title=t('TEST wallet','Portefeuille TEST')+' · SOVEREIGN Ω'
function element(tag,id,text){
  const node=document.createElement(tag)
  node.id=id
  node.textContent=text
  return node
}
const steps=element('ol','steps','')
for(const [i,step] of (fr?['Sauvegarder','Obtenir des TEST','Payer et vérifier']:
  ['Back up','Get free TEST','Pay and verify']).entries()){
  const item=element('li','step'+i,step)
  item.prepend(element('span','num'+i,String(i+1)))
  steps.append(item)
}
$('title').after(steps)
for(const id of ['secret','to']){
  $(id).autocapitalize='none'
  $(id).setAttribute('autocorrect','off')
}
$('secret').translate=false
$('words').translate=false
$('refresh').className='secondary'
const copyStatus=element('div','copyStatus','')
copyStatus.setAttribute('role','status')
$('state').after(copyStatus)
function copyControl(after,id,label,value){
  const button=element('button',id,label)
  button.className='secondary'
  button.onclick=async()=>{
    try{
      await navigator.clipboard.writeText(value())
      copyStatus.textContent=t('Copied.','Copié.')
    }catch{
      copyStatus.textContent=t('Select and copy manually.','Sélectionnez et copiez manuellement.')
    }
    button.after(copyStatus)
  }
  $(after).after(button)
}
copyControl('address','copyAddress',t('Copy address','Copier l’adresse'),()=>$('address').value)
$('share').before(element('p','disclose',t('Optional link · The public ID lets anyone see addresses, amount, fee and block.',
  'Lien facultatif · L’identifiant public révèle les adresses, le montant, les frais et le bloc.')))
copyControl('proof','copyReceipt',t('Copy receipt link','Copier le lien du reçu'),()=>$('share').href)
const technical=element('details','technical','')
$('block').before(technical)
technical.append(element('summary','expand',t('Transaction and block','Transaction et bloc')),$('block'))
// Keep only the certified prefix already read for this receipt. No extra relay calls.
// The optional export limit never changes payment admission or wallet verification.
const limit=16*1024*1024
function collection(){
  let lines=[], size=0
  return {
    add(value){
      if(!lines)return
      try{
        const line=canonical(value)+'\n'
        size+=encode(line).length
        if(size>limit)lines=null
        else lines.push(line)
      }catch{lines=null}
    },
    finish(id,height,through,isJob){
      if(!lines || through>16384n)return null
      try{
        const body=lines.join('')
        const m={format:isJob?'sovereign.test.job.v1':'sovereign.test.payment.v1',verifier:isJob?'job-v1':'payment-v1',chain:net.chain,anchor:anchorHash,
          id,height,through,receipt:shaHex(encode(lines[0].slice(0,-1))),sha256:shaHex(encode(body))}
        const header=canonical(m)+'\n'
        if(encode(header).length+size>limit)return null
        return new Blob([header,body],{type:'application/octet-stream'})
      }catch{return null}
    }
  }
}
const take=element('details','take','')
const fileLink=element('a','savePayment',t('Save this payment','Enregistrer ce paiement'))
const exportNote=element('p','exportNote','')
const trustLink=element('a','saveTrust',t('Save checkpoint','Enregistrer le point de contrôle'))
const verifierLink=element('a','saveVerifier',t('Save offline verifier','Enregistrer le vérificateur'))
trustLink.href='./trust.json'
trustLink.download='trust.json'
verifierLink.href='./verify-payment.html'
verifierLink.download='verify-payment.html'
take.append(element('summary','takeTitle',t('Take the proof with you','Emportez la preuve')),
  element('p','preview',t('The receipt includes public TEST history through this check, including addresses, amounts, fees, times, public keys and signatures. Anyone with it can read that history. No private code or device data.',
  'Le reçu comprend l’historique TEST public jusqu’à cette vérification, dont les adresses, montants, frais, heures, clés publiques et signatures. Toute personne qui le reçoit peut le lire. Aucun code secret ni renseignement sur l’appareil.')),
  exportNote,fileLink,element('p','keep',t('Keep these two files once per network. Match their SHA-256 hashes against independent operator records. To compare after a seat change, check this ID again and save a second copy.',
  'Conservez ces deux fichiers pour chaque réseau. Comparez leurs empreintes SHA-256 avec les références indépendantes de l’exploitant. Après la relève, revérifiez cet identifiant et enregistrez une deuxième copie.')),
  trustLink,verifierLink)
$('receipt').append(take)
let receiptURL
function clearPayment(){
  take.hidden=true
  take.open=false
  if(receiptURL)URL.revokeObjectURL(receiptURL)
  receiptURL=null
  fileLink.removeAttribute('href')
}
function offerPayment(blob,id,height){
  clearPayment()
  take.hidden=false
  fileLink.hidden=true
  exportNote.textContent=t('Portable copy unavailable. Use the full archive replay.','Copie indisponible. Rejouez l’archive complète.')
  if(!blob)return
  try{
    receiptURL=URL.createObjectURL(blob)
    fileLink.href=receiptURL
    fileLink.download='TEST-'+id.slice(0,12)+'-h'+height+'.jsonl'
    fileLink.hidden=false
    exportNote.textContent='TEST · '+(blob.size/1048576).toFixed(2)+t(' MiB',' Mio')
  }catch{ /* A device download failure does not change certified inclusion. */ }
}
clearPayment()

// Keep the full public TEST address and total visible before local signing.
function confirmPayment(to,amount,available){
  return new Promise(resolve=>{
    const dialog=element('dialog','review','')
    dialog.setAttribute('aria-labelledby','reviewTitle')
    const cancel=element('button','cancel',t('Cancel','Annuler'))
    const confirm=element('button','confirm',t('Sign and send','Signer et envoyer'))
    cancel.className='secondary'
    cancel.onclick=()=>dialog.close()
    confirm.onclick=()=>dialog.close('confirmed')
    dialog.append(element('h2','reviewTitle',t('Review payment','Vérifier le paiement')),
      element('p','destination',t('Recipient','Destinataire')+(to===address(net.chain,'recipient')?t(' · Demo',' · Démo'):'')),
      element('code','target',to),element('p','debit',amount+' TEST + 9 TEST '+t('fee','de frais')),
      element('strong','total','Total · '+(amount+9n)+' TEST'),
      element('p','remaining',t('Balance after payment','Solde après le paiement')+' · '+(available-amount-9n)+' TEST'),
      element('p','testOnly',t('No monetary value.','Sans valeur monétaire.')),cancel,confirm)
    dialog.onclose=()=>{
      dialog.remove()
      resolve(dialog.returnValue==='confirmed')
    }
    document.body.append(dialog)
    dialog.showModal()
  })
}
let busy=false, changed=false
let net, keys, card, slot, previous, balanceUntil, balanceTimer
function showBalance(cp){
  balanceUntil=cp.statement.valid_until
  clearTimeout(balanceTimer)
  $('balance').textContent=cp.accounts[card.account].balance+' TEST'
  balanceTimer=setTimeout(expire,Number(balanceUntil)*1000-Date.now()+1)
}
function backupReady(){
  return !$('saved') || $('saved').checked
}
function controls(){
  if(busy)return
  const waiting=Boolean(slot && localStorage.getItem(slot))
  $('retry').hidden=!waiting
  $('send').disabled=waiting || !backupReady() || !balanceUntil || now()>=balanceUntil
  $('fund').disabled=waiting || !backupReady() || gateway!==primary || grantsPaused
}
addEventListener('storage',event=>{
  if(slot && (event.key===slot || event.key===null))controls()
})
// A page load, an operator's intake report and certified progress are separate facts.
const strip=element('aside','network','')
const readings=element('div','readings','')
readings.setAttribute('role','status')
readings.setAttribute('aria-atomic','true')
const progress=element('div','progress',t('Chain · Not checked','Chaîne · Non vérifiée'))
const faucet=element('div','faucet','')
const access=element('div','access',t('Gateway · Not checked','Passerelle · Non vérifiée'))
const discovery=element('div','discovery',t(
  'Independent discovery · Unverified · No witnessed test',
  'Découverte indépendante · Non vérifiée · Aucun essai attesté'))
const stamp=()=>new Date().toISOString().slice(0,19).replace('T',' ')+' UTC'
let checkedHead='', checkedFaucet='', accessUntil=0
readings.append(access,progress,faucet,discovery)
function expireAccess(){
  if(accessUntil && (Date.now()>=accessUntil || document.hidden)){
    accessUntil=0
    access.textContent+=' · '+t('Stale','Périmé')
  }
}
let grantsPaused=false
function reach(endpoint,ok){
  if(endpoint!==gateway)return
  clearTimeout(gatewayTimer)
  const which=gateway===primary?t('Primary gateway','Passerelle principale'):t('Alternate gateway','Passerelle de secours')
  access.textContent=t('Wallet API · ','API du portefeuille · ')+which+(ok?t(' · Responded',' · Réponse reçue'):t(' · Unavailable',' · Indisponible'))+' · '+stamp()
  accessUntil=Date.now()+30000
  gatewayTimer=setTimeout(expireAccess,30001)
}
const update=element('button','update',t('Check status','Vérifier l’état'))
update.className='secondary'
const lookup=element('details','lookup','')
const tx=element('input','tx','')
tx.autocomplete='off'
tx.autocapitalize='none'
tx.spellcheck=false
tx.maxLength=65
const promptId=element('label','promptId',t('Public transaction ID · 64 characters','Identifiant public de transaction · 64 caractères'))
promptId.htmlFor='tx'
const inspect=element('button','inspect',t('Check receipt','Vérifier le reçu'))
lookup.append(element('summary','openProof',t('Verify a receipt','Vérifier un reçu')),promptId,tx,inspect)
strip.append(element('strong','loaded',t('TEST only · Page loaded','TEST seulement · Page chargée')),readings,update,lookup)
$('steps').after(strip)
let lastHead, headTimer, reportTimer, revision=0, reportUntil=0
function clearReport(){
  ++revision
  clearTimeout(reportTimer)
  const expired=reportUntil && Date.now()>=reportUntil
  reportUntil=0
  grantsPaused=gateway!==primary
  faucet.textContent=grantsPaused?t('Faucet paused · Payments only','Distributeur en pause · Paiements seulement'):
    t('Faucet · Unknown','Distributeur · État inconnu')
  if(!grantsPaused && checkedFaucet)faucet.textContent+=(expired?t(' · Stale',' · Périmé'):'')+' · '+checkedFaucet
  controls()
}
clearReport()
async function report(){
  clearReport()
  if(gateway!==primary)return
  const current=revision
  try{
    const result=await api('/availability')
    fields(result,['faucet','chain'])
    check(result.chain===net.chain)
    const state=new Map([
      ['paused',t('paused','en pause')],['limited',t('limit reached','plafond atteint')],
      ['accepting',t('accepting requests','demandes acceptées')]
    ]).get(result.faucet)
    check(state)
    if(current===revision && !document.hidden){
      grantsPaused=result.faucet!=='accepting'
      controls()
      checkedFaucet=stamp()
      faucet.textContent=t('Faucet reports · ','Distributeur déclaré · ')+state+' · '+checkedFaucet
      reportUntil=Date.now()+30000
      reportTimer=setTimeout(clearReport,30000)
    }
  }catch{
    if(current===revision){
      checkedFaucet=stamp()
      clearReport()
    }
  }
}
function showHead(note){
  const when=lastHead && new Date(Number(lastHead.issued_at)*1000).toISOString().replace('T',' ').slice(0,19)
  progress.textContent=t('Checkpoint · ','Point de contrôle · ')+(lastHead ? t('Locally verified #','Vérifié ici · nº ')+lastHead.height+
    ' · '+when+' UTC · ' : '')+note+
    (checkedHead?t(' · Checked ',' · Vérifié le ')+checkedHead:'')
}
function observed(head){
  const prior=lastHead
  lastHead=head
  checkedHead=stamp()
  showHead(!prior ? t('First reading','Première lecture') :
    head.height>prior.height ? t('Advanced since last check','Avancée depuis la dernière vérification') :
      t('Same height','Hauteur inchangée'))
  clearTimeout(headTimer)
  headTimer=setTimeout(expire,Number(head.valid_until)*1000-Date.now()+1)
}
function unavailable(){
  showHead(lastHead && now()>=lastHead.valid_until ?
    t('Stale checkpoint','Point de contrôle périmé') :
    t('Current progress unknown','Progression inconnue'))
}
update.onclick=()=>run(async()=>{
  stage='status'
  const bundle=await api('/head')
  const head=verifyWitness(net,bundle,now(),previous)
  await authority(head,bundle)
  previous=head
  $('state').textContent=t('Checkpoint verified here. No uptime guarantee.',
    'Point de contrôle vérifié ici. Disponibilité non garantie.')
  report()
})
inspect.onclick=()=>{
  stage='receipt'
  const id=tx.value.trim()
  if(!transactionPattern.test(id)){
    tx.setCustomValidity(t('Enter a 64-character transaction ID.','Entrez un identifiant de 64 caractères.'))
    tx.reportValidity()
    return
  }
  if(location.hash==='#'+id) followReceipt()
  else location.hash=id
}
tx.oninput=()=>{
  tx.setCustomValidity('')
  if(!$('receipt').hidden){
    clearPayment()
    $('receipt').hidden=true
    $('state').dataset.kind='checking'
    $('state').textContent=t('New entry · Not checked','Nouvelle saisie · Non vérifiée')
  }
}
addEventListener('offline',()=>{
  $('review')?.close()
  reach(gateway,false)
  clearReport()
  unavailable()
  balanceUntil=undefined
  $('balance').textContent='— TEST'
  controls()
  clearPayment(); $('receipt').hidden=true
  $('state').dataset.kind='error'
  $('state').textContent=t('Offline · Finality unavailable.','Hors ligne · Finalité indisponible.')
})

// Share the page budget across tabs and reloads on this wallet origin.
// Only request times are stored. They confer no authority over history.
// Reserve room for status, preflights and payment traffic at each edge.
async function pageSlot(endpoint,head){
  const key='sovereign-test:pages:'+endpoint
  for(;;){
    const delay=await navigator.locks.request(key,()=>{
      const at=Date.now()
      let times
      try{times=JSON.parse(localStorage.getItem(key))}catch{}
      if(!Array.isArray(times))times=[]
      times=times.filter(t=>Number.isSafeInteger(t) && t<=at && t>at-61000).sort((a,b)=>a-b)
      if(times.length>=136)return times[0]+61000-at
      localStorage.setItem(key,JSON.stringify([...times,at]))
      return 0
    })
    if(!delay)break
    await pauseRead(delay,head)
  }
  freshCheckpoint(net,head,now())
}
async function pauseRead(delay,head){
  check(navigator.onLine!==false,'unavailable')
  check(BigInt(Math.ceil((Date.now()+delay)/1000))<head.valid_until,'freshness')
  $('state').textContent=t('Checking history · Resuming automatically in ','Vérification de l’historique · Reprise automatique dans ')+Math.ceil(delay/1000)+' s'
  await new Promise(resolve=>setTimeout(resolve,delay))
  freshCheckpoint(net,head,now())
  check(navigator.onLine!==false,'unavailable')
}

async function api(path, body, scan, retried=false) {
  const endpoint=gateway
  if(scan)await pageSlot(endpoint,scan)
  const grant=path==='/fund'||path==='/quote'
  if(grant && endpoint!==primary)throw Error('paused')
  const request={credentials:'omit',redirect:'error',cache:'no-store',referrerPolicy:'no-referrer',
    ...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:canonical(body)}:{})}
  let response
  try{response=await fetch(endpoint+path,{...request,signal:AbortSignal.timeout(15000)})}catch{}
  if(!response || [502,503,504].includes(response.status)){
    reach(endpoint,false)
    // Advisory status cannot reroute a payment. Never resend a POST that
    // could have changed the ledger. Retry uses the durable original bytes.
    if(alternate && endpoint===primary && path!=='/availability' && navigator.onLine!==false){
      gateway=alternate
      accessUntil=0
      clearReport()
      access.textContent=t('Primary unavailable · Checking alternate','Passerelle principale indisponible · Vérification du secours')
      if(grant)throw Error('paused')
      if(path!=='/send')return api(path,body,scan,retried)
    }
    throw Error('unavailable')
  }
  reach(endpoint,response.ok)
  // Other clients can share the same IP. Keep the verified prefix in
  // this invocation and retry only this read, at most once per page.
  if(response.status===429 && scan && !body && !retried){
    await pauseRead(61000,scan)
    return api(path,body,scan,true)
  }
  if(response.status===429)throw Error('limit')
  check(response.ok)
  return parseWire(await response.text())
}
// An expired signed checkpoint may constrain the next read. Only the
// browser's current clock can authorize a new result.
function retained(){
  const raw=localStorage.getItem(storeKey)
  if(raw===null){
    check(!seenRecord)
    return anchor
  }
  const saved=parseWire(raw)
  fields(saved,['profile','checkpoint','bundle'])
  check(saved.profile===pin && saved.checkpoint===anchorHash)
  const at=saved.bundle.statement.issued_at
  check(at<=now())
  seenRecord=true
  return verifyWitness(net,saved.bundle,at,anchor)
}
async function remember(bundle,chain) {
  check(anchor)
  await navigator.locks.request(storeKey,()=>{
    const prior=retained()
    check(chain.get(prior.height)===prior.block_id)
    verifyWitness(net,bundle,now(),prior)
    localStorage.setItem(storeKey,canonical({profile:pin,checkpoint:anchorHash,bundle}))
    seenRecord=true
  })
}
async function view(packet) {
  const cp=verifyCheckpoint(net,packet,now(),previous)
  await authority(cp.statement,packet.checkpoint)
  previous=cp.statement
  return cp
}
async function balance() {
  const cp=await view(await api('/accounts',{accounts:[card.account]}))
  check(findAccount(cp,keys)===card.account)
  showBalance(cp)
  $('fund').hidden=true
}
// Only public, complete four-block pages. Neither a cursor nor a roster from
// disk is trusted. The signed floor remains in its original, separate store.
// Each IndexedDB commit survives independently of the tab or selected API.
const historyDB='sovereign-test:certified-pages:v1'
const cacheNotice=element('div','historyCache','')
readings.append(cacheNotice)
async function openPages(){
  const scope=[storeKey,pin,anchorHash]
  const db=await new Promise((resolve,reject)=>{
    const request=indexedDB.open(historyDB,1)
    request.onupgradeneeded=()=>request.result.createObjectStore('pages')
    request.onerror=()=>reject(request.error)
    request.onsuccess=()=>resolve(request.result)
  })
  db.onversionchange=()=>db.close()
  function access(end,mode,action){
    return new Promise((resolve,reject)=>{
      const tx=db.transaction('pages',mode)
      const request=action(tx.objectStore('pages'),[...scope,String(end)])
      tx.oncomplete=()=>resolve(request.result)
      tx.onabort=()=>reject(tx.error)
    })
  }
  return {
    get:end=>access(end,'readonly',(s,k)=>s.get(k)),
    put:(end,wire)=>access(end,'readwrite',(s,k)=>s.put(wire,k)),
    remove:end=>access(end,'readwrite',(s,k)=>s.delete(k)),
    close:()=>db.close()
  }
}
function storageWarning(){
  cacheNotice.textContent=t('Browser storage unavailable. Unsaved pages will need to be downloaded again.',
    'Stockage du navigateur indisponible. Les pages non enregistrées devront être téléchargées à nouveau.')
}

// Fast results are never persisted. Each entry belongs to this loaded
// application only. Bind every byte of the page AND the parent electorate.
// A new tab or process checks both signature families again from scratch.
let recentFinality=new Map()
async function pageIdentity(roster,wire){
  const input=encode(canonical(roster)+'\n'+wire)
  const sum=await crypto.subtle.digest('SHA-384',input)
  return String.fromCharCode(...new Uint8Array(sum))
}

// Parallelize only the independent certificate and digest computations.
// One outstanding page per worker. A worker cannot admit a new validator,
// change a checkpoint, publish a receipt, access signing state or select an API.
function certificatePool(height){
  const slots=[], cancel=new Set()
  const width=height>=32n && typeof Worker==='function' ?
    Math.min(8,Math.max(1,(navigator.hardwareConcurrency||2)-1)) : 0
  let url, cursor=0
  function run(roster,page,known){
    const i=cursor++%width
    if(known)return known
    if(slots[i]===undefined){
      try{
        url??=URL.createObjectURL(new Blob([FINALITY_SOURCE],{type:'text/javascript'}))
        slots[i]=new Worker(url)
      }catch{slots[i]=null}
    }
    const worker=slots[i]
    if(!worker)return undefined
    return new Promise(resolve=>{
      const finish=ids=>{
        if(!cancel.delete(failed))return
        clearTimeout(timer)
        worker.onmessage=worker.onerror=worker.onmessageerror=null
        resolve(ids)
      }
      const failed=()=>{
        worker.terminate()
        slots[i]=null
        finish(undefined)
      }
      cancel.add(failed)
      const timer=setTimeout(failed,30000)
      worker.onerror=worker.onmessageerror=failed
      worker.onmessage=e=>finish(e.data)
      try{worker.postMessage({roster,page})}catch{failed()}
    })
  }
  return {
    width,run,
    close(){
      for(const abort of cancel)abort()
      for(const worker of slots)worker?.terminate()
      if(url)URL.revokeObjectURL(url)
    }
  }
}

// Strictly the four-seat, fixed-cardinality TEST profile. The server never
// supplies a trusted roster. Rebuild from the pinned genesis even on recovery.
function membership(network) {
  const g=network.genesis
  check(g.protocol===1n && g.validator_membership==='fixed-cardinality-replacement-v1')
  const used=new Set(network.witnessKeys), names=new Set(['governance'])
  const admit=(name,policy)=>{
    check(matches(name,accountPattern) && !names.has(name))
    fields(policy,['keys','version','threshold'])
    check(policy.version===1n && policy.threshold===2n)
    dualKeys(policy.keys,used)
    names.add(name)
    return policy.keys
  }
  for(const [name,a] of Object.entries(g.accounts))admit(name,a.policy)
  const group=policies=>{
    check(Object.keys(policies).length===4)
    return Object.fromEntries(Object.entries(policies).map(([n,p])=>[n,admit(n,p)]))
  }
  let validators=group(g.validators), epoch=0n
  const governors=group(g.governors), changes=[]
  // One explicit valueless profile. Check the original actor signatures and
  // project ordinary Jobs from the certified prefix, never API status fields.
  const book=new Map(), accounts=new Map(), operations=new Map()
  const compute=Object.hasOwn(g,'native_compute')
  if(compute){
    fields(g,['protocol','accounts','validators','governors','retirement_rule','round_protocol','name',
              'validator_membership','launch_profile','native_asset','native_fees','native_compute'])
    fields(g.native_compute,['profile','base_fee','fuel_price'])
    fields(g.native_fees,['registration','transfer','collector'])
    check(g.native_compute.profile==='sovereign-native-compute-valueless-v1' &&
          g.native_asset.symbol==='TEST' && g.native_asset.decimals===0n &&
          g.native_fees.registration===14n && g.native_fees.transfer===9n)
    integer(g.native_compute.base_fee,1n,(2n**63n-1n)/2n)
    integer(g.native_compute.fuel_price,1n,(2n**63n-1n)/500000n)
    for(const [name,a] of Object.entries(g.accounts)){
      fields(a,['balance','policy'])
      accounts.set(name,{keys:a.policy.keys,nonce:0n,balance:integer(a.balance)})
    }
    check(accounts.has(g.native_fees.collector))
  }
  function debit(a,n){check(a.balance>=n);a.balance-=n}
  function credit(name,n){
    const a=accounts.get(name)
    check(a!==undefined)
    a.balance=integer(a.balance+n)
  }
  function applyJob(tx,height){
    const {actor,payload}=tx
    fields(payload,['action','input','fee'])
    const {action,input:x,fee}=payload
    check(fee===g.native_compute.base_fee && matches(x.job,accountPattern))
    const a=accounts.get(actor)
    debit(a,fee)
    let j=book.get(x.job)
    if(action==='job_commission'){
      fields(x,['job','worker','reviewer','arbiter','amount','spec','expires'])
      const roles=new Set([actor,x.worker,x.reviewer,x.arbiter])
      check(!j && book.size<256 && roles.size===4 && [...roles].every(name=>accounts.has(name)))
      check(matches(x.spec,commitmentPattern))
      integer(x.expires,height+3n,height+100000n)
      debit(a,integer(x.amount,1n))
      j={...x,sponsor:actor,escrow:x.amount,status:'open',fees:0n}
      book.set(x.job,j)
    }else{
      check(j && j.escrow>0n)
      const sponsor=actor===j.sponsor, worker=actor===j.worker
      if(action==='job_submit'){
        fields(x,['job','spec','evidence'])
        check(worker && j.status==='open' && height<=j.expires && x.spec===j.spec &&
              matches(x.evidence,commitmentPattern))
        j.evidence=x.evidence;j.status='submitted'
      }else if(action==='job_review'){
        fields(x,['job','spec','evidence','approve','verdict'])
        check((j.status==='submitted' && actor===j.reviewer || j.status==='disputed' && actor===j.arbiter) &&
              height<=j.expires && x.spec===j.spec && x.evidence===j.evidence &&
              matches(x.verdict,commitmentPattern) && x.verdict!==j.verdict && typeof x.approve==='boolean')
        j.verdict=x.verdict;j.status=x.approve?'approved':'rejected'
      }else if(action==='job_dispute'){
        fields(x,['job','challenge'])
        check((worker||sponsor) && ['submitted','approved','rejected'].includes(j.status) &&
              height<j.expires && !j.challenge && matches(x.challenge,commitmentPattern))
        j.challenge=x.challenge;j.status='disputed'
      }else if(action==='job_accept'){
        fields(x,['job','spec','evidence','verdict'])
        check(sponsor && height<=j.expires && j.status==='approved' && x.spec===j.spec &&
              x.evidence===j.evidence && x.verdict===j.verdict)
        j.status='accepted'
      }else{
        fields(x,['job'])
        check(worker||sponsor)
        if(action==='job_settle'){
          check(j.status==='accepted')
          credit(j.worker,j.escrow);j.status='settled'
        }else{
          check((action==='job_cancel' && worker && j.status==='open') ||
                (action==='job_refund' && height>j.expires && j.status!=='accepted'))
          credit(j.sponsor,j.escrow);j.status='refunded'
        }
        j.escrow=0n
      }
    }
    j.fees+=fee
    return j
  }
  function signedAction(item,height){
    const tx=item.body,a=accounts.get(tx.actor),p=tx.payload
    fields(item.approvals,[])
    check(a && tx.nonce===a.nonce && tx.policy_version===1n)
    const verify=(who,keys,sigs,domain)=>verifyQuorum({[who]:keys},{[who]:sigs},1n,
      transcript('CRYPTOGENESIS/'+domain+'/v1',tx))
    verify(tx.actor,a.keys,item.signatures,'transaction')
    if(tx.kind==='sponsor_account'){
      fields(p,['amount','account','fee','policy'])
      check(!accounts.has(p.account) && p.fee===14n)
      verify(p.account,p.policy.keys,item.proof,'possession')
      debit(a,integer(p.amount)+p.fee)
      accounts.set(p.account,{keys:p.policy.keys,balance:p.amount,nonce:0n})
    }else{
      fields(item.proof,[])
      if(tx.kind==='transfer'){
        fields(p,['amount','to','fee'])
        check(p.fee===9n)
        debit(a,integer(p.amount,1n)+p.fee);credit(p.to,p.amount)
      }else{
        check(tx.kind==='compute')
        const j=applyJob(tx,height)
        const id=shaHex(encode(canonical(item)))
        check(!operations.has(id))
        // Snapshot at this inclusion. Never label a commission as settlement.
        operations.set(id,{...j,action:p.action,fee:p.fee,height})
      }
    }
    credit(g.native_fees.collector,p.fee)
    a.nonce++
  }
  function advance(block,height,parent,checked) {
    fields(block,['body','certificate'])
    const {body,certificate}=block
    fields(body,['chain_id','epoch','height','parent_hash','protocol','state_root','transactions'])
    check(body.chain_id===network.chain && body.protocol===1n && body.height===height &&
      body.parent_hash===parent && body.epoch===epoch && matches(body.state_root,commitmentPattern))
    // The electorate is the parent state, including for the handover itself.
    const prior=validators
    if(checked)check(checked.roster===prior && checked.block===block)
    else verifyQuorum(prior,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',body))
    const items=body.transactions
    check(Array.isArray(items) && items.length>=1 && items.length<=4)
    for(const item of items){
      fields(item,['body','approvals','proof','signatures'])
      const tx=item.body
      fields(tx,['actor','chain_id','kind','nonce','payload','policy_version','protocol','valid_until'])
      check(tx.chain_id===network.chain && tx.protocol===1n && typeof tx.valid_until==='bigint' &&
        tx.valid_until>=height)
      if(compute && tx.kind!=='replace_validator'){
        signedAction(item,height)
        if(tx.kind==='sponsor_account')admit(tx.payload.account,tx.payload.policy)
        continue
      }
      if(tx.kind==='transfer' || tx.kind==='sponsor_account'){
        check(tx.actor!=='governance')
        fields(item.approvals,[])
        if(tx.kind==='sponsor_account')admit(tx.payload.account,tx.payload.policy)
        continue
      }
      check(items.length===1 && tx.kind==='replace_validator' && tx.actor==='governance' &&
        tx.policy_version===epoch && tx.nonce===epoch)
      fields(item.signatures,[])
      fields(tx.payload,['incoming','outgoing','policy'])
      const {incoming,outgoing,policy}=tx.payload
      check(matches(outgoing,accountPattern) && Object.hasOwn(prior,outgoing))
      verifyQuorum(governors,item.approvals,3n,transcript('CRYPTOGENESIS/transaction/v1',tx))
      const keys=admit(incoming,policy)
      verifyQuorum({[incoming]:keys},{[incoming]:item.proof},1n,transcript('CRYPTOGENESIS/possession/v1',tx))
      validators={...prior,[incoming]:keys}
      delete validators[outgoing]
      epoch++
      changes.push({height,incoming,outgoing})
    }
    return prior
  }
  return {advance,changes,operations,voters:()=>validators}
}

// Read certified pages in height order, checking every parent, including
// the prior trusted head when advancing. Abort on gaps or unsupported rules.
async function authority(head,bundle,proof,certificate,copy) {
  const verified=new Map()
  const tracker=membership(net)
  check(head.height>=1n)
  let parent=net.chain, pages
  cacheNotice.textContent=''
  try{pages=await openPages()}catch{storageWarning()}
  function validate(page,start,count,batch){
    check(Array.isArray(page) && page.length===count)
    let height=start
    for(let i=count-1;i>=0;i--){
      const block=page[i]
      const voters=tracker.advance(block,height,parent,batch && {roster:batch.roster,block:batch.page[i]})
      copy?.add(block)
      parent=batch?batch.ids[i]:digest('block',block.body)
      verified.set(height,parent)
      if(height===1n){
        check(parent===first)
        check(block.body.state_root===anchor.state_root)
      }
      if(height===previous?.height)check(parent===previous.block_id)
      if(height===proof?.height){
        check(parent===proof.block && block.body.state_root===proof.statement.state_root)
        verifyQuorum(voters,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',block.body))
        check(canonical(certificate)===canonical(block.certificate))
      }
      if(height===head.height)check(parent===head.block_id && block.body.state_root===head.state_root)
      height++
    }
  }
  const pool=certificatePool(head.height)
  const pending=[], next=new Map()
  async function drain(keep=0){
    while(pending.length>keep){
      const {start,end,page,roster,key,result}=pending.shift()
      const ids=await result
      try{
        freshCheckpoint(net,head,now())
        if(ids===undefined){
          validate(page,start,4)
        }else{
          check(Array.isArray(ids) && ids.length===4 && ids.every(id=>matches(id,commitmentPattern)))
          validate(page,start,4,{roster,page,ids})
          if(next.size<4096)next.set(key,ids)
        }
      }catch(error){
        if(error.message!=='freshness')await discard(end)
        throw error
      }
    }
  }
  async function discard(end){
    try{await pages.remove(end)}catch{storageWarning()}
  }
  try{
    for(let start=1n;start<=head.height;start+=4n){
      const end=start+3n<head.height?start+3n:head.height
      const count=Number(end-start+1n)
      freshCheckpoint(net,head,now())
      let cached
      if(count===4 && pages){
        try{cached=await pages.get(end)}catch{storageWarning()}
      }
      if(cached!==undefined){
        $('state').textContent=t('Rechecking saved block ','Revérification du bloc enregistré ')+start+' / '+head.height
        let page
        try{
          page=parseWire(cached)
          check(Array.isArray(page) && page.length===4)
        }catch(error){await discard(end);throw error}
        // Drain the previous electorate before a handover. Rebuild all role
        // changes synchronously, including the outgoing quorum on that page.
        const stable=page.every(b=>Array.isArray(b?.body?.transactions) &&
          b.body.transactions.every(tx=>tx?.body?.kind!=='replace_validator'))
        if(stable && pool.width){
          const roster=tracker.voters()
          const key=await pageIdentity(roster,cached)
          // Only dispatch a new task after the matching slot has drained.
          // A memory hit must consume the same slot in the rotation.
          await drain(pool.width-1)
          const result=pool.run(roster,page,recentFinality.get(key))
          pending.push({start,end,page,roster,key,result})
        }else{
          await drain()
          try{validate(page,start,count)}catch(error){await discard(end);throw error}
        }
        continue
      }
      await drain()
      $('state').textContent=t('Checking block ','Vérification du bloc ')+start+' / '+head.height
      const page=await api('/bodies/'+end+'/'+count+'?certified=1',undefined,head)
      validate(page,start,count)
      if(count===4 && pages){
        try{
          const wire=canonical(page)
          await pages.put(end,wire)
          if(next.size<4096 && page.every(b=>b.body.transactions.every(tx=>tx.body.kind!=='replace_validator'))){
            const key=await pageIdentity(tracker.voters(),wire)
            next.set(key,page.map(b=>verified.get(b.body.height)))
          }
        }catch{storageWarning()}
      }
    }
    await drain()
  }finally{pool.close();pages?.close()}
  freshCheckpoint(net,head,now())
  await remember(bundle,verified)
  freshCheckpoint(net,head,now())
  check(navigator.onLine!==false,'unavailable')
  recentFinality=next
  observed(head)
  return {changes:tracker.changes,job:tracker.operations.get(proof?.id)}
}
async function liveHead(proof,certificate,copy) {
  const bundle=await api('/head')
  const head=verifyWitness(net,bundle,now(),previous)
  check(head.height>=proof.height && head.issued_at>=proof.statement.issued_at)
  copy?.add(bundle)
  const changes=await authority(head,bundle,proof,certificate,copy)
  previous=head
  return changes
}
let navigation=0, expiryTimer, shownUntil
function expire(){
  expireAccess()
  if(reportUntil && (Date.now()>=reportUntil || document.hidden))clearReport()
  if(lastHead && now()>=lastHead.valid_until)unavailable()
  if(balanceUntil && now()>=balanceUntil){
    balanceUntil=undefined
    $('balance').textContent='— TEST'
    controls()
    if(!busy && $('receipt').hidden && $('retry').hidden)
      $('state').textContent=t('Check your balance for a fresh checkpoint.','Vérifiez votre solde pour actualiser le point de contrôle.')
  }
  if(!$('receipt').hidden && now()>=shownUntil){
    clearPayment(); $('receipt').hidden=true
    $('state').dataset.kind='error'
    $('state').textContent=t('Checkpoint expired. Reopen the receipt.', 'Attestation expirée. Rouvrez le reçu.')
  }
}
document.addEventListener('visibilitychange',expire)
addEventListener('pageshow',expire)
async function verify(id, request, funded) {
  const reading=navigation
  check(transactionPattern.test(id))
  for(let i=0;i<24;i++){
    const {packet,certificate}=await api('/proof/'+id)
    if(!packet){
      if(!request && !funded) throw Error()
      $('state').textContent=t('Pending · No certified inclusion yet.','En attente · Aucune inclusion certifiée pour le moment.')
      await new Promise(r=>setTimeout(r,850))
      continue
    }
    const proof=verifySettlement(net,packet,id,packet.checkpoint.statement.issued_at)
    const [block]=packet.blocks
    check(packet.blocks.length===1)
    const tx=block.transactions.find(e=>shaHex(encode(canonical(e)))===id).body
    const handover=tx.kind==='replace_validator'
    const isJob=tx.kind==='compute'
    check(tx.chain_id===net.chain && (handover || isJob || ['transfer','sponsor_account'].includes(tx.kind)))
    if(handover || isJob)check(!funded && !request)
    if(funded)check(tx.kind==='sponsor_account' && tx.payload.account===funded && tx.payload.amount===100n)
    if(request)check(canonical(tx)===canonical(request))
    const copy=(tx.kind==='transfer'||isJob) ? collection() : null
    copy?.add({packet,certificate})
    const {changes,job}=await liveHead(proof,certificate,copy)
    check(reading===navigation && previous.valid_until>now())
    clearTimeout(expiryTimer)
    shownUntil=previous.valid_until
    expiryTimer=setTimeout(expire,Number(shownUntil)*1000-Date.now()+1)
    if(isJob){
      check(job && job.height===proof.height && job.job===tx.payload.input.job)
      $('result').textContent=t('Certified Job action','Action de mission certifiée')+' · '+job.action
      $('summary').textContent=job.job+' · '+job.status+' · '+t('Contract amount','Montant convenu')+' '+job.amount+' TEST · '+
        t('Escrow','Séquestre')+' '+job.escrow+' TEST · '+t('Fee','Frais')+' '+job.fee+' TEST · '+
        t('The ledger records the decision. Verify reviewer independence separately.',
          'Le registre consigne la décision. Vérifiez séparément l’indépendance de l’évaluateur.')
    }else if(handover){
      check(changes.some(c=>c.height===proof.height && c.incoming===tx.payload.incoming &&
        c.outgoing===tx.payload.outgoing))
      $('result').textContent=t('Certified seat change','Remplacement de siège certifié')
      $('summary').textContent=tx.payload.outgoing+' → '+tx.payload.incoming
    }else{
      $('result').textContent=t('Finalized','Finalisé')+' · '+tx.payload.amount+' TEST'
      $('summary').textContent=t('Recipient','Destinataire')+' · '+(tx.payload.to??tx.payload.account)+
        ' · '+t('Fee','Frais')+' '+tx.payload.fee+' TEST'
    }
    $('block').textContent='TEST '+net.chain+'\nTX '+id+'\n#'+proof.height+' '+proof.block+
      '\n'+t('Validator epoch','Époque des validateurs')+' '+block.epoch+
      (job?'\n'+canonical(job):'')+changes.map(c=>'\n#'+c.height+' '+c.outgoing+' → '+c.incoming).join('')
    $('share').href=location.origin+location.pathname+'#'+id
    $('proof').href=gateway+'/proof/'+id
    if(tx.kind==='sponsor_account'){
      $('summary').textContent=t('Free TEST grant · The faucet paid the fee.','Versement gratuit · Le distributeur a payé les frais.')
    }
    $('expand').textContent=t('Block','Bloc')+' '+proof.height+' · TX '+id.slice(0,8)+'…'+id.slice(-8)
    $('technical').open=false
    $('state').dataset.kind='verified'
    if(copy){
      fileLink.textContent=isJob?t('Save Job receipt','Enregistrer le reçu de mission'):t('Save this payment','Enregistrer ce paiement')
      offerPayment(copy.finish(id,proof.height,previous.height,isJob),id,previous.height)
    }
    check(reading===navigation && previous.valid_until>now())
    $('tx').value=id
    $('receipt').hidden=false
    $('state').textContent=t('Verified receipt','Reçu vérifié')
    return
  }
  throw Error()
}
// A stale tab must never replace or clear another tab's signed request.
async function replacePending(before,after){
  await navigator.locks.request(slot,()=>{
    check(localStorage.getItem(slot)===before)
    if(after===null)localStorage.removeItem(slot)
    else localStorage.setItem(slot,after)
  })
}
async function submit(raw) {
  const item=parseWire(raw)
  const funding=item.path==='/fund'
  check(funding || item.path==='/send')
  const result=await api(item.path,item.data)
  if(!funding)check(result.id===shaHex(encode(canonical(item.data))))
  else if(alternate){
    // Only a locator. Verify the complete original request and recipient again.
    check(matches(result.id,transactionPattern))
    const located=canonical({...item,locator:result.id})
    await replacePending(raw,located)
    raw=located
  }
  await verify(result.id,funding?item.data.request.transaction:item.data.body)
  await settled(raw)
}
async function settled(raw){
  if(raw!==null)await replacePending(raw,null)
  try{await balance()}catch{
    unavailable()
    $('state').textContent=t('Receipt verified. Balance unavailable.','Reçu vérifié. Solde indisponible.')
  }
}
async function commit(path,data,before=null) {
  const raw=canonical({path,data})
  await replacePending(before,raw)
  await submit(raw)
}
async function retry(){
  const raw=localStorage.getItem(slot)
  const item=parseWire(raw)
  if(item.path==='/fund'){
    if(gateway!==primary && item.locator){
      await verify(item.locator,item.data.request.transaction,card.account)
      return settled(raw)
    }
    return grant(raw)
  }
  await submit(raw)
}
async function grant(before=null){
  clearReport()
  const q=await api('/quote',{card})
  if(q.id){
    await verify(q.id,before===null?null:parseWire(before).data.request.transaction,card.account)
    await settled(before)
    return
  }
  const cp=await view(q.view)
  const review=reviewRegistration(net,cp,keys,q.request,now())
  check(review.body.payload.amount===100n && review.body.actor==='sponsor')
  if(before!==null){
    // Another claimant can advance the sponsor nonce before our POST.
    // Replace only an obsolete faucet request, never a signed payment.
    const old=parseWire(before)
    check(old.path==='/fund' && canonical(old.data.card)===canonical(card))
    if(canonical(old.data.request)===canonical(q.request))return submit(before)
    check(cp.statement.height>old.data.request.anchor.height)
  }
  const proofs=authorizeRegistration(net,cp,keys,q.request,review.id,now())
  await commit('/fund',{card,request:q.request,proofs},before)
}
async function send(){
  const reading=navigation
  const prefix=address(net.chain,'')
  const to=$('to').value.trim(), input=$('amount').value
  const name=to.slice(prefix.length)
  check(backupReady() && !localStorage.getItem(slot))
  check(to.startsWith(prefix) && matches(name,accountPattern) && name!==card.account,'destination')
  check(/^[1-9][0-9]{0,4}$/.test(input),'amount')
  const amount=BigInt(input)
  balanceUntil=undefined
  $('balance').textContent='— TEST'
  const cp=await view(await api('/accounts',{accounts:[card.account,name]}))
  check(findAccount(cp,keys)===card.account)
  showBalance(cp)
  const review=reviewTransfer(net,cp,keys,to,amount,now())
  check(review.fee===9n && navigation===reading)
  if(!await confirmPayment(to,amount,cp.accounts[card.account].balance)){
    $('state').textContent=t('Cancelled. Nothing was signed.','Annulé. Rien n’a été signé.')
    return
  }
  check(navigator.onLine!==false,'unavailable')
  check(navigation===reading && $('to').value.trim()===to && $('amount').value===input)
  const signed=authorizeTransfer(net,cp,keys,review,now())
  balanceUntil=undefined
  $('balance').textContent='— TEST'
  await commit('/send',signed.envelope)
}
async function openWallet(recover){
  if(recover && !savedAtOpen)check($('fromOrigin').checked,'origin')
  const prefix='TEST-'+net.chain.slice(0,16)+' '
  const code=recover?$('secret').value.trim():prefix+makeWords()
  check(code.startsWith(prefix),'recovery')
  try{keys=deriveKeys(code.slice(prefix.length),'',net.chain)}
  catch{throw new Error('recovery')}
  $('secret').value=''
  card=receivingCard(net.chain,keys)
  slot='pending:'+address(net.chain,card.account)
  $('backup').open=!recover
  if(!recover){
    const note=document.createElement('label')
    const box=document.createElement('input')
    box.id='saved'
    box.type='checkbox'
    box.onchange=()=>{
      controls()
      $('backup').open=!box.checked
      $('state').textContent=box.checked?t('Ready to get free TEST.','Vous pouvez obtenir des TEST.'):
        t('Back up your code first.','Sauvegardez votre code d’abord.')
    }
    note.append(box,t(' I saved my TEST recovery code offline.',' J’ai sauvegardé mon code TEST hors ligne.'))
    $('backup').after(note)
  }
  $('words').textContent=recover?'':code
  $('backup').hidden=recover
  $('address').value=address(net.chain,card.account)
  $('to').value=address(net.chain,'recipient')
  $('start').hidden=true
  $('wallet').hidden=false
  $('state').textContent=t('Get TEST → Send → Verify finality','Obtenir des TEST → Envoyer → Vérifier la finalité')
  if(localStorage.getItem(slot)) $('state').textContent=pending
  else if(recover) await balance()
}
function followReceipt(){
  $('lang').href=(fr?'./index.html':'./fr.html')+location.hash
  if(location.hash)run(()=>verify(location.hash.slice(1)))
  else $('state').textContent=t('No receipt selected.','Aucun reçu sélectionné.')
}
addEventListener('hashchange',()=>{
  navigation++
  $('review')?.close()
  clearPayment(); $('receipt').hidden=true
  if(busy)changed=true
  else followReceipt()
})
async function run(action) {
  if(busy)return
  busy=true
  copyStatus.textContent=''
  $('state').dataset.kind='checking'
  tx.readOnly=$('to').readOnly=$('amount').readOnly=true
  if($('saved'))$('saved').disabled=true
  const buttons=document.querySelectorAll('button')
  buttons.forEach(b=>b.disabled=true)
  clearPayment(); $('receipt').hidden=true
  $('state').textContent=pending
  if(keys && action!==send){
    balanceUntil=undefined
    $('balance').textContent='— TEST'
  }
  try {
    reason="UNSPECIFIED"
    await action()
  }catch(error){
    clearPayment(); $('receipt').hidden=true
    $('state').dataset.kind='error'
    const messages=new Map([
      ['unsupported',t('Open in a secure browser with Web Locks enabled.','Utilisez un navigateur sécurisé qui prend en charge Web Locks.')],
      ['paused',t('Faucet paused. Keep your pending request.','Distributeur en pause. Conservez votre demande en attente.')],
      ['site',t('Archived copy. Return to the approved wallet address.','Copie archivée. Utilisez l’adresse autorisée du portefeuille.')],
      ['origin',t('Confirm recovery from the first checkpoint.','Confirmez la reprise depuis le premier point de contrôle.')],
      ['recovery',t('Check the TEST code and the order of its words.','Vérifiez le code TEST et l’ordre des mots.')],
      ['limit',t('Service limit reached. Try again later.','Limite de service atteinte. Réessayez plus tard.')],
      ['amount',t('Enter a whole number above zero.','Entrez un nombre entier supérieur à zéro.')],
      ['destination',t('Use a different funded TEST address on this chain.','Utilisez une autre adresse TEST financée sur cette chaîne.')],
      ['funds',t('Allow 9 TEST for the fee. Reduce the amount.','Prévoyez 9 TEST de frais. Réduisez le montant.')]
    ])
    reason=messages.has(error.message)?error.message.toUpperCase():error.message==='unavailable'?'UNAVAILABLE':'UNVERIFIED'
    if(error.message==='freshness')showHead(t('Stale or out-of-window checkpoint','Point de contrôle périmé ou hors période'))
    else if(!messages.has(error.message) || error.message==='limit')unavailable()
    const offline=error.message==='unavailable'
    const failure=offline?t('Service unavailable. Could not verify. Please retry later.','Service indisponible. Vérification impossible. Réessayez plus tard.'):
      t('Could not verify. Check the network, address or balance.','Vérification impossible. Vérifiez le réseau, l’adresse ou le solde.')
    $('state').textContent=(slot && localStorage.getItem(slot)?pending+' ':'')+(messages.get(error.message)??failure)
  }finally{
    diagnostic()
    buttons.forEach(b=>b.disabled=false)
    tx.readOnly=$('to').readOnly=$('amount').readOnly=false
    if($('saved'))$('saved').disabled=false
    busy=false
    inspect.disabled=update.disabled=!anchor || !previous
    controls()
    if(!$('receipt').hidden || $('state').dataset.kind==='error'){
      const result=$('receipt').hidden?$('state'):$('receipt')
      result.tabIndex=-1
      result.focus()
    }
    if(changed){changed=false;followReceipt()}
  }
}
// No free-form data, URL, account, exception text or automatic reporting.
const help=element('details','reportProblem','')
const preview=element('p','diagnostic','')
help.append(element('summary','problem',t('Report a problem','Signaler un problème')),
  element('p','privacy',t('Optional. Copy only this preview to issue #184. Nothing is sent automatically.',
    'Facultatif. Copiez uniquement cet aperçu dans le billet nº 184. Aucun envoi automatique.')),preview)
strip.append(help)
let stage='open', reason='UNSPECIFIED'
function diagnostic(){
  preview.textContent=JSON.stringify({build:'wallet-3.3.3-test-r11',stage,code:reason})
}
help.ontoggle=diagnostic
const actions={create:()=>openWallet(false), recover:()=>openWallet(true), fund:()=>grant(),send,retry,
  refresh:async()=>{await balance();$('state').textContent=t('Balance verified','Solde vérifié')}}
for(const [id,fn] of Object.entries(actions)) $(id).onclick=()=>{
  if(location.hash){
    history.replaceState(null,'',location.pathname+location.search)
    $('lang').href=fr?'./index.html':'./fr.html'
  }
  stage=id
  run(fn)
}
$('lang').onclick=event=>{
  if(busy || !backupReady()){
    event.preventDefault()
    if(!busy){
      $('backup').open=true
      $('state').textContent=t('Save your code before switching languages.','Sauvegardez votre code avant de changer de langue.')
      $('saved').focus()
    }
  }
}
run(async()=>{
  check(!site || site===location.origin,'site')
  check(new URL(gateway).origin===gateway && gateway.startsWith('https://'))
  if(alternate)check(site && alternate!==gateway && alternate!==site &&
    new URL(alternate).origin===alternate && alternate.startsWith('https://'))
  check(/^[a-f0-9]{64}$/.test(anchorHash))
  net=verifyProfile(await api('/profile'),pin)
  check(net.symbol==='TEST' && net.decimals===0)
  {
    check(navigator.locks && self.isSecureContext,'unsupported')
    const initial=await api('/anchor')
    check(shaHex(encode(canonical(initial)))===anchorHash)
    anchor=verifyWitness(net,initial,initial.statement.issued_at)
    check(anchor.height===1n && anchor.block_id===first && anchor.issued_at<=now())
    previous=retained()
    savedAtOpen=seenRecord
    $('scope').textContent=t('TEST · NO MONETARY VALUE','TEST · SANS VALEUR MONÉTAIRE')
    const notice=document.createElement('p')
    notice.id='trust'
    notice.textContent=savedAtOpen?t('Returning from checkpoint #','Reprise au point de contrôle nº ')+previous.height:
      t('No checkpoint saved here. Verification starts at the trusted first checkpoint.','Aucun point de contrôle enregistré ici. La vérification part du premier point de contrôle de confiance.')
    $('chain').parentElement.before(notice)
    if(!savedAtOpen){
      const label=document.createElement('label')
      const box=document.createElement('input')
      box.id='fromOrigin'
      box.type='checkbox'
      label.append(box,t(' Recover from the pinned origin without a saved later checkpoint.',
        ' Reprendre depuis l’origine épinglée sans point de contrôle ultérieur enregistré.'))
      $('recover').before(label)
    }
  }
  $('chain').textContent=net.chain+'\n'+pin+'\nSHA-256 '+anchorHash
  $('start').hidden=false
  $('state').textContent=t('Keys stay in your browser.','Vos clés restent dans votre navigateur.')
  report()
  if(location.hash) await verify(location.hash.slice(1))
})
