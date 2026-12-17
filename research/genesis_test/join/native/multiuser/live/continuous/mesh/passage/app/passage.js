
// Content-addressed public TEST cache. No wallet, lease or trusted execution snapshot.
const linkedStore=(()=>{
 let connection
 async function open(){
  if(!connection)connection=new Promise((resolve,reject)=>{
   const r=indexedDB.open('sovereign-public-proofs-1',1)
   r.onupgradeneeded=()=>{for(const k of ['bytes','slots','tx','floors'])r.result.createObjectStore(k)}
   r.onsuccess=()=>resolve(r.result)
   r.onerror=()=>reject(r.error)
  })
  return connection
 }
 async function action(name,write,run){
  const db=await open()
  return new Promise((resolve,reject)=>{
   const tx=db.transaction(name,write?'readwrite':'readonly')
   const req=run(tx.objectStore(name),tx)
   tx.oncomplete=()=>resolve(req?.result)
   tx.onabort=()=>reject(tx.error||Error('Conflicting proof'))
  })
 }
 const get=(name,k)=>action(name,false,s=>s.get(k))
 const set=(name,k,v)=>action(name,true,s=>s.put(v,k))
 function record(name,key,value,advance){
  return action(name,true,(s,tx)=>{
   const q=s.get(key)
   q.onsuccess=()=>{
    const old=q.result
    if(old===undefined||(advance&&old.height<value.height))s.put(value,key)
    else if((!advance||old.height===value.height)&&canon(old)!==canon(value))tx.abort()
   }
  })
 }
 async function proof(k,state,limit=1048576){
  requireStream(rawID(k),'Invalid object reference')
  let buf=await get('bytes',k)
  if(buf instanceof ArrayBuffer&&buf.byteLength<=limit&&await rawCID(buf)===k){
   state.hits=(state.hits||0)+1
   return new TextDecoder('utf-8',{fatal:true}).decode(buf)
  }
  const txt=await routes.proof(k)
  buf=enc.encode(txt)
  requireStream(buf.byteLength<=limit&&await rawCID(buf)===k,'Digest or object size')
  state.requests++;state.bytes+=buf.byteLength
  try{await set('bytes',k,buf.buffer)}
  catch(e){
   // Evict only disposable proof bytes on quota pressure. A full transaction
   // index or lost progress record pauses verification, never relaxes it.
   if(e.name!=='QuotaExceededError')throw e
   await action('bytes',true,s=>s.clear())
   await set('bytes',k,buf.buffer)
  }
  return txt
 }
 return {get,set,record,proof}
})()

