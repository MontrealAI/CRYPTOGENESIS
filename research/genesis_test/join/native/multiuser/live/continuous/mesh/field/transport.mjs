import { createLibp2p } from 'libp2p'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { tcp } from '@libp2p/tcp'
import { identify } from '@libp2p/identify'
import { bootstrap } from '@libp2p/bootstrap'
import { circuitRelayTransport,circuitRelayServer } from '@libp2p/circuit-relay-v2'
import { lpStream } from '@libp2p/utils'
import { generateKeyPair,privateKeyFromProtobuf,privateKeyToProtobuf } from '@libp2p/crypto/keys'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { gossipsub } from '../.vendor/index.js'
import { writeFile,readFile,lstat } from 'node:fs/promises'
import { createServer } from 'node:http'
import { ensure,read,protocol,valid } from '../peer.mjs'
import { hash } from './routes.mjs'

export async function identity(path,init=false) {
  if (init) await writeFile(path,privateKeyToProtobuf(await generateKeyPair('Ed25519')),{flag:'wx',mode:0o600})
  const s=await lstat(path)
  ensure(s.isFile() && !(s.mode&0o077) && s.size<=128 && s.uid===process.getuid(),'Local transport identity')
  const key=privateKeyFromProtobuf(await readFile(path))
  ensure(key.type==='Ed25519','Wrong transport identity')
  return {key,id:peerIdFromPrivateKey(key).toString()}
}

export async function connect(t,config,key,relay,refresh) {
  const {routes,via,listen,allowed}=config
  const permitted=new Set([...routes,via,...routes.map(a=>a.split('/p2p-circuit')[0])])
  const topic='/sovereign/test/head/1/'+t.pins.cid
  const node=await createLibp2p({
    privateKey:key, addresses:{listen:[listen,via && via+'/p2p-circuit'].filter(Boolean)},
    connectionManager:{maxConnections:16,maxParallelDials:4,dialTimeout:4000},
    connectionGater:{
      denyDialMultiaddr:ma=>!permitted.has(ma.toString()),
      denyInboundConnection:c=>!allowed.includes(c.remoteAddr.toString().split('/')[2])
    },
    transports:[tcp(),circuitRelayTransport()],connectionEncrypters:[noise()],streamMuxers:[yamux()],
    peerDiscovery:routes.length ? [bootstrap({list:routes,timeout:100})] : [],
    services:{identify:identify({runOnLimitedConnection:true}),
      ...(relay ? {relay:circuitRelayServer({reservations:{maxReservations:4,defaultDataLimit:128n<<20n}})} : {}),
      pubsub:gossipsub({allowedTopics:[topic],runOnLimitedConnection:true,fallbackToFloodsub:false,
        maxInboundDataLength:16384,maxOutboundBufferSize:65536,maxTopicBytesPerPeer:8192})}
  })
  const pubsub=node.services.pubsub
  pubsub.subscribe(topic)
  pubsub.addEventListener('message',({detail:m})=>{
    if (m.topic!==topic || m.data.length>256) return
    try { if (valid(JSON.parse(Buffer.from(m.data)).root)) refresh() } catch {}
  })
  return {node,topic}
}

export async function share(peer,dir,view,log) {
  let active=0
  await peer.node.handle(protocol,async (stream,connection)=>{
    if (active>=6) return stream.abort(Error('Busy'))
    active++
    try {
      const opts={signal:AbortSignal.timeout(5000)}
      const io=lpStream(stream,{maxDataLength:59,maxBufferSize:256})
      const id=Buffer.from((await io.read(opts)).subarray()).toString()
      ensure(view.objects.has(id),'Outside replay')
      const data=await read(dir,id)
      await io.write(data,opts)
      await stream.close(opts)
      log({action:'served',cid:id,bytes:data.length,peer:hash(connection.remotePeer.toString()),
        path:connection.remoteAddr.toString().includes('/p2p-circuit')?'relay':'direct'})
    } catch(e) { stream.abort(e) } finally { active-- }
  },{maxInboundStreams:6,runOnLimitedConnection:true})
}

export function response(request,origin,view) {
  const id=/^\/ipfs\/(bafkrei[a-z2-7]{52})(?:\?format=raw)?$/.exec(request.url)?.[1]
  return request.method==='GET' && (!request.headers.origin || request.headers.origin===origin) &&
    view.objects.has(id) ? id : null
}

export async function edge(t,dir,view,port,log) {
  ensure(Number.isInteger(port) && port>1023 && port<=65535,'Private edge port')
  let active=0
  const server=createServer({maxHeaderSize:4096,headersTimeout:4000,requestTimeout:5000},async (req,res)=>{
    const id=response(req,t.origin,view)
    if (!id || active>=8) return res.writeHead(404).end()
    active++
    try {
      const data=await read(dir,id)
      res.writeHead(200,{'content-type':'application/octet-stream','cache-control':'no-store',
        'access-control-allow-origin':t.origin,'vary':'Origin','x-content-type-options':'nosniff'})
      res.on('finish',()=>log({action:'served',cid:id,bytes:data.length,path:'local-edge'}))
      res.end(data)
    } catch { log({action:'damaged',cid:id}); res.writeHead(503).end() }
    finally { active-- }
  })
  server.maxConnections=16
  server.setTimeout(10000)
  await new Promise((ok,fail)=>server.once('error',fail).listen(port,'127.0.0.1',ok))
  return server
}
