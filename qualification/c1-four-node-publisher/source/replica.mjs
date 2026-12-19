// C1 private TEST. No listener, network start, signer, wallet or authority.
import { lpStream } from '@libp2p/utils'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import { createHeliaLight } from 'helia/light'
import { FsBlockstore } from 'blockstore-fs'
import { FsDatastore } from 'datastore-fs'
import { join } from 'node:path'
import { createServer } from 'node:https'
import { resume } from './entrance.mjs'
import { prepareMesh, topic } from './mesh.mjs'
import { relayWindow, transferWindow } from './relay-window.mjs'
import { closeGateway } from './listener-lifecycle.mjs'

export const root = 'bafkreielvyr2gi6hqhlrfkrokhxkkfbkbih4v4fkybz7zzci4izlpgrzri'
const protocol = '/sovereign/test/reader-block/1.0.0'
const unit = 1048576
function check (ok) { if (!ok) throw Error('Private reader unavailable') }
async function verified (key, bytes) {
  check(bytes.length && bytes.length <= unit &&
    CID.createV1(0x55, await sha256.digest(bytes)).toString() === key)
  return bytes
}

export async function openStore (dir) {
  const h = createHeliaLight({ blockstore: new FsBlockstore(join(dir,'blocks')),
    datastore: new FsDatastore(join(dir,'pins')) })
  await h.start()
  return {
    async get (key) {
      const parts = []
      for await (const part of h.blockstore.get(CID.parse(key), { offline:true })) parts.push(part)
      return verified(key, Buffer.concat(parts))
    },
    async put (key, bytes) { await h.blockstore.put(CID.parse(key), await verified(key, bytes)) },
    stop: () => h.stop()
  }
}

// Only the fixed manifest can expand the allowlist. Partial copies never serve.
export function replica (store, live, charge) {
  let routes, keys, busy = false, serving = 0
  const ready = () => Boolean(routes) && live() === true
  async function recover (source) {
    check(!busy && live() && !routes)
    busy = true
    try {
      async function load (key) {
        check(live())
        try { return await store.get(key) } catch {
          check(source && live())
          const bytes = await verified(key, await source(key))
          check(live())
          await store.put(key, bytes)
          return store.get(key)
        }
      }
      const manifest = JSON.parse(await verified(root, await load(root)))
      const all = new Set([root, ...Object.values(manifest.app).flat(), ...manifest.proofs])
      check(all.size === 21 && manifest.proofs.length === 9)
      for (const key of all) if (key !== root) await verified(key, await load(key))
      check(live())
      keys = all
      routes = new Map(Object.entries(manifest.app))
      for (const k of manifest.proofs) routes.set('/ipfs/' + k + '?format=raw', [k])
    } finally { busy = false }
  }
  async function debit (direction, id) {
    check(live() && await charge(direction, id, unit) === true && live())
  }
  async function attach (node, approved, routeAdmitted = () => true) {
    check(typeof routeAdmitted === 'function')
    await node.handle(protocol, async (stream, conn) => {
      if (!ready() || serving >= 2) return stream.abort(Error('Unavailable'))
      serving++
      try {
        const id = conn.remotePeer.toString()
        check(approved.has(id) && routeAdmitted(conn) === true)
        const opts = { signal: AbortSignal.timeout(5000) }
        const io = lpStream(stream, { maxDataLength:64, maxBufferSize:128 })
        const key = Buffer.from((await io.read(opts)).subarray()).toString()
        check(keys.has(key) && routeAdmitted(conn) === true)
        await debit('serve', id)
        const data = await store.get(key)
        check(ready() && routeAdmitted(conn) === true)
        await io.write(data, opts)
        await stream.close(opts)
      } catch (e) { stream.abort(e) } finally { serving-- }
    }, { maxInboundStreams:2, runOnLimitedConnection:true })
  }
  async function sync (mesh) {
    const failed = new Set()
    await recover(async key => {
      for (const conn of mesh.node.getConnections()) {
        const id = conn.remotePeer.toString()
        if (failed.has(id) || !mesh.candidates().includes(id)) continue
        await debit('fetch', id)
        let stream
        try {
          const opts = { signal:AbortSignal.timeout(5000), runOnLimitedConnection:true }
          stream = await conn.newStream(protocol, opts)
          const io = lpStream(stream, { maxDataLength:unit, maxBufferSize:unit+8 })
          await io.write(Buffer.from(key), opts)
          const data = Buffer.from((await io.read(opts)).subarray())
          await stream.close(opts)
          return await verified(key, data)
        } catch (e) { stream?.abort(e); failed.add(id) }
      }
      throw Error('No verified reader source')
    })
  }
  async function response (url, proof, app) {
    check(ready() && routes.has(url))
    const parts = []
    for (const k of routes.get(url)) {
      check(await (url.startsWith('/ipfs/') ? proof : app)() === true)
      check(ready())
      parts.push(await store.get(k))
    }
    check(ready())
    return Buffer.concat(parts)
  }
  return { ready, recover, attach, sync, response }
}

