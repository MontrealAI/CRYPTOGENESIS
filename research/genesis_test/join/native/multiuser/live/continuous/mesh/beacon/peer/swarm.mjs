// No consensus or payment authority. Targets are untrusted work for native replay.
import { verify } from 'node:crypto'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import { isAbsolute } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const base = process.env.BEACON_MESH
if (!base || !isAbsolute(base)) throw Error('Set BEACON_MESH to the authenticated mesh directory')
const mesh = pathToFileURL(base + '/peer.mjs')
const { multiaddr } = await import(createRequire(mesh).resolve('@multiformats/multiaddr'))
export const { ensure, exchange, protocol, read, save, start, valid } = await import(mesh)
export const { canon, bases, collect, hash, network } = await import(new URL('field/routes.mjs', mesh))
export const { connect, share, identity } = await import(new URL('field/transport.mjs', mesh))
export const encode = value => Buffer.from(JSON.stringify(canon(value)))
const pos = n => Number.isSafeInteger(n) && n > 0
const circuit = route => route.includes('/p2p-circuit/')
const id = route => route.split('/').at(-1)
const same = (a,b) => encode(a).equals(encode(b))
const trace = e => { if (process.env.MESH_TRACE) console.error(e.message) }

export function check(t, target) {
  ensure(target.schema === 'node-native-target-1' && target.first === t.first &&
    valid(target.first) && valid(target.root) && pos(target.height) && target.chain === t.chain &&
    typeof target.tip === 'string' && target.tip.length > 0 && target.tip.length <= 512 &&
    Object.keys(target).length === 6 && encode(target).length <= 2048, 'Unrecognized target')
  return target
}

// The directory binds discovery only. There is deliberately no height or finality assertion.
function config(t, routes) {
  ensure(Array.isArray(routes) && routes.length && routes.length <= 8 &&
    new Set(routes).size === routes.length, 'Route count')
  const cfg = { allowed:t.allowed, routes, binding:t.digest, protocol }
  if (!t.loopback) return network(cfg, t)
  for (const route of routes) {
    ensure(typeof route === 'string' && route.length <= 300 &&
      /^\/ip4\/127\.0\.0\.1\/tcp\/[1-9][0-9]{0,4}\/p2p\/[A-Za-z0-9]{32,64}(?:\/p2p-circuit\/p2p\/[A-Za-z0-9]{32,64})?$/.test(route) &&
      multiaddr(route).toString() === route, 'Loopback required')
  }
  return cfg
}
export function validate(t, record, historical = false, now = Date.now()) {
  const b = record.body
  ensure(encode(record).length <= 16384 && t.key.asymmetricKeyType === 'ed25519' &&
    verify(null, encode(b), t.key, Buffer.from(record.signature, 'base64')), 'Signature')
  ensure(b.schema === 'node-native-routes-1' && b.first === t.first && valid(b.first) &&
    b.chain === t.chain && b.protocol === protocol && Object.keys(b).length === 8, 'Network')
  ensure(pos(t.minimum) && pos(b.version) && pos(b.issued) && pos(b.expires) &&
    b.issued < b.expires && b.expires - b.issued <= 21600000 &&
    (historical || (b.version >= t.minimum && b.issued <= now && now < b.expires)), 'Stale or expired')
  config(t, b.routes)
  return b
}
export function choose(t, records, prior) {
  const good = records.filter(e => { try { validate(t,e); return true } catch { return false } })
  if (prior) validate(t, prior, true)
  if (!good.length && prior) { validate(t, prior); return prior }
  ensure(good.length, 'No current signed routes')
  const best = good.sort((a,b) => b.body.version - a.body.version)[0]
  for (const e of [...good,prior].filter(Boolean)) {
    ensure(e.body.version < best.body.version || same(e.body,best.body), 'Directory rollback or conflict')
  }
  return best
}

