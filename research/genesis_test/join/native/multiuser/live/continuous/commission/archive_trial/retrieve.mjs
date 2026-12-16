// Read only an explicitly approved private mirror from current signed discovery.
// No saved directories, identities, announcements, wallet data or proof cache.
import { createHash } from 'node:crypto'
import { writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const digest = b => createHash('sha256').update(b).digest('hex')
function need(ok) { if (!ok) throw Error('Archive route unavailable') }

export function select(routes, mirror, via) {
  need(['direct','relay'].includes(via) && /^[0-9a-f]{64}$/.test(mirror))
  const candidates = routes.filter(r => digest(r.split('/').at(-1)) === mirror &&
    r.includes('/p2p-circuit/') === (via === 'relay'))
  need(candidates.length > 0)
  return candidates
}

export async function retrieve(keys, via, read, folder) {
  need(keys.length === 9 && new Set(keys).size === 9)
  const objects = []
  for (const cid of keys) {
    need(/^bafkrei[a-z2-7]{52}$/.test(cid))
    const {path, data} = await read(cid)
    need(path === via && Buffer.isBuffer(data) && data.length <= 1048576)
    // exchange checked the CID on the wire. Native replay independently
    // authenticates the complete readback before the trial reports a receipt.
    await writeFile(join(folder,cid),data,{flag:'wx',mode:0o600})
    objects.push({cid, path, bytes:data.length})
  }
  return objects
}

async function main() {
  process.umask(0o077)
  const [app, folder, trustFile, trustHash, mirror, via, pinsFile, keysFile] = process.argv.slice(2)
  const load = name => import(pathToFileURL(join(app,'beacon/peer',name)))
  const {bounded, trust} = await load('observer.mjs')
  const {choose, collect, connect, exchange, network, protocol, validate} = await load('swarm.mjs')
  const pins = JSON.parse(await bounded(pinsFile))
  const keys = JSON.parse(await bounded(keysFile))
  const t = trust(await bounded(trustFile),trustHash,pins.cid,pins.chain)
  const start = performance.now()
  const records = await collect(t.bootstrap,'/beacon.json',16384)
  const ticket = choose(t, records)
  const routes = select(ticket.body.routes, mirror, via)
  const discoveryMs = Math.round(performance.now()-start)
  const cfg = network({binding:t.digest,allowed:t.allowed,routes,protocol}, t)
  const peer = await connect({pins},cfg,undefined,false,()=>{})
  try {
    const objects = await retrieve(keys,via,async key => {
      for (const route of routes) {
        validate(t,ticket)
        try {
          const result = await exchange(peer,route,key)
          validate(t,ticket)
          return result
        } catch {}
      }
      throw Error('No approved path')
    },folder)
    validate(t,ticket)
    console.log(JSON.stringify({objects,discoveryMs,version:ticket.body.version,
      transportMs:Math.round(performance.now()-start)}))
  } finally { await peer.node.stop() }
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  main().catch(() => {
    console.error('Private proof path unavailable / Chemin privé indisponible')
    process.exitCode = 1
  })
}
