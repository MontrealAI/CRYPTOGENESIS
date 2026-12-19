// Disposable TEST only. This mirror gives out content-addressed bytes, never finality.
import { createHeliaLight } from 'helia/light'
import { FsBlockstore } from 'blockstore-fs'
import { FsDatastore } from 'datastore-fs'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import { createLibp2p } from 'libp2p'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { tcp } from '@libp2p/tcp'
import { circuitRelayServer, circuitRelayTransport } from '@libp2p/circuit-relay-v2'
import { bootstrap } from '@libp2p/bootstrap'
import { identify } from '@libp2p/identify'
import { lpStream } from '@libp2p/utils'
import { multiaddr } from '@multiformats/multiaddr'
import { gossipsub } from './.vendor/index.js'
import { lstat, mkdir } from 'node:fs/promises'
import { join } from 'node:path'

export const LIMIT = 32 * 1024 * 1024
const raw = 0x55
const proto = '/sovereign/browser-genesis-test/archive/1.0.0'
const cidPattern = /^bafkrei[a-z2-7]{52}$/
const chainPattern = /^[A-Za-z0-9._:-]{1,256}$/
export const require = (test, message) => { if (!test) throw Error(message) }
const deadline = () => ({ signal: AbortSignal.timeout(90000) })
const local = addr => /^\/ip4\/127\.0\.0\.1\/tcp\/\d+(?:\/|$)/.test(addr.toString())

export async function openMirror(dir) {
  await mkdir(dir, { mode: 0o700, recursive: true })
  const s = await lstat(dir)
  require(s.isDirectory() && s.uid === process.getuid() && (s.mode & 0o077) === 0, 'Mirror needs an owned private directory')
  // Helia Light with no routing, brokers or providers by default.
  for (const name of ['blocks', 'meta']) {
    const path = join(dir, name)
    try { await mkdir(path, { mode: 0o700 }) } catch (e) { if (e.code !== 'EEXIST') throw e }
    const child = await lstat(path)
    require(child.isDirectory() && child.uid === process.getuid() && (child.mode & 0o077) === 0, 'Unexpected mirror store')
  }
  const node = await createHeliaLight({
    blockstore: new FsBlockstore(join(dir, 'blocks')),
    datastore: new FsDatastore(join(dir, 'meta'))
  }).start()

  async function read(id) {
    const cid = parse(id)
    require(await node.pins.isPinned(cid), 'Unpinned CID')
    let size = 0
    const parts = []
    for await (const part of node.blockstore.get(cid, deadline())) {
      size += part.length
      require(size <= LIMIT, 'Archive exceeds byte limit')
      parts.push(part)
    }
    const data = Buffer.concat(parts, size)
    require(await cidOf(data) === id, 'Corrupt archive bytes')
    return data
  }
  async function pin(data, expected) {
    const id = await cidOf(data)
    if (expected !== undefined) require(id === expected, 'Unexpected archive CID')
    const cid = parse(id)
    if (!await node.pins.isPinned(cid)) {
      await node.blockstore.put(cid, data, deadline())
      for await (const _ of node.pins.add(cid, deadline())) { /* wait for complete pin */ }
    }
    require(Buffer.from(data).equals(await read(id)), 'Pin read-back mismatch')
    return id
  }
  return { pin, read, stop: () => node.stop() }
}

export async function cidOf(data) {
  require(data instanceof Uint8Array && data.length > 0 && data.length <= LIMIT, 'Archive byte bound')
  return String(CID.createV1(raw, await sha256.digest(data)))
}

function parse(id) {
  require(typeof id === 'string' && cidPattern.test(id), 'Invalid raw SHA-256 CID')
  const cid = CID.parse(id)
  require(cid.version === 1 && cid.code === raw && cid.multihash.code === sha256.code && cid.toString() === id, 'Noncanonical CID')
  return cid
}

