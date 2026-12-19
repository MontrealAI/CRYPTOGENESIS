import { constants } from 'node:fs'
import { open, mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { cidOf, connect, openMirror, announce, fetchArchive, filterAnnouncement, require, LIMIT } from './mirror.mjs'

process.umask(0o077)
const [input, output, chain, ...extra] = process.argv.slice(2)
require(input && output && chain && !extra.length, 'Usage: node trial.mjs INPUT NEW_OUTPUT_DIR CHAIN_ID')
const f = await open(input, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
let source
try {
  const s = await f.stat()
  require(s.isFile() && s.size > 0 && s.size <= LIMIT, 'Input must be a bounded, nonempty regular file')
  source = Buffer.alloc(s.size + 1)
  require((await f.read(source)).bytesRead === s.size, 'Input size changed')
  source = source.subarray(0, s.size)
} finally { await f.close() }
const directory = resolve(output)
await mkdir(directory, { mode: 0o700 })

const stopped = new Set()
const services = []
const own = (obj, stop = () => obj.stop()) => { services.push([obj, stop]); return obj }
const peer = p => own(p, () => p.node.stop())
async function stop(obj) {
  if (stopped.has(obj)) return
  const [, close] = services.find(([item]) => obj === item)
  await close()
  stopped.add(obj)
}
const id = p => p.node.peerId.toString()
async function addr(agent, circuit = false) {
  for (let i = 0; i < 50; i++) {
    const route = agent.node.getMultiaddrs().map(String).find(s => s.includes('/p2p-circuit/') === circuit)
    if (route) return route
    await delay(100)
  }
  throw Error('Private route unavailable')
}
const cid = await cidOf(source)
try {
  const originalMirror = own(await openMirror(directory + '/original'))
  require(cid === await originalMirror.pin(source), 'Original pin mismatch')
  const original = peer(await connect({ chain, mirror: originalMirror, serve: cid }))
  const initial = peer(await connect({ chain, seeds: [await addr(original)] }))
  for (let i = 0; i < 60 && !initial.discovered.has(id(original)); i++) await delay(100)
  require(initial.discovered.has(id(original)), 'libp2p bootstrap discovery event missing')
  let hint = false
  const listener = ({ detail }) => { hint ||= filterAnnouncement(initial, detail, id(original), cid) }
  initial.node.services.pubsub.addEventListener('message', listener)
  let lastError
  for (let i = 0; i < 60 && !hint; i++) {
    try { await announce(original) } catch (e) { lastError = e }
    await delay(100)
  }
  require(hint, 'Signed GossipSub hint not received: ' + (lastError?.message ?? 'timeout'))
  const alien = await cidOf(Buffer.from('unapproved-disposable-CID'))
  let unapprovedRefused = false
  try { await fetchArchive(initial, await addr(original), alien) } catch { unapprovedRefused = true }
  require(unapprovedRefused, 'Unapproved CID served')
  const first = await fetchArchive(initial, await addr(original), cid)
  require(first.path === 'direct' && first.data.equals(source), 'Initial direct retrieval mismatch')

  const replicaDir = directory + '/replica'
  const replicaWriting = own(await openMirror(replicaDir))
  await replicaWriting.pin(first.data, cid)
  await stop(replicaWriting)
  await stop(original)
  await stop(originalMirror)
  await stop(initial)
  const replica = own(await openMirror(replicaDir))
  require((await replica.read(cid)).equals(source), 'Cold replica did not retain original CID')

  const relay = peer(await connect({ chain, relay: true }))
  const provider = peer(await connect({ chain, relayHop: await addr(relay), mirror: replica, serve: cid }))
  const late = peer(await connect({ chain }))
  const later = await fetchArchive(late, await addr(provider, true), cid)
  require(later.path === 'relayed' && later.data.equals(source), 'Replacement Circuit Relay v2 path or bytes did not match')
  await stop(late)
  await stop(provider)
  await stop(relay)
  await stop(replica)
  const cold = own(await openMirror(replicaDir))
  require((await cold.read(cid)).equals(later.data), 'Offline verification mismatch after all transport peers stopped')
  await stop(cold)

  await writeFile(directory + '/retrieved.bin', later.data, { flag: 'wx', mode: 0o600 })
  const report = {
    schema: 'browser-genesis-test-transport/1', scope: 'single-host-loopback-transport-only', chain, cid,
    bytes: later.data.length, discovery: 'libp2p-configured-bootstrap', gossipSub: 'signed-hint-received-by-direct-peer', direct: first.path,
    replacement: 'circuit-relay-v2', replacementTransport: later.path, range: 'one-explicitly-approved-CID',
    unapprovedCIDRefused: unapprovedRefused, originalServingPeerStopped: true, pinRestartReadback: true,
    offlinePinVerifiedAfterAllPeersStopped: true, nativeSettlementVerifiedByMirror: false,
    externalSharing: false
  }
  await writeFile(directory + '/report.json', JSON.stringify(report, null, 2)+'\n', { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify(report))
} finally {
  for (const [item, close] of services.reverse()) {
    if (!stopped.has(item)) await close()
  }
}
