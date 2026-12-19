// Real pinned B2 GossipSub, loopback only. New check: learn an active relay address via another seed.
import assert from 'node:assert/strict'
import { createLibp2p } from 'libp2p'
import { tcp } from '@libp2p/tcp'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { identify } from '@libp2p/identify'
import { generateKeyPair } from '@libp2p/crypto/keys'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { circuitRelayServer } from '@libp2p/circuit-relay-v2'
import { multiaddr } from '@multiformats/multiaddr'
import { openC1Receiver } from './receiver.mjs'
import { discoveryService, openRouteAvailability } from './route-availability.mjs'
const control=new AbortController(), digest='81'.repeat(32), end=Date.now()+22000
const keys=await Promise.all(Array.from({length:4},()=>generateKeyPair('Ed25519')))
const [seedKey,relayKey,receiverKey,unusedRelayKey]=keys
const id=k=>peerIdFromPrivateKey(k).toString()
const nodes=[]
let receiver
const opts={connectionEncrypters:[noise()],streamMuxers:[yamux()],transports:[tcp()]}
try {
  async function native(privateKey,listen=true,relay=false){
    const n=await createLibp2p({...opts,privateKey,addresses:{listen:listen?['/ip4/127.0.0.1/tcp/0']:[]},
      connectionGater:relay?{denyInboundRelayReservation:p=>p.toString()!==id(receiverKey)}:undefined,
      services:{identify:identify(),pubsub:discoveryService(digest),
        ...(relay?{relay:circuitRelayServer({reservations:{maxReservations:1,reservationTtl:60000,
          applyDefaultLimit:true,defaultDataLimit:4096n,defaultDurationLimit:5000}})}:{})}})
    nodes.push(n);return n
  }
  const seed=await native(seedKey)
  const relay=await native(relayKey,true,true)
  const cold=await native(await generateKeyPair('Ed25519'),false)
  for(const middle of [seed,relay])middle.services.pubsub.subscribe("/sovereign/test/c1-routes/1.0.0/"+digest)
  const expectedTarget=id(receiverKey)
  const relayAddress=relay.getMultiaddrs()[0].toString()
  const actual=relayAddress+'/p2p-circuit/p2p/'+expectedTarget
  const unused='/ip4/127.0.0.1/tcp/12001/p2p/'+id(unusedRelayKey)+'/p2p-circuit/p2p/'+expectedTarget
  const pinned=[{target:expectedTarget,circuits:[unused,actual]}]
  const listen=openRouteAvailability({node:cold,digest,pinned,authorized:()=>true,signal:control.signal,end})
  let receiverNode
  receiver=await openC1Receiver({plan:{profile:'loopback-review',end,sourceAddress:'127.0.0.1',
    relays:[{ip:'127.0.0.1',port:Number(relayAddress.split('/')[4]),id:relay.peerId.toString()}],
    readers:[cold.peerId.toString()]},privateKey:receiverKey,approvedSource:'127.0.0.1',
    authorized:()=>true,signal:control.signal,discoveryDigest:digest,
    async attach(node) {
      receiverNode=node
    }})
  const publish=openRouteAvailability({node:receiverNode,digest,pinned,authorized:()=>true,signal:control.signal,end})
  assert.deepEqual(receiver.routes,[actual])
  await assert.rejects(publish.witnessLocalReservation(unused))
  assert.equal(listen.read(expectedTarget),null)
  const seeded=seed.getMultiaddrs()[0]
  await relay.dial(seeded,{signal:AbortSignal.timeout(4500)})
  await cold.dial(seeded,{signal:AbortSignal.timeout(4500)})
  assert.deepEqual(cold.getPeers().map(String),[seed.peerId.toString()])
  for(let i=0;i<36&&!listen.read(expectedTarget);i++){
    await publish.witnessLocalReservation(actual)
    await new Promise(r=>setTimeout(r,150))
  }
  assert.equal(listen.read(expectedTarget),actual)
  // The client has never connected to the target or the relay that reserved the route.
  assert.deepEqual(cold.getPeers().map(String),[seed.peerId.toString()])
  control.abort()
  assert.equal(listen.read(expectedTarget),null)
  console.log(JSON.stringify({scope:'exact B2 GossipSub, loopback only',distinctBootstrapAndRelay:true,
    bootstrapOnlyColdConnections:1,approvedPotentialCircuits:2,actualReservationLearnedAutomatically:true,
    publisherWithoutReservationRefused:true,withdrawalClearsLearnedRoute:true},null,2))
} finally {
  control.abort()
  await receiver?.stop()
  await Promise.allSettled(nodes.map(n=>n.stop()))
}
