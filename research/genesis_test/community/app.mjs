import { makeWords, deriveKeys } from './keys.mjs'
import { verifyProfile, verifyCheckpoint, verifyWitness, freshCheckpoint } from './checkpoint.mjs'
import { verifySettlement, transactionPattern } from './settlement.mjs'
import { dualKeys, verifyQuorum } from './authority.mjs'
import { canonical, check, fields, matches, accountPattern, commitmentPattern, parseWire, transcript, shaHex, encode, digest } from './wire.mjs'
import { receivingCard, address, reviewRegistration, authorizeRegistration,
  reviewTransfer, authorizeTransfer, findAccount } from './wallet.mjs'

const $ = id => document.getElementById(id)
const fr = document.documentElement.lang === 'fr'
const t = (en, french) => fr ? french : en
const now = () => BigInt(Math.floor(Date.now()/1000))
const pin = document.querySelector('meta[name=profile]').content
const gateway = document.querySelector('meta[name=gateway]').content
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
  send: ['Sign and send','Signer et envoyer'],
  retry: ['Retry the same request','Réessayer la même demande'],
  proof: ['Proof (JSON)','Preuve (JSON)'],
  share: ['Receipt link','Lien du reçu'],
  meaning: ['This browser verified inclusion, validator certificates and any governed seat changes from the pinned origin to a fresh witnessed head. Full ledger execution requires offline replay.',
    'Ce navigateur a vérifié l’inclusion, les certificats et les remplacements de sièges depuis l’origine épinglée jusqu’à une tête récente attestée. La relecture hors ligne vérifie toute l’exécution du registre.'],
  details: ['TEST chain and profile pin','Chaîne TEST et empreinte du profil'],
  policy: ['Valueless TEST. One grant per address, subject to daily availability. No rewards, SOV conversion or validator admission.',
    'TEST sans valeur. Un versement par adresse, sous réserve du plafond quotidien. Aucune récompense, conversion en SOV ou admission de validateurs.']
}
for(const [id, pair] of Object.entries(labels)) $(id).textContent=t(...pair)
$('lang').href=(fr?'./index.html':'./fr.html')+location.hash
let net, keys, card, slot, previous
async function api(path, body) {
  const response = await fetch(gateway+path,{credentials:'omit',redirect:'error',signal:AbortSignal.timeout(15000),cache:'no-store',
    ...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:canonical(body)}:{})}).catch(()=>{throw new Error('unavailable')})
  if([429,503].includes(response.status))throw new Error('unavailable')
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
  $('balance').textContent=cp.accounts[card.account].balance+' TEST'
  $('fund').hidden=true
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
  function advance(block,height,parent) {
    fields(block,['body','certificate'])
    const {body,certificate}=block
    fields(body,['chain_id','epoch','height','parent_hash','protocol','state_root','transactions'])
    check(body.chain_id===network.chain && body.protocol===1n && body.height===height &&
      body.parent_hash===parent && body.epoch===epoch && matches(body.state_root,commitmentPattern))
    // The electorate is the parent state, including for the handover itself.
    const prior=validators
    verifyQuorum(prior,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',body))
    const items=body.transactions
    check(Array.isArray(items) && items.length>=1 && items.length<=4)
    for(const item of items){
      fields(item,['body','approvals','proof','signatures'])
      const tx=item.body
      fields(tx,['actor','chain_id','kind','nonce','payload','policy_version','protocol','valid_until'])
      check(tx.chain_id===network.chain && tx.protocol===1n && typeof tx.valid_until==='bigint' &&
        tx.valid_until>=height)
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
  return {advance,changes}
}

// Read certified pages in height order, checking every parent, including
// the prior trusted head when advancing. Abort on gaps or unsupported rules.
async function authority(head,bundle,proof,certificate) {
  const verified=new Map()
  const tracker=membership(net)
  check(head.height>=1n)
  let parent=net.chain
  for(let start=1n;start<=head.height;start+=4n){
    const end=start+3n<head.height?start+3n:head.height
    const count=Number(end-start+1n)
    if(start>1n)$('state').textContent=t('Checking block ','Vérification du bloc ')+start+' / '+head.height
    const page=await api('/bodies/'+end+'/'+count+'?certified=1')
    check(Array.isArray(page) && page.length===count)
    let height=start
    for(const block of page.reverse()){
      const voters=tracker.advance(block,height,parent)
      parent=digest('block',block.body)
      verified.set(height,parent)
      if(height===1n){
        check(parent===first)
        check(block.body.state_root===anchor.state_root)
      }
      if(height===previous?.height)check(parent===previous.block_id)
      if(height===proof?.height){
        check(parent===proof.block && block.body.state_root===proof.statement.state_root)
        verifyQuorum(voters,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',block.body))
      }
      if(height===head.height)check(parent===head.block_id && block.body.state_root===head.state_root)
      height++
    }
  }
  freshCheckpoint(net,head,now())
  await remember(bundle,verified)
  freshCheckpoint(net,head,now())
  return tracker.changes
}
async function liveHead(proof,certificate) {
  const bundle=await api('/head')
  const head=verifyWitness(net,bundle,now(),previous)
  check(head.height>=proof.height && head.issued_at>=proof.statement.issued_at)
  const changes=await authority(head,bundle,proof,certificate)
  previous=head
  return changes
}
let navigation=0, expiryTimer, shownUntil
function expire(){
  if(!$('receipt').hidden && now()>=shownUntil){
    $('receipt').hidden=true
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
      await new Promise(r=>setTimeout(r,850))
      continue
    }
    const proof=verifySettlement(net,packet,id,packet.checkpoint.statement.issued_at)
    const [block]=packet.blocks
    check(packet.blocks.length===1)
    const tx=block.transactions.find(e=>shaHex(encode(canonical(e)))===id).body
    const handover=tx.kind==='replace_validator'
    check(tx.chain_id===net.chain && (handover || ['transfer','sponsor_account'].includes(tx.kind)))
    if(handover)check(!funded && !request)
    if(funded)check(tx.kind==='sponsor_account' && tx.payload.account===funded && tx.payload.amount===100n)
    if(request)check(canonical(tx)===canonical(request))
    const changes=await liveHead(proof,certificate)
    check(reading===navigation && previous.valid_until>now())
    clearTimeout(expiryTimer)
    shownUntil=previous.valid_until
    expiryTimer=setTimeout(expire,Number(shownUntil)*1000-Date.now()+1)
    if(handover){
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
      changes.map(c=>'\n#'+c.height+' '+c.outgoing+' → '+c.incoming).join('')
    $('share').href='#'+id
    $('proof').href=gateway+'/proof/'+id
    $('receipt').hidden=false
    $('state').textContent=t('Verified receipt','Reçu vérifié')
    return
  }
  throw Error()
}
async function retry() {
  const item=parseWire(localStorage.getItem(slot))
  const funding=item.path==='/fund'
  check(funding || item.path==='/send')
  const result=await api(item.path,item.data)
  if(!funding)check(result.id===shaHex(encode(canonical(item.data))))
  await verify(result.id,funding?item.data.request.transaction:item.data.body)
  localStorage.removeItem(slot)
  try{await balance()}catch{
    $('state').textContent=t('Receipt verified. Balance unavailable.','Reçu vérifié. Solde indisponible.')
  }
}
async function commit(path,data) {
  check(!localStorage.getItem(slot))
  localStorage.setItem(slot,canonical({path,data}))
  await retry()
}
async function fund(){
  const q=await api('/quote',{card})
  if(q.id){
    await verify(q.id,null,card.account)
    await balance()
    return
  }
  const cp=await view(q.view)
  const review=reviewRegistration(net,cp,keys,q.request,now())
  check(review.body.payload.amount===100n && review.body.actor==='sponsor')
  const proofs=authorizeRegistration(net,cp,keys,q.request,review.id,now())
  await commit('/fund',{card,request:q.request,proofs})
}
async function send(){
  const prefix=address(net.chain,'')
  const to=$('to').value.trim()
  check(to.startsWith(prefix) && /^[1-9][0-9]{0,4}$/.test($('amount').value))
  const cp=await view(await api('/accounts',{accounts:[card.account,to.slice(prefix.length)]}))
  const review=reviewTransfer(net,cp,keys,to,BigInt($('amount').value),now())
  check(review.fee===9n)
  const signed=authorizeTransfer(net,cp,keys,review,now())
  await commit('/send',signed.envelope)
}
async function openWallet(recover){
  if(recover && !savedAtOpen)check($('fromOrigin').checked)
  const prefix='TEST-'+net.chain.slice(0,16)+' '
  const code=recover?$('secret').value.trim():prefix+makeWords()
  check(code.startsWith(prefix))
  keys=deriveKeys(code.slice(prefix.length),'',net.chain)
  $('secret').value=''
  card=receivingCard(net.chain,keys)
  slot='pending:'+address(net.chain,card.account)
  $('backup').open=!recover
  if(!recover){
    const note=document.createElement('label')
    const box=document.createElement('input')
    box.id='saved'
    box.type='checkbox'
    box.onchange=()=>{ $('fund').disabled=!box.checked; if(box.checked)$('backup').open=false }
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
let busy=false, changed=false
function followReceipt(){
  $('lang').href=(fr?'./index.html':'./fr.html')+location.hash
  if(location.hash)run(()=>verify(location.hash.slice(1)))
  else $('state').textContent=t('No receipt selected.','Aucun reçu sélectionné.')
}
addEventListener('hashchange',()=>{
  navigation++
  $('receipt').hidden=true
  if(busy)changed=true
  else followReceipt()
})
async function run(action) {
  busy=true
  const buttons=document.querySelectorAll('button')
  buttons.forEach(b=>b.disabled=true)
  $('receipt').hidden=true
  $('state').textContent=pending
  if(keys) $('balance').textContent='— TEST'
  try {
    await action()
  }catch(error){
    $('receipt').hidden=true
    const unavailable=error.message==='unavailable'
    const failure=unavailable?t('Service unavailable. Could not verify. Please retry later.','Service indisponible. Vérification impossible. Réessayez plus tard.'):
      t('Could not verify. Check the network, address or balance.','Vérification impossible. Vérifiez le réseau, l’adresse ou le solde.')
    $('state').textContent=(!location.hash && slot && localStorage.getItem(slot)?pending+' ':'')+failure
  }finally{
    buttons.forEach(b=>b.disabled=false)
    $('retry').hidden=!(slot && localStorage.getItem(slot))
    $('send').disabled=!$('retry').hidden
    $('fund').disabled=!$('retry').hidden || Boolean($('saved')&&!$('saved').checked)
    busy=false
    if(changed){changed=false;followReceipt()}
  }
}
const actions={create:()=>openWallet(false), recover:()=>openWallet(true), fund,send,retry,
  refresh:async()=>{await balance();$('state').textContent=t('Balance verified','Solde vérifié')}}
for(const [id,fn] of Object.entries(actions)) $(id).onclick=()=>run(fn)
run(async()=>{
  check(new URL(gateway).origin===gateway && gateway.startsWith('https://'))
  check(/^[a-f0-9]{64}$/.test(anchorHash))
  net=verifyProfile(await api('/profile'),pin)
  check(net.symbol==='TEST' && net.decimals===0)
  {
    check(navigator.locks && self.isSecureContext)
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
      t('No saved head here. Checking from the pinned first checkpoint.','Aucune tête enregistrée ici. Vérification depuis le premier point de contrôle épinglé.')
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
  if(location.hash) await verify(location.hash.slice(1))
})
