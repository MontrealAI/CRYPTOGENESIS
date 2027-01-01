let db
function openStore(){
 return new Promise((resolve,reject)=>{
  const q=indexedDB.open('omega-public-'+pin.sha256,1)
  q.onupgradeneeded=()=>q.result.createObjectStore('blocks')
  q.onblocked=q.onerror=()=>reject(Error())
  q.onsuccess=()=>resolve(q.result)
 })
}
const tx=(write,key,data)=>new Promise((resolve,reject)=>{
 const t=db.transaction('blocks',write?'readwrite':'readonly')
 const s=t.objectStore('blocks')
 const q=write?s.put(data,key):s.get(key)
 t.oncomplete=()=>resolve(q.result)
 t.onabort=t.onerror=()=>reject(Error())
})
onmessage=async e=>{
 try{
  db=await openStore().catch(()=>null)
  const store={read:h=>db?tx(false,h):undefined,write:(h,data)=>tx(true,h,data)}
  let last={}
  const options={sources:defaultSites,store,signal:AbortSignal.timeout(125000),
    progress:p=>{last=p;postMessage({progress:p})},offline:e.data.bytes,
    verified:async(archive,v,s)=>{if(!db)s.readOnly=true;postMessage({archive,v,s},[archive.buffer])}}
  try{await synchronize(options)}
  catch(error){
   // Some static hosts do not implement byte ranges. Only the pinned archive
   // served next to this page can supply a whole-file fallback.
   if(!e.data.backup||e.data.bytes||last.phase!=='hold')throw error
   let received=last.received
   const bytes=await untrusted(e.data.backup,null,pin.bytes,options.signal,n=>{
    received+=n;accept(received<=pin.bytes*3)
   })
   const stats=s=>({...s,received,requests:last.requests+1,refused:last.refused,
     invalidLocal:last.invalidLocal,reused:0,routes:['pages-full']})
   await synchronize({...options,offline:bytes,
     progress:p=>postMessage({progress:stats(p)}),
     verified:(a,v,s)=>options.verified(a,v,stats(s))})
  }
 }catch{postMessage({hold:true})}finally{db?.close()}
}
