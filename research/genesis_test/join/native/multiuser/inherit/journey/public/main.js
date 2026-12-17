'use strict'
const $=id=>document.getElementById(id)
const words={
 history:['· Certified history','· Historique certifié'],title:['Verify a TEST receipt.','Vérifiez un reçu TEST.'],
 intro:['Check a payment and two funded Jobs on one TEST history. Your browser verifies the signatures. No wallet needed.',
 'Vérifiez un paiement et deux mandats financés sur une même chaîne TEST. Votre navigateur vérifie les signatures sans portefeuille.'],
 try:['Verify the first payment →','Vérifier le premier paiement →'],
 state:['Read-only · Live participation is closed','Lecture seule · Participation fermée'],
 limits:['This team-run trial used valueless TEST. Wallets and new transactions are unavailable. Never enter a recovery code here.',
 'Cet essai de l’équipe utilise des TEST sans valeur. Les portefeuilles et les nouvelles opérations sont indisponibles. Ne saisissez jamais de code de récupération ici.'],
 explore:['Explore the trial','Explorer l’essai'],blocks:['blocks','blocs'],check:['Local verification','Vérification locale'],
 more:['More receipts','Autres reçus'],chain:['Chain identity','Identité de la chaîne'],
 method:['Each check starts from the pinned first checkpoint. Your browser reads the raw blocks, verifies their content and replays native rules through the selected receipt. A first visit may download about 35 MB. Historical evidence cannot establish current availability.',
 'Chaque vérification part du premier point de contrôle fixé. Le navigateur lit les blocs bruts, vérifie leur contenu et rejoue les règles natives jusqu’au reçu choisi. La première visite peut nécessiter environ 35 Mo. Ces preuves historiques ne garantissent pas la disponibilité actuelle.'],
 inventory:['File hashes','Empreintes des fichiers'],source:['Source and tests ↗','Code et essais ↗'],
 earlier:['Earlier archive · Separate chain ↗','Archives antérieures · Chaîne distincte ↗'],
 copy:['Copy receipt link','Copier le lien du reçu'],copied:['Link copied','Lien copié'],
 verifying:['Verifying block','Vérification du bloc'],success:['Receipt verified','Reçu vérifié'],
 failed:['Could not verify. Check this link and try again.','Vérification impossible. Vérifiez le lien et réessayez.'],
 id:['Transaction','Opération'],fee:['Fee','Frais'],height:['Block','Bloc'],signed:['Validator signatures','Signatures de validation'],
 sender:['Submitted by','Auteur'],head:['Checkpoint','Point de contrôle'],settlement:['Settlement proof hash','Empreinte de la preuve de règlement'],
 sponsor:['Sponsor','Commanditaire'],worker:['Worker','Prestataire'],reviewer:['Reviewer','Évaluateur'],
 total:['Total debit','Débit total'],remaining:['Remaining escrow','Dépôt restant'],
 to:['Recipient','Destinataire'],amount:['Amount','Montant'],job:['Job','Mandat'],asset:['Escrow amount','Montant du dépôt'],
 origin:['History CID','CID de l’historique'],title3:['First payment · 7 TEST','Premier paiement · 7 TEST'],
 title5:['Payment after route loss','Paiement après la perte du relais'],title14:['First Job · 40 TEST settled','Premier mandat · 40 TEST réglés'],
 title21:['Second Job · 5 TEST settled','Deuxième mandat · 5 TEST réglés'],title23:['Worker cancellation · 4 TEST returned','Annulation par le prestataire · 4 TEST rendus'],
 title27:['Payment after the upgrade','Paiement après la mise à niveau'],
 ordinary:['Verify transaction','Vérifier l’opération'],job_submit:['Work submitted','Travail remis'],job_accept:['Work accepted','Travail accepté'],
 job_commission:['Escrow funded','Dépôt effectué'],job_settle:['Job settled','Mandat réglé'],job_cancel:['Escrow returned','Dépôt rendu'],
 job_review:['Review recorded','Évaluation enregistrée'],transfer:['Payment','Paiement']
}
let fr=navigator.language.startsWith('fr'),session=0,active=null,outcome=null,progress=null
const t=key=>words[key][fr?1:0]
const featured=[3,5,14,21,23,27]
function label(row){return t(words['title'+row.h]?'title'+row.h:'ordinary')}
function fragment(row){return '#receipt/'+row.cid+'/'+row.id}
function select(row){
 const hash=fragment(row)
 if(location.hash===hash)verify()
 else location.hash=hash
}
function view(){
 document.documentElement.lang=fr?'fr':'en'
 $('language').textContent=fr?'EN':'FR'
 for(const el of document.querySelectorAll('[data-label]'))el.textContent=t(el.dataset.label)
 $('height').textContent=chain.height
 $('chain').textContent=chain.pins.chain
 for(const k of ['list','additional'])$(k).replaceChildren()
 for(const row of chain.receipts){
  const button=document.createElement('button'),number=document.createElement('small'),name=document.createElement('span'),arrow=document.createElement('em')
  button.className='item';number.textContent='#'+row.h;name.textContent=label(row);arrow.textContent='↗'
  button.append(number,name,arrow);button.onclick=()=>select(row)
  $(featured.includes(row.h)?'list':'additional').append(button)
 }
 render()
}
function render(){
 $('result').hidden=!outcome?.found
 $('progress').hidden=!progress
 if(progress){
  const [h,n]=progress
  $('progress').max=n;$('progress').value=h
  $('status').textContent=t('verifying')+' '+h+' / '+n
 }else if(outcome?.found){
  const v=outcome.found,j=outcome.jobs[v.job]
  $('status').textContent='✓ '+t('success')
  $('summary').textContent=t(v.action||'transfer')+' · '+(j?v.job:v.sender+' → '+v.to)
  const items={height:v.height,signed:v.signed,sender:v.sender}
  if(v.job){Object.assign(items,{job:v.job,sponsor:j.sponsor,worker:j.worker,reviewer:j.reviewer,asset:j.amount+' TEST',remaining:j.escrow+' TEST'})}else{items.to=v.to;items.amount=v.amount+' TEST'}
  items.fee=v.fee+' TEST'
  if(!j||v.action==='job_commission')items.total=((j?j.amount:v.amount)+v.fee)+' TEST'
  Object.assign(items,{id:v.id,settlement:v.settlement,head:outcome.head,origin:outcome.cid})
  $('info').replaceChildren()
  for(const [k,v] of Object.entries(items)){
   const dt=document.createElement('dt'),dd=document.createElement('dd')
   dt.textContent=t(k);dd.textContent=v;$('info').append(dt,dd)
  }
 }else $('status').textContent=t('failed')
}
async function verify(){
 const n=++session
 active?.close();active=null;outcome=null;progress=null
 $('verifier').hidden=!location.hash
 if(!location.hash)return
 const r=chain.receipts.find(row=>fragment(row)===location.hash)
 $('copy').textContent=t('copy')
 $('verifier').scrollIntoView()
 if(!r){render();return}
 progress=[0,r.h];render()
 const w=active=role()
 const timer=setTimeout(()=>{if(n===session){session++;w.close();progress=null;outcome=null;render()}},180000)
 try{
  const value=await streamTo(w,cursor(),{pins:chain.pins,providers:[location.origin]},r.cid,
    {selected:r.id,progress:(h,m)=>{if(n===session){progress=[h,m];render()}}})
  if(value.height!==r.h||value.found?.height!==r.h||value.found?.id!==r.id)throw Error('wrong receipt')
  if(n===session)outcome={...value,cid:r.cid}
 }catch{if(n===session)outcome=null}
 finally{clearTimeout(timer);w.close();if(n===session){progress=null;render()}}
}
$('language').onclick=()=>{fr=!fr;view()}
$('try').onclick=()=>select(chain.receipts.find(x=>x.h===3))
$('copy').onclick=async()=>{
 if(!outcome?.found)return
 const url=location.origin+'/#receipt/'+outcome.cid+'/'+outcome.found.id
 try{await navigator.clipboard.writeText(url);$('copy').textContent=t('copied')}catch{window.prompt(t('copy'),url)}
}
window.addEventListener('hashchange',verify)
view();verify()
