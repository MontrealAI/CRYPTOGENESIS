// Operator C. No validator, wallet, submission interface, public listener or external requests.
import { createServer } from 'node:http'
import { lstat, realpath } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
import { gzip } from 'node:zlib'
import { promisify } from 'node:util'
import { Archive, anchor, file, need, target, valid } from './archive.mjs'

const compress = promisify(gzip)
const report = item => process.stdout.write(JSON.stringify(item)+'\n')

export async function floorCheck(store, expected) {
  const t = store.head
  target(expected)
  need(t && t.height >= expected.height && t.chain === expected.chain &&
    t.first === expected.first, 'Retained chain below independent floor')
  const r = store.db.prepare('SELECT k FROM links WHERE h=?').get(expected.height)
  need(r?.k === expected.root,'Floor conflict')
  const header = JSON.parse(await store.get(r.k))
  const cp = JSON.parse(await store.get(header.checkpoints)).statement
  need(header.height === expected.height && cp.height === expected.height &&
    cp.block_id === expected.tip && cp.chain_id === expected.chain, 'Different floor checkpoint')
}

// Read only the atomic output of the designated LOCAL signer-free follower.
export async function follow(store, source, pin) {
  need(/^[a-f0-9]{64}$/.test(pin),'Independent canonical pin digest required')
  const marker = JSON.parse(await file(join(source,'beacon.json'),4096))
  need(marker.binding === pin, 'Different observer binding')
  return store.ingest(source, target(marker.target))
}

export function handler(store) {
  let active = 0
  return async (req,res) => {
    const reply = code => res.writeHead(code,{'Cache-Control':'no-store'}).end()
    const match = /^\/ipfs\/(bafkrei[a-z2-7]{52})(\?format=raw)?$/.exec(req.url)
    if (req.method !== 'GET' || !match || !valid(match[1])) return reply(404)
    if (active >= 8) return reply(503)
    active++
    const release = () => { active-- }
    res.once('close', release)
    try {
      const body = await store.get(match[1])
      const headers = {'Content-Type':'application/octet-stream','Cache-Control':'no-store',
        'X-Content-Type-Options':'nosniff', 'Vary':'Accept-Encoding'}
      const tokens = (req.headers['accept-encoding'] || '').split(',').map(x=>x.trim().toLowerCase())
      if (match[2] && tokens.includes('gzip') && tokens.filter(x=>x.split(';')[0].trim()==='gzip').length===1) {
        const packed = await compress(body,{level:1})
        if (packed.length < body.length) {
          headers['Content-Encoding']='gzip'
          return res.writeHead(200,headers).end(packed)
        }
      }
      return res.writeHead(200,headers).end(body)
    } catch (e) {
      return reply(e.message==='Unknown proof' ? 404 : 503)
    }
  }
}

export async function local(store, dir) {
  const s = await lstat(dir)
  need(s.isDirectory() && await realpath(dir) === dir && s.uid === process.getuid() &&
    !(s.mode & 0o077) && !dir.startsWith(store.dir+'/') && dir !== store.dir,
    'Dedicated private runtime directory required')
  const server = createServer({maxHeaderSize:4096, requestTimeout:10000,
    headersTimeout:5000, keepAliveTimeout:3000},handler(store))
  server.maxConnections = 16
  server.setTimeout(15000, socket=>socket.destroy())
  await new Promise((ok,fail)=>server.once('error',fail).listen(join(dir,'proof.sock'),ok))
  return server
}

async function run([op, dir, quota, record, sha, ...rest]) {
  process.umask(0o077)
  const args = {copy:[1], audit:[0], serve:[1], watch:[2,3]}
  need(Object.hasOwn(args,op) && args[op].includes(rest.length), 'Invalid arguments')
  const floor = await anchor(record,sha)
  const store = await Archive.open(dir,Number(quota))
  let server
  try {
    if (op === 'copy') report(await store.ingest(rest[0],floor))
    // A newer independently followed head can survive reboot, but must contain the floor.
    await floorCheck(store,floor)
    report({archive:await store.audit(store.head), target:store.head,
      current_balance:null,signer:false,writes:false})
    if (op === 'audit' || op === 'copy') return
    const watch = op === 'watch'
    const runtime = watch ? rest[2] : rest[0]
    const stop = new AbortController()
    for (const signal of ['SIGINT','SIGTERM']) process.once(signal,()=>stop.abort())
    if (watch) await follow(store,rest[0],rest[1])
    if (runtime) server = await local(store,runtime)
    while (!stop.signal.aborted) {
      await delay(2000,undefined,{signal:stop.signal}).catch(e=>{ if (e.name!=='AbortError') throw e })
      if (!watch || stop.signal.aborted) continue
      const result = await follow(store,rest[0],rest[1])
      if (result.advanced) report({...result,target:store.head,writes:false})
    }
  } finally {
    if (server) await new Promise(done=>server.close(done))
    await store.close()
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try { await run(process.argv.slice(2)) }
  catch (e) {
    console.error('HOLD · Archive incomplete / Archive incomplète', e.code || e.name)
    process.exitCode=1
  }
}
