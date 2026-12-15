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
async function load(){
 const [pin,...suffix]=location.hash.slice(1).split('/')
 ensure(/^[a-f0-9]{64}$/.test(pin))
 const trail=suffix.join('/')
 ensure(!trail||/^(?:receipt\/bafkrei[a-z2-7]{52}|payment)\/[a-f0-9]{64}$/.test(trail))
 msg.textContent=french?'Vérification de l’application…':'Checking the app…'
 const opts={credentials:'omit',redirect:'error',cache:'no-store'}
 const raw=await(await fetch('session.json',opts)).arrayBuffer()
 ensure(await hex(raw)===pin)
 const cfg=parse(raw)
 ensure(cfg.format==='field-1'&&cfg.source==='e555d866a85fbebf918fcf0761ec62bbf0dba388'&&
    cfg.launch==='pq-only-valueless-v1'&&cfg.rounds==='standard-dual-pq-rounds-v2'&&cfg.providers.length>=2)
 await navigator.serviceWorker.register('sw.js',{scope:'./',updateViaCache:'none'})
 await navigator.serviceWorker.ready
 if(!navigator.serviceWorker.controller)await new Promise(ok=>navigator.serviceWorker.addEventListener('controllerchange',ok,{once:true}))
 const directory=new URL('v/'+pin+'/',location.href)
 const cache=await caches.open('join-app-'+pin)
 const routes=cfg.providers.slice()
 let transferred=0
 async function get(cid){
   ensure(/^bafkrei[a-z2-7]{52}$/.test(cid))
   for(const base of [...routes]){
     const u=new URL(base)
     ensure(base===u.origin&&(u.protocol==='https:'||(u.protocol==='http:'&&u.hostname==='127.0.0.1')))
     try{
       const r=await fetch(base+'/ipfs/'+cid+'?format=raw',{...opts,signal:AbortSignal.timeout(12000)})
       ensure(r.ok)
       const bytes=await r.arrayBuffer()
       transferred+=bytes.byteLength
       ensure(bytes.byteLength<=1048576&&await rawCID(bytes)===cid)
       return bytes
     }catch{routes.push(routes.splice(routes.indexOf(base),1)[0])}
   }
   throw Error('Providers unavailable')
 }
 const root=parse(await get(cfg.app))
 ensure(root.schema==='join-native-app-1'&&root.files['core.zip'].sha256==='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd')
 ensure(root.files['pq.js'].sha256===cfg.primitive)
 const list=Object.entries(root.files)
 bar.max=list.reduce((sum,[,e])=>sum+e.bytes,0);bar.value=0
 async function store(name,raw,digest){
   ensure(await hex(raw)===digest)
   const type=({'js':'text/javascript','html':'text/html','wasm':'application/wasm','css':'text/css','json':'application/json'})[name.split('.').pop()]||'application/octet-stream'
   await cache.put(new URL(name,directory).href,new Response(raw,{headers:{'content-type':type,'x-app-digest':digest,'referrer-policy':'no-referrer'}}))
 }
 async function run(){
   while(list.length){
     const [name,e]=list.shift()
     ensure(/^[a-zA-Z0-9_./-]+$/.test(name)&&!name.includes('..')&&!name.startsWith('/')&&name!=='session.json')
     const raw=new Uint8Array(e.bytes)
     let offset=0
     for(const cid of e.chunks){
       const b=new Uint8Array(await get(cid))
       raw.set(b,offset);offset+=b.length;bar.value+=b.length
     }
     ensure(offset===e.bytes)
     await store(name,raw,e.sha256)
   }
 }
 await Promise.all([run(),run(),run(),run()])
 await store('session.json',raw,pin)
 sessionStorage.setItem('join-load',JSON.stringify({started:performance.timeOrigin,bytes:transferred,launchMs:performance.now()}))
 directory.hash=trail
 location.replace(directory.href)
}
again.onclick=()=>location.reload()
load().catch(()=>{
 msg.textContent=french?'Application indisponible. Aucun paiement envoyé.':'App unavailable. No payment was sent by this page.'
 bar.hidden=true;again.hidden=false
})
