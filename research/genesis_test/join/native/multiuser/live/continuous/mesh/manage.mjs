// Single writer via node-test. Offline archival mode only. No live enrollment.
import { panel } from './panel.mjs'
import { createPublicKey } from 'node:crypto'
import { mkdir, readFile, lstat } from 'node:fs/promises'
import { resolve } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { ensure, read, replay, save, serve, start, valid } from './peer.mjs'
import { authenticate, bytes, reader, sync } from './sync.mjs'

const [action, folder, anchor, ...args] = process.argv.slice(2)
const dir = resolve(folder)
async function json(path, max = 16384) {
  const s = await lstat(path)
  ensure(s.isFile() && s.size <= max, 'Invalid local record')
  return JSON.parse(await readFile(path))
}
const { pins, root, routeKey, minimum } = await json(anchor, 1 << 20)
ensure(valid(pins.cid) && valid(root), 'Missing trusted anchor')
const trust = routeKey && { pins, key: createPublicKey(routeKey), minimum }
const summary = n => ({ state: 'Historical TEST only', writes: false, signer: false, height: n.height,
  root: n.root, legacy: n.legacy, objects: n.objects.length, first: n.first, changes: n.changes })
const show = value => console.log(JSON.stringify(value))
let stopping = false
process.on('SIGINT', () => { stopping = true })
process.on('SIGTERM', () => { stopping = true })

async function audit(path) {
  // For updated archives require a new, independently supplied exact root at recovery.
  return replay(path, pins, root)
}

if (action === 'audit') {
  show(summary(await audit(dir)))
} else if (action === 'copy') {
  const current = await audit(dir)
  const dest = resolve(args[0])
  await mkdir(dest, { mode: 0o700 })
  for (const k of current.objects) await save(dest, k, await read(dir, k))
  const result = await audit(dest)
  const saved = await json(dir + '/routes.json').catch(err => {
    if (err.code !== 'ENOENT') throw err
  })
  if (saved) {
    ensure(trust, 'Route key required for backup')
    const b = authenticate(saved, trust, Date.now(), true)
    ensure(b.root === root, 'Outstanding route update')
    await save(dest, 'routes.json', bytes(saved))
  }
  await save(dest, 'head', bytes({ first: pins.cid, height: result.height, root, objects: result.objects.length }))
  show(summary(result))
} else if (action === 'sync' || action === 'follow') {
  ensure(trust && args.length >= 2 && args.length <= 6, 'Need pinned key and two to six route feeds')
  do {
    const candidates = await Promise.all(args.map(a => json(a).catch(() => null)))
    try {
      // Bootstrap files are delivered separately by infrastructure. Never use a hint as a pin.
      const live = candidates.filter(Boolean)
      const { native, metrics } = await sync(dir, trust, live, { anchorRoot: root })
      show({ ...summary(native), metrics })
    } catch (e) {
      if (action === 'sync') throw e
      show({ state: 'Paused', writes: false, reason: e.message })
    }
    if (action === 'sync') break
    for (let i=0; i<60 && !stopping; i++) await delay(1000)
  } while (!stopping)
} else if (action === 'mirror' || action === 'read') {
  const peer = action === 'mirror' ? await start({ first: pins.cid, listen: ['/ip4/127.0.0.1/tcp/0'] }) : null
  let server, dashboard
  try {
    const service = peer && await serve(peer, dir, pins, root)
    const native = service?.report ?? await audit(dir)
    server = await reader(dir, native)
    dashboard = await panel(dir, native, peer, server.address().port)
    show({ ...summary(native), port: server.address().port, dashboard: 'http://127.0.0.1:' + dashboard.address().port,
      peers: peer?.node.getMultiaddrs().map(String) ?? [] })
    for (let tick = 0; !stopping; tick++) {
      if (peer && tick % 15 === 0 && peer.node.services.pubsub.getSubscribers(peer.topic).length) {
        await service.announce().catch(() => show({ state: 'Announcement unavailable' }))
      }
      await delay(1000)
    }
  } finally {
    server?.close()
    dashboard?.close()
    await peer?.node.stop()
  }
} else throw Error('Expected audit, copy, sync, follow, read or mirror')
