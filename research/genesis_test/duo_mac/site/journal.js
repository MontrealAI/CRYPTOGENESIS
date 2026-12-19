// One non-resumable worker session. Never persist keys or make a durable signer
// from a journal. A missing or rolled-back record invalidates the current worker.
async function journal(id){
 const db=await new Promise((resolve,reject)=>{
   const r=indexedDB.open('join-native-test-v1',1)
   r.onupgradeneeded=()=>r.result.createObjectStore('journals')
   r.onsuccess=()=>resolve(r.result)
   r.onerror=()=>reject(r.error)
 })
 const key=id+'-'+crypto.randomUUID()
 let tag=null
 async function hash(bytes){
   return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).join('-')
 }
 async function check(){
   if(!tag)return
   const current=await new Promise((ok,no)=>{
     const r=db.transaction('journals').objectStore('journals').get(key)
     r.onsuccess=()=>ok(r.result)
     r.onerror=()=>no(r.error)
   })
   if(!current||await hash(current)!==tag)throw Error('Signing journal lost. Read only.')
 }
 async function save(py){
   // Snapshot only the SQLite files in this seat directory and their sidecars.
   const proxy=py.runPython('actor.snapshot()')
   const files=proxy.toJs()
   proxy.destroy()
   const stamp=await hash(files)
   if(stamp===tag)return
   await new Promise((ok,no)=>{
     const tx=db.transaction('journals','readwrite',{durability:'strict'})
     if(tx.durability!=='strict'){tx.abort();no(Error('Durable storage required'));return}
     tx.oncomplete=ok
     tx.onabort=()=>no(Error('Storage unavailable'))
     tx.objectStore('journals').put(files,key)
   })
   tag=stamp
   await check()
 }
 return {check,save}
}
