// Repeat retrieval from the retained replica with the original already stopped.
import { createHash } from 'node:crypto'
import { writeFile } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import { openMirror, connect, fetchArchive, require, announce, filterAnnouncement } from './mirror.mjs'
process.umask(0o077)
const [store,chain,cid,out]=process.argv.slice(2)
const digest=x=>createHash('sha256').update(x).digest('hex')
const id=p=>p.node.peerId.toString()
const addr=async (p,circuit=false)=>{
  for(let i=0;i<100;i++){
    const a=p.node.getMultiaddrs().map(String).find(x=>x.includes('/p2p-circuit/')===circuit)
    if(a)return a
    await delay(100)
  }
  throw Error('no local route')
}
let previous
for(const label of ['direct','relay-a','relay-b']){
  const mirror=await openMirror(store)
  let hop,provider,receiver
  try{
    if(label!=='direct'){
      hop=await connect({chain,relay:true})
      require(previous!==id(hop),'relay not replaced')
      previous=id(hop)
    }
    provider=await connect({chain,mirror,serve:cid,relayHop:hop?await addr(hop):undefined})
    const path=await addr(provider,!!hop)
    receiver=await connect({chain,seeds:[path]})
    let hint=false
    receiver.node.services.pubsub.addEventListener('message',({detail})=>{
      if(filterAnnouncement(receiver,detail,id(provider),cid))hint=true
    })
    for(let i=0;i<80&&!hint;i++){
      await announce(provider).catch(()=>{})
      await delay(100)
    }
    require(hint && receiver.discovered.has(id(provider)),'missing discovery or signed candidate')
    const start=performance.now()
    const result=await fetchArchive(receiver,path,cid)
    const ms=Math.round(performance.now()-start)
    require(result.path===(hop?'relayed':'direct'),'wrong path')
    const observed=receiver.node.getConnections(provider.node.peerId)
    require(observed.length===1&&String(observed[0].remoteAddr)===path,'ambiguous route')
    if(hop)require(path.includes('/p2p/'+id(hop)+'/p2p-circuit/'),'unexpected relay')
    await writeFile(out+'/'+label+'.bin',result.data,{flag:'wx'})
    console.log(JSON.stringify({label,ms,provider:digest(id(provider)),relay:hop?digest(id(hop)):null,
      path:result.path,bytes:result.data.length,sha256:digest(result.data),hint}))
  }finally{
    for(const p of [receiver,provider,hop])if(p)await p.node.stop()
    await mirror.stop()
  }
}

// A separate one-use HTTP gateway to the cold replica. No file paths or redirects.
async function gateway(){
  const { createServer }=await import('node:http')
  const { randomUUID }=await import('node:crypto')
  const { once }=await import('node:events')
  const mirror=await openMirror(store)
  const path='/'+randomUUID()+'/ipfs/'+cid
  let used=false
  const server=createServer(async(req,res)=>{
    if(used || req.method!=='GET'||req.url!==path||req.headers.host!==authority){
      res.writeHead(404).end()
      return
    }
    used=true
    try{
      const data=await mirror.read(cid)
      res.writeHead(200,{'Content-Type':'application/octet-stream','Content-Length':data.length,
        'Cache-Control':'no-store','Connection':'close','Cross-Origin-Resource-Policy':'same-origin'}).end(data)
    }catch{res.writeHead(503).end()}
  })
  let authority
  try{
    server.listen(0,'127.0.0.1')
    await once(server,'listening')
    authority='127.0.0.1:'+server.address().port
    const get=p=>fetch('http://'+authority+p,{redirect:'error',signal:AbortSignal.timeout(30000)})
    require((await get('/')).status===404,'gateway scope')
    const start=performance.now()
    const reply=await get(path)
    require(reply.status===200,'gateway unavailable')
    const data=Buffer.from(await reply.arrayBuffer())
    const ms=Math.round(performance.now()-start)
    require((await get(path)).status===404,'gateway reused')
    await writeFile(out+'/gateway.bin',data,{flag:'wx'})
    console.log(JSON.stringify({label:'gateway',path:'loopback-http',ms,bytes:data.length,
      sha256:digest(data),reusedRouteRefused:true}))
  }finally{
    server.close()
    server.closeAllConnections()
    await mirror.stop()
  }
}
await gateway()
