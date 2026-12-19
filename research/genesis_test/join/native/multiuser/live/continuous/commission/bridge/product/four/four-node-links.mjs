// Explicitly called review-only native TEST controls. Never launches when imported.
import { createLibp2p } from 'libp2p'
import { sourceBoundTcp } from './source-tcp.mjs'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { identify } from '@libp2p/identify'
import { peerIdFromString, peerIdFromPrivateKey } from '@libp2p/peer-id'
import { multiaddr } from '@multiformats/multiaddr'
import { createSourceBoundRelay } from './source-bound-relay.mjs'
import { discoveryService, openRouteAvailability } from './route-availability.mjs'
import { step, preserve } from './startup-diagnostics.mjs'
function requireThat (ok) { if (!ok) throw Error('Four-NODE host approval required') }
function privateIP (ip) {
  const q=String(ip).split('.').map(Number)
  return q.length===4 && q.join('.')===ip && q.every(n=>Number.isInteger(n)&&n>=0&&n<=255) &&
    (q[0]===10 || (q[0]===172&&q[1]>=16&&q[1]<=31) || (q[0]===192&&q[1]===168))
}
function endpoint ({ip,id,port}) {
  requireThat(privateIP(ip)&&port===4401&&peerIdFromString(id).toString()===id)
  return '/ip4/'+ip+'/tcp/'+port+'/p2p/'+id
}
function gate (plan,authorized,signal) {
  const now=Date.now()
  requireThat(plan?.profile==='private-overlay' && /^[a-f0-9]{64}$/.test(plan.digest) &&
    Number.isSafeInteger(plan.end)&&plan.end>now&&plan.end-now<=600000 &&
    typeof authorized==='function'&&signal instanceof AbortSignal)
  const withdrawal=new AbortController()
  const control=AbortSignal.any([signal,withdrawal.signal,AbortSignal.timeout(plan.end-now)])
  const live=()=>{
    try {return !control.aborted&&Date.now()<plan.end&&authorized()===true}
    catch{return false}
  }
  requireThat(live())
  return {live,control,withdrawal}
}
function lifecycle (node,{live,control,withdrawal},afterStart){
  let started=false,stopped,close,guard
  const stop=()=>{
    if(!stopped){
      stopped=Promise.resolve().then(async()=>{
        const all=await Promise.allSettled([Promise.resolve().then(()=>close?.()),Promise.resolve().then(()=>node.stop())])
        const failures=all.filter(x=>x.status==='rejected').map(x=>x.reason)
        if(failures.length)throw new AggregateError(failures,'Four-NODE withdrawal unconfirmed')
      })
      clearInterval(guard)
      withdrawal.abort()
    }
    return stopped
  }
  control.addEventListener('abort',()=>{void stop().catch(()=>{process.exitCode=1})},{once:true})
  return {
    stop,
    async start () {
      requireThat(!started&&live())
      started=true
      guard=setInterval(()=>{if(!live())void stop().catch(()=>{process.exitCode=1})},100)
      try {
        await step('listener-start',()=>node.start())
        requireThat(live())
        const handle=await step('discovery-ready',afterStart)
        close=handle?.close
        requireThat(live())
        return handle
      } catch(e) {
        let cleanup
        try { await stop() } catch(error) { cleanup=error }
        throw preserve(e,cleanup)
      }
    }
  }
}

// Used by AWS 00001 and the separately addressed relay-B side of AWS 00003.
export async function prepareFourRelay({plan,identity,authorized,chargeCircuit,signal}){
  const g=gate(plan,authorized,signal)
  requireThat(identity&&typeof chargeCircuit==='function'&&privateIP(plan.bind)&&
    Array.isArray(plan.peers)&&Array.isArray(plan.forwardTo)&&plan.forwardTo.length<=1)
  const peers=plan.peers.map(p=>({...p,address:endpoint(p)}))
  const approved=new Map(peers.map(p=>[p.id,p.address]))
  requireThat(approved.size===peers.length&&new Set(peers.map(p=>p.ip)).size===peers.length&&
    !peers.some(p=>p.ip===plan.bind||p.id===peerIdFromPrivateKey(identity).toString()))
  const forwards=plan.forwardTo.map(p=>{
    requireThat(approved.has(p))
    return approved.get(p)
  })
  const topic='/sovereign/test/c1-routes/1.0.0/'+plan.digest
  const sourceTransport=sourceBoundTcp({profile:plan.profile,source:plan.sourceAddress,approvedSource:plan.bind})
  const node=await createSourceBoundRelay({address:plan.bind,port:4401,sourceTransport,peers:peers.map(({id,ip})=>({id,ip})),
    allowed:g.live,reserve:chargeCircuit,signal:g.control,
    mesh:{identity,routes:new Set(forwards),pubsub:discoveryService(plan.digest)}})
  return lifecycle(node,g,async()=>{
    node.services.pubsub.subscribe(topic)
    for(const addr of forwards){
      await step('seed-authentication',async()=>{
        const c=await node.dial(multiaddr(addr),{force:true,signal:AbortSignal.any([g.control,AbortSignal.timeout(3500)])})
        requireThat(c.direct===true&&c.remoteAddr.toString()===addr&&
          c.remotePeer.toString()===addr.split('/').at(-1))
      })
    }
    return {ready:true, close:()=>node.services.pubsub.isStarted()&&node.services.pubsub.unsubscribe(topic)}
  })
}

// Initial contact is a single pinned native seed. No open listener or new trust.
export async function prepareFourFollower({plan,identity,authorized,signal,pinned}){
  const g=gate(plan,authorized,signal)
  requireThat(identity)
  const seed=endpoint(plan.seed)
  const seedId=plan.seed.id, digest=plan.digest, end=plan.end
  const native=sourceBoundTcp({profile:plan.profile,source:plan.sourceAddress,approvedSource:plan.bind})
  const node=await createLibp2p({start:false,privateKey:identity,addresses:{listen:[]},
    transports:[native],connectionEncrypters:[noise()],streamMuxers:[yamux()],
    connectionManager:{maxConnections:2,maxParallelDials:1},
    connectionGater:{denyDialPeer:id=>!g.live()||id.toString()!==seedId,
      denyDialMultiaddr:ma=>!g.live()||ma.toString()!==seed,denyInboundConnection:()=>true},
    services:{identify:identify(),pubsub:discoveryService(digest)}})
  return lifecycle(node,g,async()=>{
    requireThat(node.getMultiaddrs().length===0)
    const c=await node.dial(multiaddr(seed),{force:true,signal:AbortSignal.any([g.control,AbortSignal.timeout(3500)])})
    requireThat(c.direct===true&&c.remoteAddr.toString()===seed&&c.remotePeer.toString()===seedId)
    return openRouteAvailability({node,digest,pinned,authorized:g.live,signal:g.control,end})
  })
}