async function migrateRoot(cid,height,stats){
 const m=manifestOf(await linkedStore.proof(cid,stats))
 requireStream(m.seals.length===height,'Old anchor height')
 let previous=null
 for(let i=0;i<height;i++){
  previous=await rawCID(enc.encode(canon({schema:'node-native-chunk-1',height:i+1,previous,
   profile:m.profile,seals:m.seals[i],checkpoints:m.checkpoints[i],receipts:m.receipts[i]})))
 }
 return previous
}
async function passage(w,state,cfg,cid,{feed=null,prior=null,selected=null,progress,live=false}={}){
 const started=performance.now(),db=linkedStore,pins=cfg.pins,ns=pins.cid
 const get=(k,limit)=>db.proof(k,state,limit)
 const chunk=async k=>{
  const text=await get(k,4096),m=JSON.parse(text)
  requireStream(canon(m)===text&&Object.keys(m).length===7&&m.schema==='node-native-chunk-1'&&
   Number.isSafeInteger(m.height)&&m.height>0&&[m.profile,m.seals,m.checkpoints,m.receipts].every(rawID)&&
   (m.height===1?m.previous===null:rawID(m.previous)),'Invalid linked header')
  return m
 }
 const top=await chunk(cid),n=top.height,at=state.height
 const floor=feed?await db.get('floors',ns):null
 const anchors=[prior,floor,...(feed?.constraints||[])].filter(Boolean).map(x=>({...x}))
 if(feed){
  const a=await routes.boundary()
  anchors.push({height:a.height,cid:a.root,legacy:true})
 }
 for(const a of anchors){
  requireStream(Number.isSafeInteger(a.height)&&a.height>=1&&a.height<=n&&rawID(a.cid),'Rollback')
  if(a.legacy)a.cid=await migrateRoot(a.cid,a.height,state)
 }
 requireStream(n>at&&(!state.linked||state.profile===top.profile),'Stale or different history')
 if(!at){
  await w('linked_begin',await get(top.profile),pins,live,selected)
  state.linked=true;state.profile=top.profile;state.events=[];state.mine=[];state.count=0
  state.selected=null;state.previous=null;state.grant=null
 }
 // Reject unauthenticated heights before allocating the reverse index.
 const tip=await w('linked_tip',JSON.parse(await get(top.checkpoints)),n)
 if(feed){
  const e=feed.entries[0]
  requireStream(feed.entries.length===1&&e.cid===cid&&e.chain===pins.chain&&e.height===n&&e.tip===tip,'Unbound head')
 }
 let k=cid
 for(let h=n;h>at;h--){
  const m=h===n?top:await chunk(k)
  requireStream(m.height===h&&m.profile===top.profile,'Broken ancestry')
  for(const a of anchors)if(h===a.height)requireStream(k===a.cid,'Conflicting prefix')
  if(h===1){
   const first={schema:'join-native-history-1',profile:m.profile,seals:[m.seals],checkpoints:[m.checkpoints],receipts:[m.receipts]}
   requireStream(await rawCID(enc.encode(canon(first)))===pins.cid,'Wrong initial commitment')
  }
  await db.set('slots',[ns,h],k)
  k=m.previous
  if((n-h)%16===0||h===at+1)progress?.(n-h+1,n-at,'locating')
 }
 requireStream(k===state.previous,'Changed verified prefix')
 for(const a of anchors)if(a.height<=at){
  requireStream(await db.get('slots',[ns,a.height])===a.cid,'Earlier prefix changed')
  if(a.height===at&&a.tip)requireStream(a.tip===state.tip,'Tip mismatch')
 }
 for(let h=at+1;h<=n;h++){
  k=await db.get('slots',[ns,h])
  const m=await chunk(k)
  requireStream(m.height===h&&m.previous===state.previous&&m.profile===top.profile,'Changed header')
  const batch=await Promise.all([m.seals,m.checkpoints,m.receipts].map(x=>get(x)))
  state.maxBatch=Math.max(state.maxBatch,batch.reduce((s,v)=>s+v.length,0))
  const step=await w('linked_step',batch)
  requireStream(step.height===h&&step.events.length<=64,'Wrong execution height or batch')
  for(const a of anchors)if(a.height===h&&a.tip)requireStream(a.tip===step.tip,'Retained tip differs')
  for(const e of step.events){
   requireStream(e.height===h&&e.block===step.tip&&hashID(e.txid),'Wrong execution event')
   await db.record('tx',[ns,e.txid],{height:h,cid:k},false)
   e.cid=k;state.count++
   if(e.txid===selected)state.selected=e
   if(live&&[e.who,e.dest].includes(step.address)&&['sponsor_account','transfer'].includes(e.kind)){
    if(e.kind==='sponsor_account')state.grant=e
    state.mine.push(e)
    if(state.mine.length>32)state.mine.shift()
   }
  }
  state.events=state.events.concat(step.events).slice(-Math.max(32,step.events.length))
  state.height=h;state.tip=step.tip;state.previous=k
  progress?.(h,n,'checking')
 }
 const summary=await w('linked_end')
 requireStream(state.previous===cid&&summary.height===n&&summary.tip===tip&&
  (!selected||live||state.selected?.txid===selected),'Incomplete verification')
 if(feed)requireStream(canon(feed.entries[0].ids)===canon(state.events.filter(e=>e.height===n).map(e=>e.txid)),'Wrong transaction hints')
 const anchor={height:n,cid,tip,linked:true}
 if(feed)await db.record('floors',ns,anchor,true)
 state.ms+=Math.round(performance.now()-started)
 const mine=state.mine.slice()
 if(state.grant&&!mine.includes(state.grant))mine.unshift(state.grant)
 return {...summary,events:state.events,chosen:state.selected,mine,anchor,total:state.count}
}
