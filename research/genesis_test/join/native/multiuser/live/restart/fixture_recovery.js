// Loopback TEST worker only. Snapshot enrollment into browser-local nonextractable custody.
let witnessLease
async function witnessIdentity(mode, expected){
 if(location.hostname!=='127.0.0.1'||!['create','restore'].includes(mode))throw Error('Private TEST only')
 await new Promise((ok,no)=>navigator.locks.request('join-private-test-fixtures-v1',{ifAvailable:true},lock=>{
  if(!lock)return no(Error('Fixture already open'))
  return new Promise(done=>{witnessLease=done;ok()})
 }).catch(no))
 const db=await new Promise((ok,no)=>{
  const r=indexedDB.open('join-private-fixtures-v1',1)
  r.onupgradeneeded=()=>r.result.createObjectStore('keys')
  r.onerror=()=>no(Error('Fixture storage unavailable'))
  r.onsuccess=()=>ok(r.result)
 })
 try{
  let made
  if(mode==='create'){
   const bytes=crypto.getRandomValues(new Uint8Array(32))
   try{made=await crypto.subtle.importKey('raw',bytes,'HKDF',false,['deriveBits'])}
   finally{bytes.fill(0)}
  }
  const key=await new Promise((ok,no)=>{
   const tx=db.transaction('keys','readwrite',{durability:'strict'})
   if(tx.durability!=='strict'){tx.abort();no(Error('Strict persistence unavailable'));return}
   const table=tx.objectStore('keys'), r=table.get('root')
   let result
   tx.oncomplete=()=>ok(result)
   tx.onabort=()=>no(Error('Fixture enrollment unavailable'))
   r.onsuccess=()=>{
    if(mode==='create'&&!r.result){table.add(made,'root');result=made}
    else if(mode==='restore'&&r.result&&!r.result.extractable){result=r.result}
    else tx.abort()
   }
  })
  const utf8=new TextEncoder(), salt=utf8.encode('JOIN-1 private synthetic fixture only v1')
  const derive=(info,n)=>crypto.subtle.deriveBits({name:'HKDF',hash:'SHA-256',salt,info:utf8.encode(info)},key,n*8)
  const pin=Array.from(new Uint8Array(await derive('identity-check',32)),x=>x.toString(16).padStart(2,'0')).join('')
  if(mode==='restore'&&pin!==expected)throw Error('Fixture authority changed')
  const seeds=new Map(), count=new Map()
  for(const [name,n] of [['ml-dsa-65',32],['slh-dsa-sha2-128f',48]]){
   seeds.set(name,await Promise.all(Array.from({length:64},async(_,i)=>new Uint8Array(await derive(name+'/'+i,n)))))
   count.set(name,0)
  }
  globalThis.walletSeeds={get(name){
   const i=count.get(name),seed=seeds.get(name)?.[i]
   if(!seed)throw Error('Unexpected fixture key generation')
   count.set(name,i+1)
   return seed
  }}
  return pin
 }finally{db.close()}
}
