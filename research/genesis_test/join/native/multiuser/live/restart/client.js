// Test-only no-wallet viewer or separate disposable holder, one browser context per role.
let w,state,cfg,view,lastProof,backupKey,box,iv,activeID
const pageID=crypto.randomUUID()
const recorded=[]
async function openClient({anchor,restore=false,holder=false,selected=null}){
 cfg={pins:anchor,providers:[location.origin]}
 const binding=enc.encode(anchor.chain)
 if(holder&&!restore){
  backupKey=await crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt'])
  iv=crypto.getRandomValues(new Uint8Array(12))
  const seed=crypto.getRandomValues(new Uint8Array(32))
  box=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:binding},backupKey,seed)
  seed.fill(0)
 }
 w=role()
 state=cursor()
 if(holder){
  const seed=new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv,additionalData:binding},backupKey,box))
  try{await w('unlock',seed,anchor.chain)}finally{seed.fill(0)}
 }
 return observe({live:holder,selected})
}
async function observe(options={}){
 const hint=await jsonRead('/tip')
 if(hint.pending&&!recorded.includes(hint.pending)){
  document.body.textContent='Pending '+hint.pending
  activeID=hint.pending
  return {pending:activeID,pageID}
 }
 view=await streamTo(w,state,cfg,hint.root,options)
 const events=await w('events')
 if(new Set(events.map(e=>e.txid)).size!==events.length||
    recorded.some((id,i)=>events[i]?.txid!==id))throw Error('Viewer prefix mismatch')
 const added=events.slice(recorded.length)
 if(activeID&&!added.some(e=>e.txid===activeID))throw Error('Pending transaction absent')
 activeID=null
 recorded.push(...added.map(e=>e.txid))
 document.body.textContent=events.map(e=>'Finalized #'+e.height+' '+e.txid).join('\n')
 return {pageID,height:view.height,added:added.map(e=>e.txid),head:view.tip,
         holder:view.known?{address:view.address,balance:view.balance,nonce:view.nonce}:null,
         proof:view.found?.settlement??null,last:events.at(-1).proof}
}
