// Operator-only private discovery. No authority follows from an announcement.
import { attachHeads, headTopic } from './heads.mjs'
import { bootstrap } from '@libp2p/bootstrap'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { gossipsub } from './gossip/index.js'
import { createRelay } from './relay.mjs'

const root = 'bafkreielvyr2gi6hqhlrfkrokhxkkfbkbih4v4fkybz7zzci4izlpgrzri'
export const topic = '/sovereign/test/reader/1/' + root

export async function prepareMesh (policy) {
  const { identity, seeds, outboundOnly, peers, signal, allowed } = policy
  const self = peerIdFromPrivateKey(identity).toString()
  const names = new Set(peers.map(p => p.id))
  if (names.has(self) || !Array.isArray(seeds) || seeds.length > peers.length ||
      new Set(seeds.map(p => p.id)).size !== seeds.length) throw Error('Invalid seeds')
  const list = seeds.map(({ id, port }) => {
    if (!names.has(id) || !Number.isInteger(port) || port < 1024 || port > 65535) throw Error('Unapproved seed')
    return '/ip4/' + peers.find(p => p.id === id).ip + '/tcp/' + port + '/p2p/' + id
  })
  const mesh = { identity, tunnel: policy.tunnel === true, outboundOnly: outboundOnly === true, routes: new Set(list),
    discovery: list.length ? [bootstrap({ list, timeout: 200 })] : [],
    pubsub: gossipsub({ allowedTopics: policy.native ? [topic, headTopic(policy.native.first)] : [topic, '/sovereign/test/bootstrap/1'], fallbackToFloodsub: false, maxInboundDataLength: 16384,
      maxOutboundBufferSize: 65536, maxTopicBytesPerPeer: 8192, allowPublishToZeroTopicPeers: true }) }
  const node = await createRelay({ ...policy, mesh })
  const live = () => {
    try { return !signal.aborted && allowed() === true } catch { return false }
  }
  const pub = node.services.pubsub
  const hints = new Map()
  pub.addEventListener('message', ({ detail: m }) => {
    if (!live() || m.type !== 'signed' || m.topic !== topic || m.data.length > 180 ||
        !names.has(m.from.toString())) return
    try {
      const msg = JSON.parse(Buffer.from(m.data))
      if (msg.root !== root || !Number.isSafeInteger(msg.at) || Math.abs(Date.now() - msg.at) > 30000) return
      const id = m.from.toString()
      if (msg.at > (hints.get(id) ?? 0)) hints.set(id, msg.at)
    } catch {}
  })
  let native, timer, guard, busy = false, ended = false
  const stop = async () => {
    ended = true
    native?.close()
    clearInterval(timer)
    clearInterval(guard)
    hints.clear()
    await node.stop()
  }
  async function announce () {
    if (!live() || ended || policy.hasReader?.() !== true) return
    await pub.publish(topic, Buffer.from(JSON.stringify({ root, at: Date.now() })))
  }
  async function tick () {
    if (!live()) return stop()
    if (busy || ended) return
    busy = true
    try {
      for (const seed of list) {
        if (!live() || ended) break
        const id = seed.split('/').at(-1)
        if (!node.getPeers().some(p => p.toString() === id)) {
          const { multiaddr } = await import('@multiformats/multiaddr')
          await node.dial(multiaddr(seed), { signal: AbortSignal.timeout(2500) }).catch(() => {})
        }
      }
      await announce()
      await native?.announce()
      await native?.sync()
    } finally { busy = false }
  }
  async function start () {
    if (ended || !live() || node.status !== 'stopped') throw Error('No active approval')
    try {
      await node.start()
      if (!live() || ended) throw Error('Approval ended')
      pub.subscribe(topic)
      if (policy.native) native = await attachHeads(node, names, () => live() && !ended, policy.native)
      if (ended || !live()) throw Error("Approval ended")
      signal.addEventListener('abort', () => { void stop() }, { once: true })
      guard = setInterval(() => { if (!live()) void stop() }, 100)
      timer = setInterval(() => { tick().catch(stop) }, 10000)
    } catch (err) { await stop(); throw err }
  }
  return { node, start, stop, announce, native: () => native, candidates: () => live() && !ended
    ? [...hints].filter(([, at]) => Math.abs(Date.now() - at) <= 30000).map(([id]) => id) : [] }
}

// Approved transport identity and seed ports come from the operator, never from a web page.
export async function startRelayProfile (approval) {
  const { readFile } = await import('node:fs/promises')
  const { createHash } = await import('node:crypto')
  const bytes = await readFile(new URL('./roles.json', import.meta.url))
  if (bytes.length > 16384 || createHash('sha256').update(bytes).digest('hex') !== approval.digest) {
    throw Error('Profile changed')
  }
  const config = JSON.parse(bytes)
  if (config.schema !== 'private-node-1' || !config.relay ||
      Object.keys(config).sort().join() !== 'gateway,relay,schema') throw Error('No relay profile')
  const { address, port, peers } = config.relay
  const mesh = await prepareMesh({ ...approval, address, port, peers })
  await mesh.start()
  return { stop: mesh.stop, candidates: mesh.candidates, peerId: mesh.node.peerId.toString() }
}
