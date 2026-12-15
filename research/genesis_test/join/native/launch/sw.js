// Isolated trusted HTTPS origin. Only serve the selected, verified app directory.
self.addEventListener('install',e=>e.waitUntil(self.skipWaiting()))
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
self.addEventListener('fetch',e=>{
 const url=new URL(e.request.url)
 const scope=new URL(self.registration.scope)
 if(url.origin!==scope.origin||!url.pathname.startsWith(scope.pathname+'v/'))return
 e.respondWith((async()=>{
   const match=/^v\/([0-9a-f]{64})\/(.*)$/.exec(url.pathname.slice(scope.pathname.length))
   if(!match||e.request.method!=='GET')return Response.error()
   const cache=await caches.open('join-app-'+match[1])
   url.hash='';url.search=''
   if(!match[2])url.pathname+='index.html'
   const response=await cache.match(url.href)
   if(!response)return Response.error()
   const bytes=await response.arrayBuffer()
   const h=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
   const sha=Array.from(h,x=>x.toString(16).padStart(2,'0')).join('')
   if(sha!==response.headers.get('x-app-digest'))return Response.error()
   return new Response(bytes,{headers:response.headers})
 })())
})