export async function connect({ chain, relay = false, relayHop, mirror, serve, seeds = [] } = {}) {
  require(typeof chain === 'string' && chainPattern.test(chain), 'A bounded experimental chain identifier is required')
  require(!relayHop || (typeof relayHop === 'string' && local(relayHop)), 'Only a loopback relay is permitted')
  require(Array.isArray(seeds) && seeds.length <= 4 && seeds.every(s => typeof s === 'string' && local(s) && s.length < 256), 'Invalid local bootstrap seeds')
  require((!serve && !mirror) || (serve && mirror), 'Serving needs both a mirror and an explicit CID')
  if (serve) parse(serve)
  const topic = '/sovereign/browser-genesis-test/head/1/' + chain
  const node = await createLibp2p({
    start: false,
    ...(seeds.length ? { peerDiscovery: [bootstrap({ list: seeds, timeout: 100 })] } : {}),
    addresses: { listen: relayHop ? [relayHop + '/p2p-circuit'] : ['/ip4/127.0.0.1/tcp/0'] },
    transports: [tcp(), circuitRelayTransport()],
    connectionEncrypters: [noise()],
    streamMuxers: [yamux()],
    connectionManager: { maxConnections: 8, maxParallelDials: 2, dialTimeout: 5000 },
    connectionGater: {
      denyDialMultiaddr: addr => !local(addr),
      denyInboundConnection: c => !local(c.remoteAddr)
    },
    services: {
      identify: identify({ runOnLimitedConnection: true }),
      ...(relay ? { relay: circuitRelayServer({ reservations: { maxReservations: 3, defaultDataLimit: 72n << 20n } }) } : {}),
      pubsub: gossipsub({ allowedTopics: [topic], fallbackToFloodsub: false, runOnLimitedConnection: true,
        maxInboundDataLength: 4096, maxOutboundBufferSize: 65536, maxTopicBytesPerPeer: 8192 })
    }
  })
  const discovered = new Set()
  node.addEventListener('peer:discovery', ({ detail }) => discovered.add(detail.id.toString()))
  try {
    await node.start()
    node.services.pubsub.subscribe(topic)
    if (serve) await node.handle(proto, async (stream) => {
      try {
        const opts = deadline()
        const io = lpStream(stream, { maxDataLength: 59, maxBufferSize: 256 })
        const id = Buffer.from((await io.read(opts)).subarray()).toString()
        require(id === serve, 'CID outside the exact serving scope')
        const data = await mirror.read(id)
        await io.write(data, opts)
        await stream.close(opts)
      } catch (e) { stream.abort(e) }
    }, { maxInboundStreams: 2, runOnLimitedConnection: true })
    return { node, topic, chain, serve, discovered }
  } catch (e) { await node.stop(); throw e }
}

export async function fetchArchive(agent, route, id) {
  parse(id)
  require(local(route), 'Only a loopback candidate route is permitted')
  const opts = deadline()
  const target = multiaddr(route)
  const connection = await agent.node.dial(target, opts)
  const path = String(connection.remoteAddr).includes('/p2p-circuit/') ? 'relayed' : 'direct'
  const stream = await connection.newStream(proto, { ...opts, runOnLimitedConnection: true })
  try {
    const io = lpStream(stream, { maxDataLength: LIMIT, maxBufferSize: LIMIT + 32 })
    await io.write(Buffer.from(id), opts)
    const data = Buffer.from((await io.read(opts)).subarray())
    require(await cidOf(data) === id, 'Retrieved archive CID mismatch')
    await stream.close(opts)
    return { path, data }
  } catch (e) { stream.abort(e); throw e }
}

export async function announce(agent) {
  parse(agent.serve)
  const hint = { schema: 'browser-genesis-test-archive-hint-1', chain: agent.chain, cid: agent.serve }
  await agent.node.services.pubsub.publish(agent.topic, Buffer.from(JSON.stringify(hint)))
}

// The signed transport author is not a validator. Treat matching hints as fetch candidates.
export function filterAnnouncement(agent, detail, expectedPeer, expectedCID) {
  if (detail.topic !== agent.topic || detail.type !== 'signed' || detail.from?.toString() !== expectedPeer ||
      detail.data.length > 1024) return false
  try {
    const h = JSON.parse(Buffer.from(detail.data))
    return Object.keys(h).length === 3 && h.schema === 'browser-genesis-test-archive-hint-1' &&
      h.chain === agent.chain && h.cid === expectedCID && cidPattern.test(h.cid)
  } catch { return false }
}
