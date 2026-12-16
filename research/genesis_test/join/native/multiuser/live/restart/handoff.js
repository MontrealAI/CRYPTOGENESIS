// Only loaded by the disposable seat-a worker. The original preview is never imported.
let custodyKey,drained=false
const utf8=new TextEncoder()
async function identity(key){
 const seeds=new Map()
 for(const [name,n] of [['ml-dsa-65',32],['slh-dsa-sha2-128f',48]]){
  const params={name:'HKDF',hash:'SHA-256',salt:utf8.encode('private JOIN-1 restart v1'),info:utf8.encode(name)}
  seeds.set(name,new Uint8Array(await crypto.subtle.deriveBits(params,key,n*8)))
 }
 globalThis.walletSeeds=seeds
}
async function newIdentity(){
 const bytes=crypto.getRandomValues(new Uint8Array(32))
 try{custodyKey=await crypto.subtle.importKey('raw',bytes,'HKDF',false,['deriveBits'])}
 finally{bytes.fill(0)}
 await identity(custodyKey)
}
async function transition(op,record){
 const db=await new Promise((ok,no)=>{
  const r=indexedDB.open('private-seat-a-clean-stop-v1',1)
  r.onupgradeneeded=()=>r.result.createObjectStore('boundary')
  r.onerror=()=>no(Error('Storage unavailable'))
  r.onsuccess=()=>ok(r.result)
 })
 try{
  return await new Promise((ok,no)=>{
   const tx=db.transaction('boundary','readwrite',{durability:'strict'})
   if(tx.durability!=='strict'){tx.abort();no(Error('Strict persistence unavailable'));return}
   const table=tx.objectStore('boundary'),read=table.get('seat-a')
   let result
   tx.oncomplete=()=>ok(result)
   tx.onabort=()=>no(Error('Invalid transition'))
   read.onsuccess=()=>{
    const saved=read.result
    if(op==='enroll'&&!saved)table.add({active:true},'seat-a')
    else if(op==='drain'&&saved?.active)table.put(record,'seat-a')
    else if(op==='resume'&&saved?.stamp===record.stamp&&saved?.key&&!saved.active){
     result=saved
     table.put({active:true},'seat-a')
    }else tx.abort()
   }
  })
 }finally{db.close()}
}
async function stamp(files){
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',files)),n=>n.toString(16).padStart(2,'0')).join('')
}
async function stopSeat(py){
 if(drained||!custodyKey||!guard)throw Error('Wrong role')
 drained=true
 await guard.check()
 const boundary=JSON.parse(py.runPython('json.dumps(stop_member())'))
 const proxy=py.runPython('actor.snapshot()')
 let files
 try{files=Uint8Array.from(proxy.toJs())}finally{proxy.destroy()}
 const pin={boundary,stamp:await stamp(files)}
 await transition('drain',{files,key:custodyKey,stamp:pin.stamp})
 return pin
}
async function resumeSeat(py,pin,genesis){
 const saved=await transition('resume',pin)
 if(saved.key.extractable||await stamp(saved.files)!==pin.stamp)throw Error('Journal mismatch')
 custodyKey=saved.key
 await identity(custodyKey)
 py.runPython("dispatch('seat','seat-a')")
 py.globals.set('handover',JSON.stringify([genesis,pin.boundary]))
 py.globals.set('saved_files',saved.files)
 const result=JSON.parse(py.runPython('json.dumps(restart_member(*json.loads(handover), saved_files.to_py()))'))
 await guard.save(py)
 return result
}
