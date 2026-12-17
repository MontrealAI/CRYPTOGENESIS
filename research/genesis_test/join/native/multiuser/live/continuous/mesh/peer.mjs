// Private, loopback-only TEST transport. No validator or wallet interface.
import { createLibp2p } from 'libp2p'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { tcp } from '@libp2p/tcp'
import { identify } from '@libp2p/identify'
import { bootstrap } from '@libp2p/bootstrap'
import { circuitRelayTransport, circuitRelayServer } from '@libp2p/circuit-relay-v2'
import { lpStream } from '@libp2p/utils'
import { multiaddr } from '@multiformats/multiaddr'
import { gossipsub } from './.vendor/index.js'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import { open, rename, unlink, constants } from 'node:fs/promises'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { randomUUID } from 'node:crypto'

export const protocol = '/sovereign/test/raw/1.0.0'
export const limit = 1 << 20
export const valid = key => typeof key === 'string' && /^bafkrei[a-z2-7]{52}$/.test(key)
export function ensure(value, reason) { if (!value) throw Error(reason) }

export async function verify(key, buf) {
  ensure(valid(key) && buf.byteLength <= limit, 'Object bound')
  ensure(CID.createV1(0x55, await sha256.digest(buf)).toString() === key, 'CID mismatch')
  return buf
}

export async function read(dir, key) {
  ensure(valid(key), 'CID')
  const f = await open(dir + '/' + key, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const s = await f.stat()
    ensure(s.isFile() && s.size <= limit, 'Object bound')
    const data = Buffer.alloc(s.size)
    ensure((await f.read(data)).bytesRead === s.size, 'Short read')
    return await verify(key, data)
  } finally { await f.close() }
}

export async function save(dir, name, buf) {
  const temp = dir + '/.' + randomUUID()
  const f = await open(temp, 'wx', 0o600)
  try {
    await f.writeFile(buf)
    await f.sync()
    await f.close()
    await rename(temp, dir + '/' + name)
    const d = await open(dir, 'r')
    try { await d.sync() } finally { await d.close() }
  } finally {
    await f.close()
    await unlink(temp).catch(() => {})
  }
}

export function replay(dir, pins, root, previous) {
  return new Promise((resolve, reject) => {
    const p = spawn('python', [fileURLToPath(new URL('archive.py', import.meta.url)), dir],
      { stdio: ['pipe', 'pipe', 'inherit'], timeout: 300000 })
    let output = ''
    p.stdout.on('data', chunk => {
      output += chunk
      if (output.length > 512 * 1024) p.kill()
    })
    p.on('error', reject)
    p.stdin.on('error', reject)
    p.stdin.end(JSON.stringify({ pins, root, previous }))
    p.on('close', code => {
      try {
        ensure(code === 0, 'Native replay failed')
        resolve(JSON.parse(output))
      } catch (e) { reject(e) }
    })
  })
}

export async function start({ listen = [], seeds = [], relay = false, first, privateKey } = {}) {
  const topic = '/sovereign/test/head/1/' + first
  const node = await createLibp2p({
    privateKey, addresses: { listen },
    connectionManager: { maxConnections: 16, maxParallelDials: 4, dialTimeout: 3500 },
    connectionGater: {
      denyDialMultiaddr: ma => !ma.toString().startsWith('/ip4/127.0.0.1/tcp/'),
      denyInboundConnection: c => !c.remoteAddr.toString().startsWith('/ip4/127.0.0.1/tcp/')
    },
    transports: [tcp(), circuitRelayTransport()],
    connectionEncrypters: [noise()], streamMuxers: [yamux()],
    peerDiscovery: seeds.length ? [bootstrap({ list: seeds, timeout: 25 })] : [],
    services: {
      identify: identify({ runOnLimitedConnection: true }),
      ...(relay ? { relay: circuitRelayServer({ reservations: {
        maxReservations: 4, defaultDataLimit: 128n << 20n
      } }) } : {}),
      ...(first ? { pubsub: gossipsub({
        allowedTopics: [topic], runOnLimitedConnection: true, fallbackToFloodsub: false,
        maxInboundDataLength: 16384, maxOutboundBufferSize: 65536, maxTopicBytesPerPeer: 8192,
        decodeRpcLimits: { maxSubscriptions: 4, maxMessages: 8, maxIhaveMessageIDs: 64,
          maxIwantMessageIDs: 64, maxIdontwantMessageIDs: 64, maxControlMessages: 16, maxPeerInfos: 4 }
      }) } : {})
    }
  })
  const hints = new Map()
  if (first) {
    node.services.pubsub.addEventListener('message', ({ detail: m }) => {
      if (m.topic !== topic || m.data.length > 256) return
      try {
        const h = JSON.parse(Buffer.from(m.data))
        if (valid(h.root) && Number.isSafeInteger(h.height) && h.height > 0 && h.height <= 512) {
          hints.set(h.root, h.height)
          if (hints.size > 16) hints.delete(hints.keys().next().value)
        }
      } catch {}
    })
    node.services.pubsub.subscribe(topic)
  }
  return { node, topic, hints }
}

export async function serve(peer, dir, pins, root) {
  const report = await replay(dir, pins, root)
  const allowed = new Set(report.objects)
  ensure(peer.topic.endsWith('/' + report.first), 'Network')
  let active = 0
  await peer.node.handle(protocol, async stream => {
    if (active >= 6) return stream.abort(Error('Busy'))
    active++
    try {
      const opts = { signal: AbortSignal.timeout(5000) }
      const io = lpStream(stream, { maxDataLength: 59, maxBufferSize: 256 })
      const id = Buffer.from((await io.read(opts)).subarray()).toString('utf8')
      ensure(allowed.has(id), 'Outside verified archive')
      await io.write(await read(dir, id), opts)
      await stream.close(opts)
    } catch (e) { if (process.env.MESH_TRACE) console.error("server",e); stream.abort(e) } finally { active-- }
  }, { maxInboundStreams: 6, runOnLimitedConnection: true })
  const announce = () => peer.node.services.pubsub.publish(peer.topic,
    Buffer.from(JSON.stringify({ root, height: report.height })))
  return { report, announce }
}

export async function exchange(peer, route, key) {
  ensure(valid(key), 'Invalid request')
  const opts = { signal: AbortSignal.timeout(3500), runOnLimitedConnection: true }
  const conn = peer.node.getConnections().find(c => c.status === 'open' && c.remoteAddr.toString() === route) ?? await peer.node.dial(multiaddr(route), opts)
  const path = conn.remoteAddr.toString().includes('/p2p-circuit') ? 'relay' : 'direct'
  const stream = await conn.newStream(protocol, opts)
  try {
    const io = lpStream(stream, { maxDataLength: limit, maxBufferSize: limit + 8 })
    await io.write(Buffer.from(key), opts)
    const data = await verify(key, Buffer.from((await io.read(opts)).subarray()))
    await stream.close(opts)
    return { path, data }
  } catch (e) { stream.abort(e); throw e }
}
