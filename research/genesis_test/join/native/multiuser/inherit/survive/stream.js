// CIDv1 raw blocks. One <=1 MiB manifest, one triple in flight, no history cache.
function cursor(){
 return {height:0,prefix:null,bytes:0,maxBatch:0,requests:0,ms:0,heap:[]}
}
function requireStream(ok,msg){if(!ok)throw Error(msg)}
async function blockText(base,cid,stats){
 requireStream(typeof cid==='string'&&/^bafkrei[a-z2-7]{52}$/.test(cid),'Invalid CID')
 const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),20000)
 try{
  const response=await fetch(endpoint(base)+'/ipfs/'+cid+'?format=raw',{
   signal:abort.signal,cache:'no-store',redirect:'error',credentials:'omit',referrerPolicy:'no-referrer'})
  requireStream(response.ok,'Provider failed')
  const reader=response.body.getReader(),buf=new Uint8Array(1048576)
  let n=0
  for(;;){
   const {done,value}=await reader.read()
   if(done)break
   if(n+value.length>buf.length){await reader.cancel();throw Error('Block too large')}
   buf.set(value,n);n+=value.length
  }
  const raw=buf.subarray(0,n)
  requireStream(await rawCID(raw)===cid,'Block mismatch')
  stats.bytes+=n;stats.requests++
  return new TextDecoder('utf-8',{fatal:true}).decode(raw)
 }finally{clearTimeout(timer)}
}
async function streamTo(w,state,cfg,cid,{prior=null,live=false,selected=null,progress}={}){
 const started=performance.now(),routes=cfg.providers.slice()
 async function get(ref){
  let error
  for(const base of [...routes]){
   try{return await blockText(base,ref,state)}
   catch(e){error=e;routes.push(routes.shift())}
  }
  throw error||Error('No providers')
 }
 try{
  const m=JSON.parse(await get(cid)),n=m.seals?.length
  requireStream(m.schema==='join-native-history-1'&&n>0&&n>=state.height&&
   [m.seals,m.checkpoints,m.receipts].every(a=>Array.isArray(a)&&a.length===n),'Manifest or rollback')
  requireStream(!prior||(Number.isSafeInteger(prior.height)&&prior.height>0&&prior.height<=n),'Stored height')
  const triple=i=>[m.seals[i],m.checkpoints[i],m.receipts[i]]
  const fold=(a,b)=>shaHex(enc.encode(JSON.stringify([a,b])))
  let prefix=m.profile
  if(state.height===0){
   await w('begin_stream',await get(m.profile),cfg.pins,live,selected)
   state.prefix=prefix
  }
  for(let i=0;i<state.height;i++)prefix=await fold(prefix,triple(i))
  requireStream(prefix===state.prefix,'Certified prefix conflict')
  for(let i=state.height;i<n;i++){
   const refs=triple(i),next=await fold(prefix,refs),before=state.bytes
   const batch=[]
   for(const ref of refs)batch.push(await get(ref))
   state.maxBatch=Math.max(state.maxBatch,state.bytes-before)
   requireStream(await w('feed',batch,prior)===i+1,'Unexpected height')
   state.height=i+1;state.prefix=prefix=next
   if(progress)progress(state.height,n)
   if((i+1)%16===0)state.heap.push([i+1,await w('heap_bytes')])
  }
  return await w('finish_stream',n,prior)
 }finally{state.ms+=Math.round(performance.now()-started)}
}
