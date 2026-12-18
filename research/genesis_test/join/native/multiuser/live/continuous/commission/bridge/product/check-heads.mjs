import { transferWindow } from './relay-window.mjs'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { generateKeyPair } from '@libp2p/crypto/keys'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { multiaddrConnectionPair } from '@libp2p/utils'
import { multiaddr } from '@multiformats/multiaddr'
import { setTimeout as delay } from 'node:timers/promises'
import { prepareMesh, topic } from './mesh.mjs'

import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import { headTopic } from './heads.mjs'
const helper = spawn(process.argv[2], ['-IB',process.argv[3]], {stdio:['pipe','pipe','inherit']})
const lines = createInterface({input:helper.stdout})[Symbol.asyncIterator]()
const first = JSON.parse((await lines.next()).value)
let tail = Promise.resolve()
function call (op, arg) {
  const task = tail.then(async () => {
    helper.stdin.write(JSON.stringify([op,arg])+'\n')
    return JSON.parse((await lines.next()).value)
  })
  tail = task
  return task
}
const hash = async data => CID.createV1(0x55, await sha256.digest(data)).toString()
let replaced = false, source, observer, broken = false, refusal, charges = 0, budget = true
const scratch = mkdtempSync(join(tmpdir(), 'transfer-'))
const meter = transferWindow(join(scratch, 'quota'), {
  digest: 'a'.repeat(64), start: Date.now()-1, end: Date.now()+300000, bytes: 256 << 20
}, {initialize:true})
process.once('exit', () => {
  meter.close()
  rmSync(scratch, {recursive:true,force:true})
})
const charge = (dir, peer, bytes) => {
  assert.equal(bytes, 1048576)
  charges++
  return budget && meter.charge(dir, peer, bytes)
}
let bad, badID
const native = i => i !== 1 ? {
  first, charge, floor: () => (i === 2) === replaced ? source : null,
  async read (key) {
    assert.equal(i === 2, replaced)
    if (broken && key === badID) return bad.toString('base64')
    const buf = Buffer.from(await call('read',key),'base64')
    if (!broken || key !== 'h:2') return buf.toString('base64')
    return Buffer.from(buf.toString().replace(JSON.parse(buf)[broken],badID)).toString('base64')
  }
} : {
  first, charge, floor: () => observer, onFailure: (_,err) => { refusal=err.message },
  async receive (link, objects) {
    const result = await call('receive',[link,objects])
    if (result.rejected) throw Error(result.rejected)
    return (observer=result)
  }
}

const keys = await Promise.all([0,1,2].map(() => generateKeyPair('Ed25519')))
const peers = keys.map((key, i) => ({ id: peerIdFromPrivateKey(key).toString(), ip: '10.1.0.' + (i + 1) }))
let allowed = false
const policy = i => ({ native: native(i), identity: keys[i], address: peers[i].ip, port: 8443,
  peers: peers.filter((_, j) => j !== i), outboundOnly: true,
  seeds: i === 1 ? [0,2].map(n=>({id:peers[n].id,port:8443})) : [], signal: new AbortController().signal,
  allowed: () => allowed, reserve: () => false, hasReader: () => i === 0 })
const [a,b,c] = await Promise.all([0,1,2].map(i => prepareMesh(policy(i))))
await assert.rejects(a.start())
await assert.rejects(prepareMesh({...policy(1),seeds:[{id:'unknown',port:8443}]}))
allowed = true
let discovered = false
b.node.addEventListener('peer:discovery', e => { if (e.detail.id.toString() === peers[0].id) discovered = true })
// Substitute only the TCP connection with a paired in-memory byte stream.
b.node.components.transportManager.getTransports()[0].dial = async id => {
  const n = peers.findIndex(p=>id.toString() === '/ip4/'+p.ip+'/tcp/8443/p2p/'+p.id)
  assert([0,2].includes(n))
  const target = n === 0 ? a : c
  if (target.node.status !== 'started') throw Error('Peer withdrawn')
  const addr = i => multiaddr('/ip4/'+peers[i].ip+'/tcp/8443/p2p/'+peers[i].id)
  const [outbound,inbound] = multiaddrConnectionPair({
    outbound:{remoteAddr:addr(n)}, inbound:{remoteAddr:addr(1)} })
  const opts = { signal: AbortSignal.timeout(3500) }
  const [conn] = await Promise.all([b.node.components.upgrader.upgradeOutbound(outbound,opts),
    target.node.components.upgrader.upgradeInbound(inbound,opts)])
  return conn
}
async function until (f) {
  for (let i=0;i<70;i++) { if (f()) return; await delay(80) }
  throw Error('Timed out')
}
try {
  await a.start(); await c.start(); await b.start()
  await until(() => discovered && a.node.services.pubsub.getSubscribers(topic).length === 1)
  const t = headTopic(first)
  await until(() => a.node.services.pubsub.getSubscribers(t).length === 1)
  await until(() => c.node.services.pubsub.getSubscribers(t).length === 1)
  let sender = a
  await a.node.services.pubsub.publish(t, Buffer.from(JSON.stringify({ h:1, link:first, at:Date.now()-90000 })))
  await delay(200)
  assert.equal(await b.native().sync(),0)
  assert.equal(charges,0)
  async function hint () {
    await sender.native().announce()
    await delay(200)
  }
  source = await call('append',1)
  await hint()
  assert.equal(await b.native().sync(),1)
  assert.deepEqual(observer,source)
  source = await call('append',5)
  for (const [part, bytes, expected] of [
    ['receipts', '[]', 'ValueError'],
    ['checkpoints', '{}', 'KeyError'],
    ['checkpoints', '[]', 'TypeError']
  ]) {
    broken = part
    bad = Buffer.from(bytes)
    badID = await hash(bad)
    refusal = undefined
    await hint()
    assert.equal(await b.native().sync(),0)
    assert.equal(refusal,expected)
    assert.equal(observer.height,1)
  }
  broken = false
  budget = false
  await hint()
  assert.equal(await b.native().sync(),0)
  assert.equal(observer.height,1)
  budget = true
  await hint()
  await b.native().sync()
  assert.deepEqual(observer,source)
  assert.deepEqual(await call('restart'),observer)
  await a.stop()
  assert.deepEqual(await call('replace'),observer)
  replaced = true
  sender = c
  await until(() => !b.node.getConnections().some(conn=>conn.remotePeer.toString() === peers[0].id))
  assert.equal(b.node.getConnections().length,1)
  source = await call('append',13)
  for (let i=0;i<5 && observer.height < 13;i++) {
    await hint()
    await b.native().sync()
  }
  assert.deepEqual(observer,source)
  assert.equal(await b.native().sync(),0)
  assert.equal(await call('finish'),true)
  console.log('PASS stale hint refused, peer replaced, native h1/5/13, invalid receipt and checkpoints, budget, restart, source loss, charges',charges)
} finally {
  allowed=false
  helper.stdin.end()
  await Promise.all([a.stop(),b.stop(),c.stop()])
  assert.equal(await b.native().sync(),0)
}
