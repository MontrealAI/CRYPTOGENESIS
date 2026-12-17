// Private TEST bootstrap. TRUST comes from an independently authenticated
// installation, never from the fragment, the mirror or the introduction.
const sum=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
  n=>n.toString(16).padStart(2,'0')).join('')
async function authenticate(raw){
 if(typeof raw!=='string'||raw.length>8192||await sum(new TextEncoder().encode(raw))!==TRUST.digest)
   throw Error('untrusted introduction')
 const intro=JSON.parse(raw)
 const now=Date.now()
 if(intro.version!==1||intro.chain!==TRUST.chain||intro.genesis!==TRUST.genesis||
    intro.scope!=='archive-2'||intro.sequence!==TRUST.sequence||
    !(Number.isSafeInteger(intro.start)&&Number.isSafeInteger(intro.end)&&
    intro.start<=now&&now<intro.end&&intro.end-intro.start<=1800000))throw Error('incompatible or expired')
 return intro
}
if(typeof document!=='undefined'){
 const status=document.querySelector('p')
 async function open(){
   const raw=decodeURIComponent(location.hash.slice(1))
   await authenticate(raw)
   await navigator.serviceWorker.register('./gate.js',{updateViaCache:'none'})
   await navigator.serviceWorker.ready
   if(!navigator.serviceWorker.controller)await new Promise(resolve=>
     navigator.serviceWorker.addEventListener('controllerchange',resolve,{once:true}))
   const r=await fetch('./accept',{method:'POST',body:raw,credentials:'omit',redirect:'error'})
   if(!r.ok)throw Error('refused')
   location.replace('./app/index.html'+location.hash)
 }
 open().catch(()=>{status.textContent='Introduction refused · Introduction refusée'})
}else{
 self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
 async function checked(request){
  const url=new URL(request.url)
  const base=new URL(self.registration.scope)
  if(url.origin!==base.origin||url.search)throw Error('scope')
  const cache=await caches.open('intro-'+TRUST.digest)
  const key=new URL('pinned',base).href
  if(url.pathname===base.pathname+'accept'&&request.method==='POST'){
    const raw=await request.text()
    await authenticate(raw)
    await cache.put(key,new Response(raw))
    return new Response(null,{status:204})
  }
  const name=url.pathname.slice((base.pathname+'app/').length)
  if(request.method!=='GET'||!url.pathname.startsWith(base.pathname+'app/'))throw Error('path')
  const raw=await (await cache.match(key)).text()
  const intro=await authenticate(raw)
  if(!Object.hasOwn(intro.files,name))throw Error('file')
  const [size,digest,type]=intro.files[name]
  for(const origin of intro.apps){
    if(new URL(origin).origin!==origin||!origin.startsWith('https://'))throw Error('origin')
    try{
      const r=await fetch(origin+'/release/'+name,{credentials:'omit',redirect:'error',
        cache:'no-store',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(12000)})
      if(r.status!==200||Number(r.headers.get('Content-Length'))!==size)continue
      const reader=r.body.getReader(),bytes=new Uint8Array(size)
      let i=0
      for(;;){
        const {done,value}=await reader.read()
        if(done)break
        if(i+value.length>size){await reader.cancel();throw Error('oversize')}
        bytes.set(value,i);i+=value.length
      }
      if(i!==size||await sum(bytes)!==digest)continue
      await authenticate(raw)
      return new Response(bytes,{headers:{'Content-Type':type,'Cache-Control':'no-store',
        'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'}})
    }catch{}
  }
  throw Error('no authorized copy')
 }
 self.addEventListener('fetch',e=>{
   const url=new URL(e.request.url)
   if(url.origin!==location.origin)return
   if(['/', '/gate.js'].includes(url.pathname))return
   e.respondWith(checked(e.request).catch(()=>new Response('Unavailable · Indisponible',{status:503})))
 })
}
