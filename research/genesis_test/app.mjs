import { makeWords, deriveKeys } from './keys.mjs'
import { verifyProfile, verifyCheckpoint } from './checkpoint.mjs'
import { verifySettlement, transactionPattern } from './settlement.mjs'
import { verifyQuorum } from './authority.mjs'
import { canonical, check, parseWire, transcript, shaHex, encode } from './wire.mjs'
import { receivingCard, address, reviewRegistration, authorizeRegistration,
  reviewTransfer, authorizeTransfer, findAccount } from './wallet.mjs'

const $ = id => document.getElementById(id)
const fr = document.documentElement.lang === 'fr'
const t = (en, french) => fr ? french : en
const now = () => BigInt(Math.floor(Date.now()/1000))
const pin = document.querySelector('meta[name=profile]').content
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
  meaning: ['This browser checked transaction inclusion, the validator quorum and the witness checkpoint at issuance. Full history requires offline replay.',
    'Ce navigateur a vérifié l’inclusion, le quorum des validateurs et l’attestation des témoins à son émission. L’historique complet exige une vérification hors ligne.'],
  details: ['TEST chain and profile pin','Chaîne TEST et empreinte du profil'],
  policy: ['Local rehearsal only. May stop or reset without notice. One grant per address, 16 maximum. Intake ends at block 64. No rewards, SOV conversion or validator admission.',
    'Essai local seulement. Arrêt ou remise à zéro possible sans préavis. Un versement par adresse, 16 au maximum. Fin des demandes au bloc 64. Aucune récompense, conversion en SOV ou admission de validateurs.']
}
for(const [id, pair] of Object.entries(labels)) $(id).textContent=t(...pair)
$('lang').href=(fr?'/index.html':'/fr.html')+location.hash
let net, keys, card, slot, previous
async function api(path, body) {
  const response = await fetch(path,{signal:AbortSignal.timeout(15000),cache:'no-store',
    ...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:canonical(body)}:{})})
  check(response.ok)
  return parseWire(await response.text())
}
function view(packet) {
  const cp=verifyCheckpoint(net,packet,now(),previous)
  previous=cp.statement
  return cp
}
async function balance() {
  const cp=view(await api('/accounts',{accounts:[card.account]}))
  check(findAccount(cp,keys)===card.account)
  $('balance').textContent=cp.accounts[card.account].balance+' TEST'
  $('fund').hidden=true
}
async function verify(id, request, funded) {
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
    const roster=Object.fromEntries(Object.entries(net.genesis.validators).map(([n,p])=>[n,p.keys]))
    check(Object.keys(roster).length===4)
    verifyQuorum(roster,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',block))
    const tx=block.transactions.find(e=>shaHex(encode(canonical(e)))===id).body
    check(tx.chain_id===net.chain && ['transfer','sponsor_account'].includes(tx.kind))
    if(funded)check(tx.kind==='sponsor_account' && tx.payload.account===funded && tx.payload.amount===100n)
    if(request)check(canonical(tx)===canonical(request))
    $('result').textContent=t('Finalized','Finalisé')+' · '+tx.payload.amount+' TEST'
    $('summary').textContent=t('Recipient','Destinataire')+' · '+(tx.payload.to??tx.payload.account)+
      ' · '+t('Fee','Frais')+' '+tx.payload.fee+' TEST'
    $('block').textContent='TEST '+net.chain+'\nTX '+id+'\n#'+proof.height+' '+proof.block
    $('share').href='#'+id
    $('proof').href='/proof/'+id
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
  const cp=view(q.view)
  const review=reviewRegistration(net,cp,keys,q.request,now())
  check(review.body.payload.amount===100n && review.body.actor==='sponsor')
  const proofs=authorizeRegistration(net,cp,keys,q.request,review.id,now())
  await commit('/fund',{card,request:q.request,proofs})
}
async function send(){
  const prefix=address(net.chain,'')
  const to=$('to').value.trim()
  check(to.startsWith(prefix) && /^[1-9][0-9]{0,4}$/.test($('amount').value))
  const cp=view(await api('/accounts',{accounts:[card.account,to.slice(prefix.length)]}))
  const review=reviewTransfer(net,cp,keys,to,BigInt($('amount').value),now())
  check(review.fee===9n)
  const signed=authorizeTransfer(net,cp,keys,review,now())
  await commit('/send',signed.envelope)
}
async function openWallet(recover){
  const prefix='TEST-'+net.chain.slice(0,16)+' '
  const code=recover?$('secret').value.trim():prefix+makeWords()
  check(code.startsWith(prefix))
  keys=deriveKeys(code.slice(prefix.length),'',net.chain)
  $('secret').value=''
  card=receivingCard(net.chain,keys)
  slot='pending:'+address(net.chain,card.account)
  $('backup').open=!recover
  $('words').textContent=code
  $('address').value=address(net.chain,card.account)
  $('to').value=address(net.chain,'recipient')
  $('start').hidden=true
  $('wallet').hidden=false
  $('state').textContent=t('Get TEST → Send → Verify finality','Obtenir des TEST → Envoyer → Vérifier la finalité')
  if(localStorage.getItem(slot)) $('state').textContent=pending
  else if(recover) await balance()
}
async function run(action) {
  const buttons=document.querySelectorAll('button')
  buttons.forEach(b=>b.disabled=true)
  $('receipt').hidden=true
  $('state').textContent=pending
  if(keys) $('balance').textContent='— TEST'
  try {
    await action()
  }catch{
    $('receipt').hidden=true
    $('state').textContent=slot && localStorage.getItem(slot)?pending:
      t('Could not verify. Check the network, address or balance.','Vérification impossible. Vérifiez le réseau, l’adresse ou le solde.')
  }finally{
    buttons.forEach(b=>b.disabled=false)
    $('retry').hidden=!(slot && localStorage.getItem(slot))
    $('send').disabled=$('fund').disabled=!$('retry').hidden
  }
}
const actions={create:()=>openWallet(false), recover:()=>openWallet(true), fund,send,retry,
  refresh:async()=>{await balance();$('state').textContent=t('Balance verified','Solde vérifié')}}
for(const [id,fn] of Object.entries(actions)) $(id).onclick=()=>run(fn)
run(async()=>{
  net=verifyProfile(await api('/profile'),pin)
  check(net.symbol==='TEST' && net.decimals===0)
  $('chain').textContent=net.chain+'\n'+pin
  $('start').hidden=false
  $('state').textContent=t('Keys stay in your browser.','Vos clés restent dans votre navigateur.')
  if(location.hash) await verify(location.hash.slice(1))
})
