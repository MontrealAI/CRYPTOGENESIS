import { verify as verifySignature } from 'node:crypto'
import { mkdir, readFile, readdir, lstat } from 'node:fs/promises'
import { createServer } from 'node:http'
import { multiaddr } from '@multiformats/multiaddr'
import { ensure, exchange, limit, protocol, read, replay, save, start, valid, verify } from './peer.mjs'

const budget = 128 << 20
const address = /^\/ip4\/127\.0\.0\.1\/tcp\/[1-9][0-9]{0,4}\/p2p\/[a-zA-Z0-9]{32,64}(?:\/p2p-circuit\/p2p\/[a-zA-Z0-9]{32,64})?$/
const integer = n => Number.isSafeInteger(n) && n > 0
const absent = err => { if (err.code !== 'ENOENT') throw err }
export const bytes = body => Buffer.from(JSON.stringify(body))

export function authenticate(envelope, trust, now = Date.now(), historical = false) {
  const { body: b, signature } = envelope
  ensure(bytes(envelope).length <= 16384 && trust.key.asymmetricKeyType === 'ed25519' &&
    verifySignature(null, bytes(b), trust.key, Buffer.from(signature, 'base64')), 'Signature')
  ensure(b.schema === 'sovereign-test-routes-1' && b.protocol === protocol &&
    b.chain === trust.pins.chain && b.first === trust.pins.cid && valid(b.first), 'Network')
  ensure(integer(b.serial) && integer(trust.minimum) && (historical || b.serial >= trust.minimum) &&
    integer(b.height) && b.height <= 512 && valid(b.root), 'Version or root')
  ensure(integer(b.issued) && integer(b.expires) && b.expires > b.issued &&
    b.expires - b.issued <= 21600000 && (historical || (now >= b.issued && now < b.expires)), 'Expiry')
  ensure(Array.isArray(b.routes) && b.routes.length >= 1 && b.routes.length <= 6 &&
    new Set(b.routes).size === b.routes.length && b.routes.every(a => typeof a === 'string' &&
      address.test(a) && multiaddr(a).toString() === a), 'Local routes only')
  ensure(Array.isArray(b.https) && b.https.length <= 2 && b.https.every(u =>
    typeof u === 'string' && /^https:\/\/localhost:[0-9]{1,5}$/.test(u) && new URL(u).origin === u), 'TLS origin')
  return b
}

export async function select(dir, trust, candidates) {
  ensure(candidates.length <= 6, 'Route count')
  const path = dir + '/routes.json'
  const saved = await readFile(path).catch(absent)
  const prior = saved && JSON.parse(saved)
  const floor = prior && authenticate(prior, trust, Date.now(), true)
  const good = []
  for (const e of candidates) {
    try { authenticate(e, trust); good.push(e) } catch {}
  }
  if (!good.length && prior) { authenticate(prior, trust); good.push(prior) }
  ensure(good.length, 'No valid signed routes')
  const best = good.sort((a,b) => b.body.serial - a.body.serial)[0]
  const b = best.body
  for (const d of [floor, ...good.map(g => g.body)].filter(Boolean)) {
    ensure(d.serial <= b.serial && (d.serial !== b.serial || bytes(d).equals(bytes(b))), 'Rollback or conflict')
    ensure(d.height <= b.height && (d.height !== b.height || d.root === b.root), 'Checkpoint regression')
  }
  await save(dir, 'routes.json', bytes(best))
  return b
}

async function httpsObject(origin, key) {
  const r = await fetch(origin + '/ipfs/' + key, { redirect: 'error', signal: AbortSignal.timeout(3500) })
  if (r.status !== 200) { await r.body?.cancel(); throw Error('Unavailable') }
  let length = 0
  const chunks = []
  for await (const chunk of r.body) {
    length += chunk.length
    ensure(length <= limit, 'Too large')
    chunks.push(chunk)
  }
  return { path: 'https', data: await verify(key, Buffer.concat(chunks)) }
}

