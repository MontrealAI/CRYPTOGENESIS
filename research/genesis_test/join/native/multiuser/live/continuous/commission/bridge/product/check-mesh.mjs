import assert from 'node:assert/strict'
import { generateKeyPair } from '@libp2p/crypto/keys'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { multiaddrConnectionPair } from '@libp2p/utils'
import { multiaddr } from '@multiformats/multiaddr'
import { setTimeout as delay } from 'node:timers/promises'
import { prepareMesh, topic } from './mesh.mjs'

const keys = await Promise.all([0,1,2].map(() => generateKeyPair('Ed25519')))
const peers = keys.map((key, i) => ({ id: peerIdFromPrivateKey(key).toString(), ip: '10.1.0.' + (i + 1) }))
let allowed = false
const policy = i => ({ identity: keys[i], address: peers[i].ip, port: 8443,
  peers: peers.filter((_, j) => j !== i), outboundOnly: true,
  seeds: i ? [{id: peers[0].id, port:8443}] : [], signal: new AbortController().signal,
  allowed: () => allowed, reserve: () => false, hasReader: () => i === 0 })
const [a,b] = await Promise.all([0,1].map(i => prepareMesh(policy(i))))
await assert.rejects(a.start())
await assert.rejects(prepareMesh({...policy(1),seeds:[{id:'unknown',port:8443}]}))
allowed = true
let discovered = false
b.node.addEventListener('peer:discovery', e => { if (e.detail.id.toString() === peers[0].id) discovered = true })
// Substitute only the TCP connection with a paired in-memory byte stream.
b.node.components.transportManager.getTransports()[0].dial = async id => {
  assert.equal(id.toString(), '/ip4/10.1.0.1/tcp/8443/p2p/' + peers[0].id)
  const addr = i => multiaddr('/ip4/'+peers[i].ip+'/tcp/8443/p2p/'+peers[i].id)
  const [outbound,inbound] = multiaddrConnectionPair({
    outbound:{remoteAddr:addr(0)}, inbound:{remoteAddr:addr(1)} })
  const opts = { signal: AbortSignal.timeout(3500) }
  const [conn] = await Promise.all([b.node.components.upgrader.upgradeOutbound(outbound,opts),
    a.node.components.upgrader.upgradeInbound(inbound,opts)])
  return conn
}
async function until (f) {
  for (let i=0;i<70;i++) { if (f()) return; await delay(80) }
  throw Error('Timed out')
}
try {
  await a.start(); await b.start()
  await until(() => discovered && a.node.services.pubsub.getSubscribers(topic).length === 1)
  assert.equal(a.node.getConnections()[0].encryption,'/noise')
  assert.equal(a.node.getConnections()[0].multiplexer,'/yamux/1.0.0')
  await a.node.services.pubsub.publish(topic, Buffer.from('{"root":"other","at":1}'))
  await delay(150)
  assert.deepEqual(b.candidates(),[])
  await a.announce()
  await until(() => b.candidates().length === 1)
  assert.deepEqual(b.candidates(),[peers[0].id])
  console.log('PASS bootstrap, Noise, Yamux, signed GossipSub reader hint')
} finally {
  allowed=false
  await Promise.all([a.stop(),b.stop()])
  assert.deepEqual(b.candidates(),[])
}
