'use strict'
// This small launcher and service worker are authenticated by the approved HTTPS
// origin. The private invitation separately pins the exact commission file.
const msg=document.getElementById('status'), bar=document.getElementById('progress')
const french=navigator.language.startsWith('fr')
const again=document.getElementById('again')
const ensure=ok=>{if(!ok)throw Error('Verification failed')}
const hash=async raw=>new Uint8Array(await crypto.subtle.digest('SHA-256',raw))
const hex=async raw=>Array.from(await hash(raw),x=>x.toString(16).padStart(2,'0')).join('')
const parse=raw=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw))
async function rawCID(raw){
 const bytes=[1,85,18,32,...await hash(raw)]
 const abc='abcdefghijklmnopqrstuvwxyz234567'
 let z=0,n=0,out='b'
 for(const b of bytes){
   z=(z<<8)|b;n+=8
   while(n>=5){n-=5;out+=abc[(z>>n)&31]}
 }
 return out+(n?abc[(z<<(5-n))&31]:'')
}
let phase=0
async function load(){
 const [pin,...suffix]=location.hash.slice(1).split('/')
 phase=1
 ensure(/^[a-f0-9]{64}$/.test(pin))
 const trail=suffix.join('/')
 phase=2
 ensure(!trail||/^(?:receipt\/bafkrei[a-z2-7]{52}|payment)\/[a-f0-9]{64}$/.test(trail))
 msg.textContent=french?'Vérification de l’application…':'Checking the app…'
 const opts={credentials:'omit',redirect:'error',cache:'no-store'}
 phase=3
 const raw=await(await fetch('session.json',opts)).arrayBuffer()
 ensure(await hex(raw)===pin)
 phase=4
 const cfg=parse(raw)
 ensure(cfg.format==='field-1'&&cfg.source==='e555d866a85fbebf918fcf0761ec62bbf0dba388'&&
    cfg.launch==='pq-only-valueless-v1'&&cfg.rounds==='standard-dual-pq-rounds-v2'&&cfg.providers.length>=2)
 phase=5
 await navigator.serviceWorker.register('sw.js',{scope:'./',updateViaCache:'none'})
 await navigator.serviceWorker.ready
 if(!navigator.serviceWorker.controller)await new Promise(ok=>navigator.serviceWorker.addEventListener('controllerchange',ok,{once:true}))
 phase=6
 const directory=new URL('v/'+pin+'/',location.href)
 // Retire only the replaceable app cache of an expired commission.
 for(const name of await caches.keys()){
   if(!/^join-app-[0-9a-f]{64}$/.test(name)||name==='join-app-'+pin)continue
   const old=await caches.open(name)
   const prev=await old.match(new URL('v/'+name.slice(9)+'/session.json',location.href).href)
   if(prev){
     const data=await prev.arrayBuffer()
     if(await hex(data)!==name.slice(9)||!(parse(data).expiry<Date.now()))continue
   }
   await caches.delete(name)
 }
 const info=await navigator.storage?.estimate?.().catch(()=>null)
 const cacheName='join-app-'+pin
 let cache=await caches.open(cacheName)
 const low=info&&info.quota-info.usage<35000000
 const routes=cfg.providers.slice()
 let transferred=0
 async function get(cid){
   ensure(/^bafkrei[a-z2-7]{52}$/.test(cid))
   for(let attempt=0;attempt<4;attempt++){
     const base=routes[attempt%routes.length]
     if(attempt)await new Promise(resolve=>setTimeout(resolve,350*attempt*attempt))
     const u=new URL(base)
     ensure(base===u.origin&&(u.protocol==='https:'||(u.protocol==='http:'&&u.hostname==='127.0.0.1')))
     try{
       const r=await fetch(base+'/ipfs/'+cid+'?format=raw',{...opts,signal:AbortSignal.timeout(30000)})
       if(!r.ok){phase=1000+r.status;continue}
       const bytes=await r.arrayBuffer()
       transferred+=bytes.byteLength
       ensure(bytes.byteLength<=1048576&&await rawCID(bytes)===cid)
       return bytes
     }catch{phase=98}
   }
   throw Error('Providers unavailable')
 }
 phase=7
 const root=parse(await get(cfg.app))
 ensure(root.schema==='join-native-app-1'&&root.files['core.zip'].sha256==='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd')
 ensure(root.files['pq.js'].sha256===cfg.primitive)
 phase=8
 const list=Object.entries(root.files)
 bar.max=list.reduce((sum,[,e])=>sum+e.bytes,0);bar.value=0
 async function store(name,raw,digest){
   ensure(await hex(raw)===digest)
   const type=({'js':'text/javascript','html':'text/html','wasm':'application/wasm','css':'text/css','json':'application/json'})[name.split('.').pop()]||'application/octet-stream'
   if(!cache)return
   try{await cache.put(new URL(name,directory).href,new Response(raw,{headers:{'content-type':type,'x-app-digest':digest,'referrer-policy':'no-referrer'}}))}catch(e){
      if(e.name!=='QuotaExceededError')throw e
      cache=null;await caches.delete(cacheName)
   }
 }
 if(low){
   await caches.delete(cacheName)
   sessionStorage.setItem('join-load',JSON.stringify({started:performance.timeOrigin,bytes:transferred,launchMs:performance.now(),mode:'stream'}))
   directory.hash=trail
   location.replace(directory.href)
   return
 }
 const jobs=[]
 for(const [name,e] of list){
   ensure(/^[a-zA-Z0-9_./-]+$/.test(name)&&!name.includes('..')&&!name.startsWith('/')&&name!=='session.json')
   // A returning participant may reuse only byte-matching application files.
   // Never cache or bundle proof blocks, wallet data or requests here.
   const prior=await cache.match(new URL(name,directory).href)
   if(prior&&prior.headers.get('x-app-digest')===e.sha256&&await hex(await prior.arrayBuffer())===e.sha256){
     bar.value+=e.bytes;continue
   }
   const parts=Array(e.chunks.length)
   let left=e.chunks.length
   e.chunks.forEach((cid,i)=>jobs.push(async()=>{
     const b=new Uint8Array(await get(cid))
     parts[i]=b;bar.value+=b.length
     if(--left===0){
       const raw=new Uint8Array(e.bytes)
       let offset=0
       for(const part of parts){raw.set(part,offset);offset+=part.length}
       ensure(offset===e.bytes)
       await store(name,raw,e.sha256)
       parts.length=0
     }
   }))
 }
 async function run(){while(jobs.length)await jobs.shift()()}
 phase=9
 await Promise.all(Array.from({length:4},run))
 phase=10
 await store('session.json',raw,pin)
 sessionStorage.setItem('join-load',JSON.stringify({started:performance.timeOrigin,bytes:transferred,launchMs:performance.now()}))
 directory.hash=trail
 phase=11
 location.replace(directory.href)
}
again.onclick=()=>location.reload()
const launch=()=>navigator.locks?navigator.locks.request('join-app-download',load):load()
launch().catch(err=>{
 msg.textContent=french?'Application indisponible. Aucun paiement envoyé.':'App unavailable. No payment was sent by this page.'
 msg.textContent+=' ['+phase+' / '+(err.name==='QuotaExceededError'?'storage':err.name==='TypeError'?'network':'check')+']'
 bar.hidden=true;again.hidden=false
})