export async function sync(dir, trust, candidates, { interruptAfter, onPeer, anchorRoot = trust.pins.cid } = {}) {
  await mkdir(dir, { recursive: true, mode: 0o700 })
  ensure((await lstat(dir)).isDirectory(), 'Archive directory')
  const routes = await select(dir, trust, candidates)
  const active = () => ensure(routes.issued <= Date.now() && Date.now() < routes.expires, 'Expired')
  const previous = await readFile(dir + '/head').then(JSON.parse).catch(absent)
  ensure(!previous || (previous.first === routes.first && previous.height <= routes.height), 'History regression')
  let stored = 0
  for (const name of await readdir(dir)) if (valid(name)) stored += (await lstat(dir + '/' + name)).size
  ensure(stored <= budget, 'Archive full')
  const metrics = { direct: 0, relay: 0, https: 0, reused: 0, failures: 0, payload: 0 }
  const order = [...routes.routes].sort((a,b) => Number(a.includes('circuit')) - Number(b.includes('circuit')))
  const peer = await start({ first: routes.first, seeds: order })
  const failed = new Set()
  let fetched = 0
  async function get(key) {
    active()
    ensure(valid(key), 'Invalid CID')
    const cached = await read(dir, key).catch(absent)
    if (cached) { metrics.reused++; return cached }
    for (const a of [...order, ...routes.https]) {
      if (failed.has(a)) continue
      let result
      for (let attempt = 0; attempt < 2; attempt++) try {
        result = a.startsWith('https:') ? await httpsObject(a, key) : await exchange(peer, a, key)
        break
      } catch (err) {
        if (process.env.MESH_TRACE) console.error(err.message)
        metrics.failures++
      }
      if (!result) {
        failed.add(a)
        continue
      }
      active()
      stored += result.data.length
      ensure(stored <= budget, 'Archive full')
      await save(dir, key, result.data)
      metrics[result.path]++
      metrics.payload += result.data.length
      if (++fetched === interruptAfter) throw Error('Planned interruption')
      return result.data
    }
    throw Error('Proof unavailable')
  }
  try {
    if (onPeer) await onPeer(peer)
    // A hint cannot replace the signed target, the stored prefix or native replay.
    const m = JSON.parse(await get(routes.root))
    const parts = ['seals','checkpoints','receipts']
    ensure(m.schema === 'join-native-history-1' && valid(m.profile) &&
      parts.every(k => Array.isArray(m[k]) && m[k].length === routes.height && m[k].every(valid)), 'Manifest')
    const keys = new Set([m.profile, ...parts.flatMap(k => m[k])])
    for (const k of keys) await get(k)
    const native = await replay(dir, trust.pins, routes.root, previous)
    ensure(native.height === routes.height && native.objects.includes(anchorRoot), 'Height or anchor')
    const anchor = JSON.parse(await read(dir, anchorRoot))
    ensure(anchor.schema === m.schema && anchor.profile === m.profile &&
      parts.every(k => Array.isArray(anchor[k]) && anchor[k].length <= routes.height &&
        anchor[k].every((v, i) => v === m[k][i])), 'Wrong trusted prefix')
    active()
    const marker = { first: native.first, root: native.root, height: native.height, objects: native.objects.length }
    await save(dir, 'head', bytes(marker))
    return { native, metrics, marker }
  } finally { await peer.node.stop() }
}

// Only expose objects from an already replayed archive to the existing #200 replica adapter.
export async function reader(dir, native) {
  const allowed = new Set(native.objects)
  let active = 0
  const server = createServer({ maxHeaderSize: 4096, requestTimeout: 5000, headersTimeout: 4000 }, async (req,res) => {
    const key = /^\/ipfs\/(bafkrei[a-z2-7]{52})(?:\?format=raw)?$/.exec(req.url)?.[1]
    if (req.method !== 'GET' || !allowed.has(key) || active >= 8) return res.writeHead(503).end()
    active++
    try { res.writeHead(200, { 'Content-Type': 'application/octet-stream', 'Cache-Control': 'no-store' })
      .end(await read(dir, key))
    } catch { res.destroy() } finally { active-- }
  })
  server.maxConnections = 16
  await new Promise((ok,fail) => server.once('error',fail).listen(0,'127.0.0.1',ok))
  return server
}
