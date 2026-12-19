import { createHash } from 'node:crypto'
// Review-only private C1 route availability. No new trust, crawling, listener or credential.
import { gossipsub, StrictSign } from './gossip/index.js'
import { peerIdFromString } from '@libp2p/peer-id'
import { multiaddr } from '@multiformats/multiaddr'
const age=12000
const fresh=1500
const authentic=new WeakMap()
export function isRouteAvailability (value,digest) { return authentic.get(value)===digest }
function requireThat(ok){if(!ok)throw Error('Unapproved C1 discovery profile')}
function scope(value){ requireThat(/^[a-f0-9]{64}$/.test(value)); return '/sovereign/test/c1-routes/1.0.0/'+value }
export function discoveryService(digest){
  return gossipsub({allowedTopics:[scope(digest)],globalSignaturePolicy:StrictSign,
    runOnLimitedConnection:true,fallbackToFloodsub:false,allowPublishToZeroTopicPeers:true,
    maxInboundDataLength:16384,maxOutboundBufferSize:65536,maxTopicBytesPerPeer:8192})
}
export function openRouteAvailability({node,digest,pinned,authorized,signal,end}){
  const topic=scope(digest), now=Date.now()
  requireThat(typeof authorized==='function' && signal instanceof AbortSignal &&
    Number.isSafeInteger(end) && end>now && end-now<=600000 &&
    Array.isArray(pinned) && pinned.length>0 && pinned.length<=8)
  const approved=new Map()
  for(const entry of pinned) {
    const peer=peerIdFromString(entry.target).toString()
    if (entry.circuitDigest !== undefined) {
      requireThat(peer===entry.target && !approved.has(peer) && /^[a-f0-9]{64}$/.test(entry.circuitDigest))
      const digest=entry.circuitDigest
      approved.set(peer,{has:address=>typeof address==='string' && address.endsWith('/p2p-circuit/p2p/'+peer) &&
        createHash('sha256').update(address).digest('hex')===digest})
      continue
    }
    requireThat(peer===entry.target&&!approved.has(peer)&&Array.isArray(entry.circuits)&&
      entry.circuits.length>0&&entry.circuits.length<=2)
    const paths=new Set()
    for(const input of entry.circuits){
      const ma=multiaddr(input)
      requireThat(ma.toString()===input&&/^\/ip4\/[^/]+\/tcp\/\d+\/p2p\/[^/]+\/p2p-circuit\/p2p\/[^/]+$/.test(input)&&
        input.endsWith('/p2p-circuit/p2p/'+peer)&&!paths.has(input))
      paths.add(input)
    }
    approved.set(peer,paths)
  }
  const live=()=>{
    try {return !closed&&!signal.aborted&&Date.now()<end&&authorized()===true}
    catch{return false}
  }
  let closed=false
  requireThat(live()&&node.services.pubsub)
  const records=new Map(), service=node.services.pubsub
  const observe=({detail:m})=>{
    if(!live()||m.type!=='signed'||m.topic!==topic||m.data.byteLength>500) return
    try{
      const id=m.from.toString(), s=JSON.parse(new TextDecoder().decode(m.data)), t=Date.now()
      if(Object.keys(s).sort().join()!=='address,at,v'||s.v!==1||
        !Number.isSafeInteger(s.at)||s.at>t+fresh||s.at<t-age||
        approved.get(id)?.has(s.address)!==true) return
      if(s.at<=(records.get(id)?.at??0))return
      records.set(id,{address:s.address,at:s.at})
    }catch{}
  }
  service.addEventListener('message',observe)
  service.subscribe(topic)
  function close(){
    if(closed)return
    closed=true
    service.removeEventListener('message',observe)
    if(service.isStarted())service.unsubscribe(topic)
    records.clear()
  }
  signal.addEventListener('abort',close,{once:true})
  const handle=Object.freeze({
    close,
    read(peer){
      if(!live())return null
      const row=records.get(peer)
      return row && Date.now()-row.at<=age ? row.address : null
    },
    async witnessLocalReservation(address){
      const me=node.peerId.toString()
      requireThat(live()&&approved.get(me)?.has(address)===true&&
        node.getMultiaddrs().map(String).includes(address))
      return service.publish(topic,new TextEncoder().encode(JSON.stringify({v:1,at:Date.now(),address})))
    }
  })
  authentic.set(handle,digest)
  return handle
}