// Return an unbound HTTPS server. The independent host owns ACLs and withdrawal.
export function gateway (reader, host, tls, admit, proof, app) {
  check(tls?.key && tls.cert && typeof host === 'string' && host.length)
  const server = createServer({ key:tls.key, cert:tls.cert, minVersion:'TLSv1.2',
    maxHeaderSize:4096, requestTimeout:5000, handshakeTimeout:5000 }, async (q,r) => {
    try {
      const allowed = () => reader.ready() && admit(q.socket) === true
      check(allowed() && q.method === 'GET' && q.headers.host === host &&
        !q.headers['transfer-encoding'] && !q.headers['content-length'])
      const bytes = await reader.response(q.url, proof, app)
      check(allowed())
      r.writeHead(200, {'Content-Type':q.url === '/' ? 'text/html; charset=utf-8' : 'application/octet-stream',
        'Content-Length':bytes.length,'Cache-Control':'no-store','X-Frame-Options':'DENY',
        'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',Connection:'close'}).end(bytes)
    } catch { r.writeHead(403, {Connection:'close'}).end() }
  })
  server.maxConnections = 4
  server.setTimeout(5000, s => s.destroy())
  return server
}

// Host must independently authenticate the complete plan and initialize its meters once.
export async function prepare (dir, plan, authorized) {
  const { self, address, port, peers, seeds, digest, start, end } = structuredClone(plan)
  check(port === 4401 && seeds.length > 0 && seeds.every(s => s.port === port) &&
    new Set(peers.map(p => p.ip)).size === peers.length)
  check(end-start <= 600000 && topic.endsWith('/'+root) && authorized() === true)
  const identity = resume(dir,self)
  const meters = []
  let store, mesh, server, guard, stopping, stopped = false
  const sockets = new Set()
  const control = new AbortController()
  function live () {
    try { return !stopped && meters.every(m => m.allowed()) && authorized() === true }
    catch { return false }
  }
  function stop () {
    stopped = true
    stopping ??= Promise.resolve().then(withdraw)
    return stopping
  }
  async function withdraw () {
    clearInterval(guard)
    const errors = []
    const closed = closeGateway(server, sockets).catch(err => errors.push(err))
    for (const m of meters) {
      try { m.stop() } catch (e) { errors.push(e) }
      try { m.close() } catch (e) { errors.push(e) }
    }
    for (const obj of [mesh,store]) {
      try { await obj?.stop() } catch (e) { errors.push(e) }
    }
    await closed
    if (errors.length) throw new AggregateError(errors,'Withdrawal unconfirmed')
  }
  try {
    function meter (fn, name, count) {
      const m = fn(join(dir,name+'.db'), { digest,start,end,bytes:count*unit })
      meters.push(m)
      return m
    }
    const circuits = meter(relayWindow,'circuits',8)
    const blocks = meter(transferWindow,'replica',64)
    const proof = meter(transferWindow,'proof',36)
    const app = meter(transferWindow,'app',44)
    check(live())
    store = await openStore(dir)
    const reader = replica(store,live,blocks.charge)
    mesh = await prepareMesh({identity,address,port,peers,seeds,allowed:live,
      signal:control.signal,reserve:circuits.reserve,hasReader:reader.ready})
    await reader.attach(mesh.node,new Set(peers.map(p=>p.id)))
    check(live())
    const debit = m => () => live() && m.charge('serve','https',unit) === true
    // Withdraw the HTTPS listener and both stores even when the host callback fails.
    // The external host must independently enforce the same deadline.
    guard = setInterval(() => {
      if (!live()) stop().catch(() => { process.exitCode = 1 })
    }, 50)
    return { start:mesh.start, stop, ready:reader.ready, candidates:mesh.candidates,
      restore:reader.recover, sync:()=>reader.sync(mesh),
      https (host,tls,admit) {
        check(!server && live() && reader.ready())
        server = gateway(reader,host,tls,admit,debit(proof),debit(app))
        server.on('connection', socket => {
          if (!live()) return socket.destroy()
          sockets.add(socket)
          socket.once('close', () => sockets.delete(socket))
        })
        return server
      } }
  } catch (e) { await stop(); throw e }
}