export class Subscriber {
  constructor(trust, prior, persist) {
    this.t = trust
    this.record = prior
    this.persist = persist
    this.pending = new Map()
    this.cool = new Map()
    this.stats = { direct:0, relay:0, payload:0, failedReads:0, dialErrors:0, connections:0,
      announcements:0, coalesced:0, refused:0, directories:0, bootstrapUnavailable:0 }
  }
  async refresh() {
    const records = await collect(this.t.bootstrap, '/beacon.json', 16384)
    this.stats.bootstrapUnavailable += this.t.bootstrap.length - records.length
    const fresh = choose(this.t, records, this.record)
    if (!this.peer || fresh.body.version !== this.record?.body.version) {
      const routes = fresh.body.routes
      if (this.persist) await this.persist(fresh)
      const changed = !this.peer || !same(routes, this.record.body.routes)
      this.record = fresh
      if (changed) {
        await this.close()
        this.pending.clear()
        this.cool.clear()
        this.routes = [...routes].sort((a,b) => Number(circuit(a)) - Number(circuit(b)))
        this.publishers = new Set(routes.map(id))
        const cfg = config(this.t, routes)
        const peer = this.peer = await connect({pins:{cid:this.t.first}},cfg,undefined,false,()=>{})
        peer.node.services.pubsub.addEventListener('message', ({detail:m}) => {
          if (this.peer !== peer || m.topic !== peer.topic) return
          try {
            this.active()
            const author = m.from?.toString()
            ensure(m.type === 'signed' && this.publishers.has(author) && m.data.length <= 2048, 'Origin')
            const target = check(this.t, JSON.parse(Buffer.from(m.data)))
            // At most one unconsumed hint per authorized publisher. Never persist a hinted floor.
            const earlier = this.pending.get(author)
            if (earlier) this.stats.coalesced++
            if (!earlier || target.height >= earlier.height) this.pending.set(author, target)
            this.stats.announcements++
          } catch (e) { trace(e); this.stats.refused++ }
        })
      }
      this.stats.directories++
      this.stats.version = fresh.body.version
    }
    this.refreshAt = Math.min(Date.now()+30000, fresh.body.expires)
  }
  active() {
    const b = this.record?.body, now = Date.now()
    ensure(this.peer && b && b.issued <= now && now < b.expires, 'Directory expired or offline')
  }
  async maintain() {
    if (!this.peer || Date.now() >= this.refreshAt) await this.refresh()
    this.active()
    if (Date.now() < this.dialAt) return
    this.dialAt = Date.now() + 2500
    const node = this.peer.node
    // Dial the first hop separately for relayed gossip. The original publisher must sign the hint.
    const hops = [...new Set(this.routes.map(r => r.split('/p2p-circuit')[0]))]
    await Promise.allSettled(hops.map(async hop => {
      if (node.getConnections().some(c => c.remotePeer.toString() === id(hop) && c.status === 'open')) return
      try {
        await node.dial(multiaddr(hop), { signal:AbortSignal.timeout(3500) })
        this.stats.connections++
      } catch (e) { trace(e); this.stats.dialErrors++ }
    }))
    this.active()
  }
  async next(after=0, wait=5000) {
    ensure(Number.isSafeInteger(after) && after >= 0 && Number.isSafeInteger(wait) && wait >= 0 && wait <= 30000, 'Window')
    const deadline = performance.now()+wait
    do {
      await this.maintain()
      for (const [author,target] of this.pending) {
        this.pending.delete(author)
        if (target.height > after) return target
      }
      if (performance.now() >= deadline) break
      await delay(80)
    } while (true)
    return null
  }
  async get(cid) {
    ensure(valid(cid), 'CID')
    const deadline = performance.now()+43000
    if (!this.peer || Date.now() >= this.refreshAt) await this.refresh()
    this.active()
    for (let i=0; i<2; i++) {
      for (const route of this.routes) {
        if (!i && Date.now() < this.cool.get(route)) continue
        ensure(performance.now() < deadline, 'Read deadline')
        this.active()
        try {
          const {path,data} = await exchange(this.peer, route, cid)
          this.active()
          ensure(path === (circuit(route) ? 'relay' : 'direct'), 'Path changed')
          this.cool.delete(route)
          this.stats[path]++
          this.stats.payload += data.length
          return {path,data:data.toString('base64')}
        } catch (e) {
          trace(e)
          this.cool.set(route, Date.now()+10000)
          this.stats.failedReads++
        }
      }
      if (!i) { await delay(150); await this.refresh() }
    }
    throw Error('Proof unavailable')
  }
  async close() {
    const peer = this.peer
    this.peer = undefined
    this.dialAt = 0
    if (peer) await peer.node.stop()
  }
}

export async function publish(peer, target, trust) {
  const body = encode(check(trust, target))
  ensure(peer.topic === '/sovereign/test/head/1/'+trust.first, 'Different network')
  return peer.node.services.pubsub.publish(peer.topic, body)
}
