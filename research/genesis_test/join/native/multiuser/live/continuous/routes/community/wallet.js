// The cursor lives only in the verified worker. IndexedDB stores a rollback
// barrier, never a substitute for the certificate or the fresh witness.
let scan=null, leaseUntil=0
function writable(){return !!view&&Date.now()<Math.min(leaseUntil,cfg.expiry)}
function pause(){
 leaseUntil=0
 if(cfg)cfg.expiry=0
}
function stopReader(){
 pause()
 worker?.close()
 worker=null;scan=null
}
async function startReader(){
 stopReader()
 const w=role()
 worker=w
 scan=cursor()
 const secret=await unlock()
 try{await w('unlock',secret,cfg.pins.chain)}finally{secret.fill(0)}
}
async function refreshLease(){
 try{
  const f=await jsonRead('/feed/'+scope)
  if(health(f,Date.now())!=='ready'||(view&&f.entries.at(-1).cid!==root))pause()
  return f
 }catch(e){pause();throw e}
}
function paymentRow(e,roots){
 return {id:e.txid,height:e.height,signed:e.signed.length,kind:e.kind,
  amount:e.amount,to:e.dest,sender:e.who,fee:e.fee,settlement:e.proof,cid:roots[e.height-1]}
}
function ordinary(e){return e.kind==='transfer'||e.kind==='sponsor_account'}
async function scanWallet(f,cid,prior){
 const raw=await routes.proof(cid)
 const m=manifestOf(raw)
 await routes.checkRoot(m,!f)
 const roots=await Promise.all(m.seals.map((_,i)=>rawCID(enc.encode(canon(prefixAt(m,i+1))))))
 allow(roots.at(-1)===cid&&(!f||roots.length===f.entries.length))
 if(prior?.cid)enforcePrefix(roots,prior)
 if(view)enforcePrefix(roots,{height:view.height,cid:root})
 if(!worker)await startReader()
 const step=(op,...args)=>{
  if(op==='begin_stream')return worker('wallet_history',args[0],cfg.pins)
  if(op==='finish_stream')return worker('wallet_view',args[0],prior)
  // The worker checks the stored tip, including for an already streamed prefix.
  return worker(op,args[0],null)
 }
 const next=await streamTo(step,scan,cfg,cid,{prior,readBlock:k=>
  k===cid?raw:blockText(location.origin,k,scan)})
 if(f)matchFeed(f,next.events,roots,cfg.pins.chain)
 next.activity=next.events.filter(e=>ordinary(e)&&(e.who===next.address||e.dest===next.address))
  .map(e=>paymentRow(e,roots))
 delete next.events
 await store('anchor',{height:next.height,tip:next.tip,cid})
 root=cid;view=next;bytes=scan.bytes
 await routes.verified(cid,m)
}
async function sync(requireCurrent=true){
 pause()
 try{
  const prior=await store('anchor')
  pending=await store('pending')
  let f
  try{f=await refreshLease()}
  catch(e){
   if(view||!prior?.cid||requireCurrent)throw e
   await scanWallet(null,prior.cid,prior)
   say('closed');draw();return
  }
  const cid=f.entries.at(-1).cid
  if(!worker||cid!==root||prior?.height!==view?.height||prior?.tip!==view?.tip||
     (prior?.cid&&prior.cid!==cid)){
   await scanWallet(f,cid,prior)
  }
  if(pending?.grant&&view.known){
   allow(view.activity.some(e=>e.kind==='sponsor_account'&&e.to===view.address))
   await store('pending',null);pending=null;say('done')
  }else if(pending?.grant&&pending.item&&pending.item.body.nonce<view.sponsor_nonce){
   // A different certified grant spent this sponsor nonce. No new request
   // is signed implicitly. Keep the superseded ID for reconciliation.
   await store('supersededGrant',pending.id)
   await store('pending',null);pending=null;say('superseded')
  }else if(pending?.id){
   const p=view.activity.find(x=>x.id===pending.id)
   if(p){
    await store('pending',null);pending=null;showProof(p);say('final')
   }
  }
  if(health(f,Date.now())==='ready'){
   const bundle=await credential(f)
   const until=1000*await worker('renew_room',bundle)
   allow(health(f,Date.now(),until)==='ready')
   cfg.expiry=f.until
   leaseUntil=Math.min(until,f.beat+45000)
  }
 }catch(e){
  stopReader()
  if(!view||requireCurrent)throw e
 }
 if(!writable()){
  say('closed')
  if(requireCurrent)throw Error('Paused')
 }else if(msg==='closed')say('')
 draw()
}
async function verify(p){
 if(!p||busy)return
 busy=true;draw();say('verifying')
 const reader=role()
 try{
  const cid=p.cid||root,raw=await routes.proof(cid),m=manifestOf(raw)
  await routes.checkRoot(m,true)
  const state=cursor()
  await streamTo(reader,state,cfg,cid,{readBlock:k=>k===cid?raw:blockText(location.origin,k,state)})
  const events=await reader('events')
  const e=events.find(x=>x.txid===p.id)
  allow(e&&ordinary(e)&&(!p.settlement||p.settlement===e.proof))
  const original=await rawCID(enc.encode(canon(prefixAt(m,e.height))))
  await routes.verified(cid,m)
  showProof({...paymentRow(e,[]),cid:original},true);say('checked')
 }catch{say('missing')}finally{reader.close();busy=false;draw()}
}
