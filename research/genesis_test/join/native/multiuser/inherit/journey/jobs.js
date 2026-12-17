Object.assign(dictionary,{
 task:['Commission a check of grants, transfers and fees through a certified block.','Faites vérifier les attributions, les virements et les frais jusqu’à un bloc certifié.'],
 job:['Job name','Nom du mandat'],worker:['Worker','Prestataire'],reviewer:['Reviewer','Évaluateur'],
 arbiter:['Arbiter','Arbitre'],expires:['Expiry block','Bloc d’échéance'],source:['History CID','CID de l’historique'],
 spec:['Specification','Cahier des charges'],evidence:['Evidence','Preuve'],challenge:['Challenge','Contestation'],
 verdict:['Verdict','Verdict'],decision:['Decision','Décision'],yes:['Approve','Approuver'],no:['Reject','Refuser'],
 escrow:['Escrow','Dépôt'],total:['Total debit','Débit total'],fee:['Fee','Frais'],locked:['Jobs require active Compute','Mandats disponibles dès l’activation de Compute']
})
let quote=null
const actions={
 job_commission:['job','worker','reviewer','arbiter','amount','expires','source'],
 job_submit:['job','spec','evidence'],job_review:['job','spec','evidence','verdict','decision'],
 job_accept:['job','spec','evidence','verdict'],job_dispute:['job','challenge'],
 job_settle:['job'],job_refund:['job'],job_cancel:['job']
}
for(const k of Object.keys(actions))$('action').add(new Option(t(k),k))
function resetQuote(){quote=null;$('review').textContent='';$('signJob').hidden=true}
function fillJob(){
 const job=view.jobs[$('j-job').value]
 if(!job)return
 for(const k of ['spec','evidence','verdict']){
  if($('j-'+k))$('j-'+k).value=job[k]||''
 }
}
function fields(){
 resetQuote()
 const content=$('fields')
 content.replaceChildren()
 for(const name of actions[$('action').value]){
  const label=document.createElement('label'),choice=name==='decision'
  const input=document.createElement(choice?'select':'input')
  label.htmlFor=input.id='j-'+name
  label.dataset.i=name;label.textContent=t(name)
  if(choice){
   input.add(new Option('—',''));input.add(new Option(t('yes'),'yes'));input.add(new Option(t('no'),'no'))
  }else{
   input.autocomplete='off';input.spellcheck=false;input.autocapitalize='off'
   if(['worker','reviewer','arbiter'].includes(name))input.setAttribute('list','accounts')
   if(['expires','amount'].includes(name))input.inputMode='numeric'
   input.value=({expires:view.height+24,source:root})[name]||''
  }
  input.oninput=()=>{resetQuote();if(name==='job'&&$('action').value!=='job_commission')fillJob()}
  content.append(label,input)
 }
}
$('action').onchange=fields
$('fund').onclick=()=>{
 $('form').hidden=$('address').hidden=$('proof').hidden=true
 $('jobs').hidden=false;$('action').value='job_commission';fields();$('jobs').scrollIntoView()
}
function renderJobs(){
 const blocked=busy||!!pending||!!receiptGate
 $('fund').disabled=blocked||!view.enabled||!view.known
 $('fund').textContent=t(view.enabled?'job_commission':'locked')
 if(quote?.tip!==view.tip)resetQuote()
 for(const option of $('action').options)option.textContent=t(option.value)
 for(const el of $('jobs').querySelectorAll('button,input,select'))el.disabled=blocked
 $('obligations').replaceChildren(...Object.entries(view.jobs).filter(([,j])=>
   [j.sponsor,j.worker,j.reviewer,j.arbiter].includes(view.address)).map(([id,j])=>{
    const d=document.createElement('details'),title=document.createElement('summary'),text=document.createElement('p')
    title.textContent=id+' · '+j.status+' · '+t('escrow')+' '+j.escrow+' TEST'
    text.textContent=['worker','reviewer','arbiter','expires','spec','evidence','verdict'].filter(k=>j[k]).map(k=>t(k)+' · '+j[k]).join('\n')
    d.append(title,text);return d
 }))
}
$('previewJob').onclick=()=>run(async()=>{
 resetQuote();say('start');await sync()
 if(pending||receiptGate)return say('stuck')
 const action=$('action').value,terms={}
 for(const name of actions[action]){
  const v=$('j-'+name).value.trim()
  if(!v)return say('refused')
  if(name==='source'){
   const reader=role()
   try{
    await streamTo(reader,cursor(),cfg,v,{progress})
    terms.spec=await reader('mission_spec',v)
   }finally{reader.close()}
  }else if(name==='decision')terms.approve=v==='yes'
  else if(['amount','expires'].includes(name)){
   if(!/^[1-9][0-9]*$/.test(v)||!Number.isSafeInteger(Number(v)))return say('refused')
   terms[name]=Number(v)
  }else terms[name]=v
 }
 quote=await worker('quote_job',action,terms,null)
 if(!quote)return say('refused')
 const {fee,input}=quote.body.payload
 const total=fee+(action==='job_commission'?input.amount:0)
 $('review').textContent=[t(action),...Object.entries(input).map(([k,v])=>
   k==='approve'?t('decision')+' · '+t(v?'yes':'no'):t(k)+' · '+v),
   t('fee')+' · '+fee+' TEST',t('total')+' · '+total+' TEST'].join('\n')
 $('signJob').hidden=false;say('')
})
$('signJob').onclick=()=>run(async()=>{
 const selected=quote
 resetQuote();await sync()
 if(pending||receiptGate||!selected||selected.tip!==view.tip)return say('refused')
 const {action,input}=selected.body.payload
 const signed=await worker('sign_job',action,input,selected)
 if(!signed)return say('refused')
 allow(canon(signed.item.body)===canon(selected.body))
 pending=signed;await store('pending',pending,'add');await resume()
})
