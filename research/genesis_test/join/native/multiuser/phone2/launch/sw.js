// Only authenticated, versioned app files. No proof, signer or wallet storage.
self.addEventListener('install',e=>e.waitUntil(self.skipWaiting()))
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
const sha=async b=>new Uint8Array(await crypto.subtle.digest('SHA-256',b))
const hex=async b=>Array.from(await sha(b),x=>x.toString(16).padStart(2,'0')).join('')
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b))
const requireOk=v=>{if(!v)throw Error('App mismatch')}
async function read(path){
 const r=await fetch(path,{credentials:'same-origin',redirect:'error',cache:'no-store'})
 requireOk(r.ok)
 return r.arrayBuffer()
}
async function raw(id){
 requireOk(/^bafkrei[a-z2-7]{52}$/.test(id))
 const b=await read('/a/'+id)
 let z=0,n=0,out='b'
 for(const x of [1,85,18,32,...await sha(b)]){
   z=(z<<8)|x;n+=8
   while(n>=5){n-=5;out+='abcdefghijklmnopqrstuvwxyz234567'[(z>>n)&31]}
 }
 requireOk(b.byteLength<=1048576&&id===out+(n?'abcdefghijklmnopqrstuvwxyz234567'[(z<<(5-n))&31]:''))
 return b
}
const verified=new Map()
function manifest(pin){
 if(!verified.has(pin)){
  verified.clear()
  verified.set(pin,(async()=>{
   const session=await read('/session.json')
   requireOk(await hex(session)===pin)
   const cfg=parse(session)
   requireOk(cfg.app==='ROOT_APP_CID'&&cfg.expiry>Date.now())
   const root=parse(await raw(cfg.app))
   requireOk(root.schema==='join-native-app-1'&&root.files['core.zip'].sha256==='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd'&&root.files['pq.js'].sha256===cfg.primitive)
   return {session,files:root.files,expiry:cfg.expiry}
  })().catch(e=>{verified.delete(pin);throw e}))
 }
 return verified.get(pin)
}
async function serve(pin,name,url){
 const {session,files,expiry}=await manifest(pin)
 requireOk(Date.now()<expiry)
 if(name==='session.json')return new Response(session,{headers:{'content-type':'application/json','cache-control':'no-store'}})
 requireOk(Object.hasOwn(files,name))
 const f=files[name]
 const cached=await caches.match(url.href,{cacheName:'join-app-'+pin}).catch(()=>null)
 let body
 if(cached)body=await cached.arrayBuffer()
 else{
  body=new Uint8Array(f.bytes)
  for(let i=0;i<f.chunks.length;i+=4){
   const pieces=await Promise.all(f.chunks.slice(i,i+4).map(raw))
   pieces.forEach((v,k)=>body.set(new Uint8Array(v),(i+k)*524288))
  }
 }
 requireOk(body.byteLength===f.bytes&&await hex(body)===f.sha256)
 const type=({js:'text/javascript',html:'text/html',css:'text/css',wasm:'application/wasm',json:'application/json'})[name.split('.').pop()]||'application/octet-stream'
 return new Response(body,{headers:{'content-type':type,'referrer-policy':'no-referrer','cache-control':'no-store','x-content-type-options':'nosniff'}})
}
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url)
 if(u.origin!==location.origin||!u.pathname.startsWith('/v/'))return
 const m=/^\/v\/([a-f0-9]{64})\/(.*)$/.exec(u.pathname)
 if(!m||e.request.method!=='GET')return e.respondWith(Response.error())
 u.hash='';u.search=''
 if(!m[2])u.pathname+='index.html'
 e.respondWith(serve(m[1],m[2]||'index.html',u).catch(()=>Response.error()))
})
