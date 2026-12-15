'use strict'
const $=id=>document.getElementById(id)
let fr=navigator.language.startsWith('fr')
const words={
 archive:['Read-only archive','Archives en lecture seule'], test:['TEST · No monetary value','TEST · Sans valeur monétaire'],
 title:['Verify a receipt','Vérifier un reçu'],
 intro:['Explore a payment or follow a Job from funding to payout. Your browser checks the signed history. The live network is closed.','Examinez un paiement ou suivez un mandat du financement au versement. Votre navigateur vérifie l’historique signé. Le réseau est fermé.'],
 continuity:['One chain · two Jobs','Une chaîne · deux mandats'],
 continuityScope:['21 blocks from one browser rehearsal. The wallet that sent 7 TEST at block 3 funded both Jobs. Select a block to check what changed. All roles ran on one machine.','21 blocs d’un essai dans le navigateur. Le portefeuille qui a envoyé 7 TEST au bloc 3 a financé les deux mandats. Sélectionnez un bloc pour examiner les changements. Tous les rôles étaient sur un seul appareil.'],
 artifact:['Reconciled history','Historique vérifié'],charges:['Fees in report','Frais du rapport'],grants:['Grants in report','Attributions du rapport'],sent:['Visitor payments','Paiements des visiteurs'],
 worker:['Worker','Prestataire'],sponsor:['Sponsor','Commanditaire'],workName:['Job ID','Identifiant du mandat'],
 overlap:['Payments','Paiements'],prior:['Earlier trial','Essai précédent'],jobs:['Job escrow','Mandat et dépôt'],
 paymentScope:['Seven blocks from the overlapping grant trial. This temporary chain has no Compute.','Sept blocs de l’essai avec demandes simultanées. Cette chaîne temporaire ne prend pas en charge Compute.'],
 priorScope:['Eight blocks from a separate payment trial. Balances belong only to this history.','Huit blocs d’un essai de paiement distinct. Les soldes appartiennent uniquement à cet historique.'],
 jobScope:['Separate 11-block native trial with simulated participants. The Job reconciled the seven-block trial. No live Jobs or guest Wasm execution.','Essai natif distinct de onze blocs avec participants simulés. Le mandat a vérifié les comptes de l’essai de sept blocs. Aucun mandat en direct ni exécution de code Wasm invité.'],
 retry:['Try again','Réessayer'],start:['Opening the archive…','Ouverture des archives…'],blocks:['Checking content IDs','Vérification des identifiants de contenu'],
 engine:['Loading the local verifier…','Chargement du vérificateur local…'],replay:['Verifying signatures and replaying blocks…','Vérification des signatures et des blocs…'],
 failed:['Verification stopped. No receipt confirmed.','Vérification interrompue. Aucun reçu confirmé.'],
 unknown:['This receipt is outside the archive.','Ce reçu ne figure pas dans les archives.'],
 wait:['The first check downloads the verifier and proofs. Leave this tab open.','La première vérification télécharge le vérificateur et les preuves. Gardez cet onglet ouvert.'],
 verified:['✓ Verified at issuance','✓ Vérifié à l’émission'],coverage:['blocks · matches native replay','blocs · concordance avec la vérification native'],
 share:['Copy receipt link','Copier le lien'],copied:['Link copied','Lien copié'],export:['Save report','Enregistrer le rapport'],
 history:['Certified history','Historique certifié'],details:['Receipt identifiers','Identifiants du reçu'],
 how:['What does this prove?','Que prouve cette vérification ?'],
 explain:['This page retrieves archived blocks by content ID from this site. It checks the witness chain and both signature families, executes the native rules and compares every block with the native reference. It cannot establish a current balance, live quorum or independent IPFS availability.','Cette page récupère les blocs sur ce site selon leur identifiant de contenu. Elle vérifie les témoins et les deux familles de signatures, applique les règles natives et compare chaque bloc à la référence native. Elle ne confirme ni le solde actuel, ni un quorum actif, ni la disponibilité indépendante sur IPFS.'],
 trust:['You trust this site to deliver the verifier and its starting points. For an independent check, use the source and hashes in the evidence register. A report alone is not a proof. No wallet or recovery code is needed.','Vous faites confiance au site pour fournir le vérificateur et ses points de départ. Pour une vérification indépendante, utilisez le code et les empreintes du registre. Le rapport seul ne constitue pas une preuve. Aucun portefeuille ni code de récupération requis.'],
 hashes:['File hashes','Empreintes'],source:['Source & recovery','Code et récupération'],record:['Evidence register','Registre des preuves'],
 transfer:['Payment','Paiement'],sponsor_account:['Grant','Attribution'],compute:['Compute activated','Activation de Compute'],commerce:['Commerce activated','Activation de Commerce'],
 job_commission:['Job funded','Mandat financé'],job_submit:['Work submitted','Travail remis'],job_review:['Review approved','Évaluation favorable'],job_accept:['Work accepted','Travail accepté'],job_settle:['Worker paid','Versement au prestataire'],replace_validator:['Validator replaced','Validateur remplacé'],
 fee:['Fee','Frais'],debit:['Total debit','Débit total'],votes:['Validator signatures','Signatures de validation'],
 escrow:['In escrow after block','Dépôt après ce bloc'],block:['Block','Bloc'],net:['Net worker credit','Crédit net du prestataire'],
 from:['From','De'],destination:['To','À'],evidence:['Job evidence','Preuve du mandat'],verdict:['Verdict','Verdict'],tx:['Transaction','Transaction'],root:['Archive root','Racine des archives'],chain:['Chain','Chaîne'],genesis:['Genesis SHA-256','Genèse SHA-256'],receipt:['Receipt CID','CID du reçu'],state:['State commitment','Engagement d’état'],settlement:['Settlement digest','Empreinte du règlement'],actor:['Submitted by','Soumis par'],native:['Native comparison SHA-256','Comparaison native SHA-256']
}
const t=k=>words[k][fr?1:0]
for(let i=0;i<46;i++){
  const p=document.createElementNS('http://www.w3.org/2000/svg','path')
  const a=i*1.3
  p.setAttribute('d',`M250 130 C${165-a} ${-15+a} ${40+a} ${3-a} ${30+a} 130 S${156-a} ${272-a} 250 130 S${460-a} ${3-a} ${470-a} 130 S${340+a} ${272-a} 250 130`)
  document.querySelector('#orbit g').append(p)
}
let state={phase:'start'}, worker, timer, request
const short=v=>v.length>20?v.slice(0,10)+'…'+v.slice(-6):v
function pair(el,key,value){
  const dt=document.createElement('dt'),dd=document.createElement('dd')
  dt.textContent=t(key);dd.textContent=value;el.append(dt,dd)
}
function urlFor(i){
  const url=new URL(location.pathname,location.origin)
  url.hash='receipt/'+state.pin.root+'/'+state.result.events[i].id
  return url.href
}
function render(){
  document.documentElement.lang=fr?'fr':'en'
  $('lang').textContent=fr?'EN':'FR'
  document.querySelectorAll('[data-t]').forEach(el=>el.textContent=t(el.dataset.t))
  const {phase,pin,result,at,done,count,receipts}=state
  const active=pin?.kind || (['continuity','overlap','prior','jobs'].includes(request)?request:null)
  document.querySelectorAll('[data-run]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.run===active))
  $('scope').textContent=active?t(active==='continuity'?'continuityScope':active==='jobs'?'jobScope':active==='prior'?'priorScope':'paymentScope'):''
  $('verified').hidden=phase!=='verified'
  $('loading').hidden=phase==='verified'
  $('notice').textContent=''
  if(phase!=='verified'){
    const failed=['unknown','failed'].includes(phase)
    $('label').textContent=t(phase)+(done?' · '+done+' / '+count:'')
    const bar=document.querySelector('progress')
    bar.hidden=failed
    if(done){bar.max=count;bar.value=done}else bar.removeAttribute('value')
    $('why').textContent=failed?'':t('wait')
    $('retry').hidden=!failed
    return
  }
  const e=result.events[at], paid=e.kind==='job_settle', funded=e.kind==='job_commission'
  const job=pin.kind==='continuity'?e.work:result.job
  const amount=paid||funded?job.amount:e.amount
  $('status').textContent=t('verified')
  $('coverage').textContent=pin.height+' '+t('coverage')
  $('event').textContent=amount==null?t('history'):t(e.kind)
  $('height').textContent=t('block')+' '+e.height
  $('amount').textContent=amount==null?t(e.kind):amount+' TEST'
  $('flow').textContent=e.to?short(e.actor)+' → '+short(e.to):
    (paid||funded?short(job.sponsor)+' → '+short(job.worker):t('actor')+' · '+e.actor)
  const facts=$('facts'),ids=$('ids')
  facts.replaceChildren();ids.replaceChildren()
  pair(facts,'fee',e.fee+' TEST')
  if(e.amount!=null||funded)pair(facts,'debit',(amount+e.fee)+' TEST')
  if(paid)pair(facts,'net',(amount-e.fee)+' TEST')
  if(job)pair(facts,'escrow',e.escrow+' TEST')
  pair(facts,'votes',e.votes)
  for(const [k,v] of Object.entries({tx:e.id,from:e.actor,destination:e.to,sponsor:job?.sponsor,worker:job?.worker,evidence:job?.evidence,verdict:job?.verdict,settlement:e.settlement,receipt:receipts?.[at],state:e.state,root:pin.root,chain:pin.chain,genesis:pin.genesis,native:pin.expected})){
    if(v)pair(ids,k,v)
  }
  if(pin.kind==='continuity'&&job)pair(facts,'workName',e.height>=17?'join-followup':'join-qualification')
  if(e.artifact){
    pair(facts,'artifact',e.artifact.blocks+(fr?' blocs':' blocks'))
    pair(facts,'grants',e.artifact.grants)
    pair(facts,'sent',e.artifact.sent+' TEST')
    pair(facts,'charges',e.artifact.fees+' TEST')
  }
  $('timeline').replaceChildren(...result.events.map((event,i)=>{
    const b=document.createElement('button'),n=document.createElement('span')
    b.setAttribute('aria-current',i===at)
    n.textContent=String(event.height).padStart(2,'0')
    const quantity=event.amount??(['job_commission','job_settle'].includes(event.kind)?(event.work||result.job)?.amount:null)
    b.append(n,t(event.kind)+(quantity==null?'':' · '+quantity+' TEST'))
    b.onclick=()=>{history.pushState(null,'',urlFor(i));state.at=i;render();$('line').scrollIntoView({block:'nearest'})}
    return b
  }))
}
function openReceipt(){
  clearTimeout(timer);worker?.terminate()
  request=location.hash.slice(1)||'continuity'
  state={phase:'start'};render()
  function fail(){worker?.terminate();clearTimeout(timer);state={phase:'failed'};render()}
  try{
    const current=worker=new Worker('verify.js')
    timer=setTimeout(fail,240000)
    current.onerror=()=>{if(current===worker)fail()}
    current.onmessage=({data})=>{
      if(current!==worker)return
      if(['verified','failed','unknown'].includes(data.phase)){clearTimeout(timer);current.terminate()}
      state=data;render()
    }
    worker.postMessage(request)
  }catch{fail()}
}
document.querySelectorAll('[data-run]').forEach(b=>b.onclick=()=>{
  if(location.hash==='#'+b.dataset.run)openReceipt()
  else location.hash=b.dataset.run
})
$('lang').onclick=()=>{fr=!fr;render()}
$('retry').onclick=openReceipt
$('share').onclick=async()=>{
  const url=urlFor(state.at)
  try{await navigator.clipboard.writeText(url);$('notice').textContent=t('copied')}
  catch{window.prompt(t('share'),url)}
}
$('export').onclick=()=>{
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify({...state,scope:'historical-TEST-only'},null,2)],{type:'application/json'}))
  a.download='TEST-'+state.result.events[state.at].id+'.json'
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
window.onhashchange=openReceipt
openReceipt()
