// Only the approved transaction goes to the relay. Text is hashed by the wallet worker.
const jobLabels={
 job:['Job ID','Identifiant du mandat'],worker:['Worker','Prestataire'],reviewer:['Reviewer','Évaluateur'],
 arbiter:['Arbiter','Arbitre'],amount:['Escrow in TEST','Dépôt en TEST'],expires:['Expiry block','Bloc d’échéance'],
 spec:['Acceptance criteria','Critères d’acceptation'],evidence:['Work evidence','Preuve du travail'],
 verdict:['Review notes','Notes d’évaluation'],approve:['Approve the work','Approuver le travail']
}
function formForJob(){
 const action=$('action').value
 const fields=$('jobFields')
 fields.replaceChildren()
 resetQuote()
 for(const [name,value] of Object.entries(examples[action])){
  const label=document.createElement('label'),field=document.createElement('input')
  label.htmlFor=field.id='job-'+name
  label.textContent=tr(...jobLabels[name])
  label.dataset.jobLabel=name
  field.autocomplete='off'
  if(typeof value==='number'){
   field.type='number';field.min='1';field.step='1'
   field.value=name==='expires'?(view?.height||0)+24:value
  }else if(typeof value==='boolean')field.type='checkbox'
  else if(['worker','reviewer','arbiter'].includes(name))field.setAttribute('list','accounts')
  else if(name==='job'&&action!=='job_commission')field.setAttribute('list','jobIDs')
  else if(name!=='job')field.maxLength=2048
  field.oninput=()=>{
   resetQuote()
   if(name==='job')fillJob()
  }
  fields.append(label,field)
 }
 fillJob()
}
function fillJob(){
 const action=$('action').value
 if(!view||!action)return
 const job=view.jobs[$('job-job').value.trim()]
 const inherited={job_submit:['spec'],job_review:['spec','evidence'],job_accept:['spec','evidence','verdict']}
 for(const field of inherited[action]||[]){
  const n=$('job-'+field)
  n.readOnly=true;n.value=job?.[field]||''
 }
}
function translateJob(){
 for(const l of document.querySelectorAll('[data-job-label]'))l.textContent=tr(...jobLabels[l.dataset.jobLabel])
 $('jobHint').textContent=tr('Use four distinct accounts. Share criteria and work privately. Only their commitments are recorded.','Utilisez quatre comptes distincts. Échangez les critères et le travail en privé. Seules leurs empreintes sont inscrites.')
}
async function jobTerms(action){
 const terms={}
 for(const [name,value] of Object.entries(examples[action])){
  const n=$('job-'+name),s=n.value.trim()
  if(typeof value==='boolean')terms[name]=n.checked
  else if(typeof value==='number'){
   allow(/^[1-9][0-9]*$/.test(s)&&Number.isSafeInteger(Number(s)))
   terms[name]=Number(s)
  }else{
   allow(s)
   terms[name]=['spec','evidence','verdict'].includes(name)&&!n.readOnly?
       await worker('commit_job_text',name,s):s
  }
 }
 return terms
}
$('action').onchange=formForJob
formForJob()
