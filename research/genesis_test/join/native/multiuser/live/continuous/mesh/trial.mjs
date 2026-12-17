import assert from 'node:assert/strict'
import { generateKeyPairSync, sign, createHash } from 'node:crypto'
import { readFile, mkdir, stat } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import { multiaddr } from '@multiformats/multiaddr'
import { start, serve, read, protocol, replay } from './peer.mjs'
import { sync, reader, bytes, select } from './sync.mjs'

const [source, work] = process.argv.slice(2)
const anchor = JSON.parse(await readFile(source + '/anchor.json'))
const { pins, root, events } = anchor
const first = pins.cid
const height = events.length
const { privateKey, publicKey: key } = generateKeyPairSync('ed25519')
const trust = { pins, key, minimum: 1 }
const nodes = []
const tcp = '/ip4/127.0.0.1/tcp/0'
async function create(opts) { const p = await start(opts); nodes.push(p); return p }
const address = p => p.node.getMultiaddrs().find(a => !a.toString().includes('circuit')).toString()
const until = async (f, label) => {
  for (let i=0; i<150; i++) { if (f()) return; await delay(100) }
  throw Error('Timeout ' + label)
}
const envelope = body => ({ body, signature: sign(null, bytes(body), privateKey).toString('base64') })
async function receipt(server, h) {
  const { spawn } = await import('node:child_process')
  const proc = spawn('python', ['browser.py', server.address().port, h, h === 11 ? 'fr' : 'en'],
    { stdio: ['pipe','pipe','inherit'], timeout: 210000 })
  proc.stdin.end(bytes(anchor))
  let output = ''
  proc.stdout.on('data', data => { output += data })
  const code = await new Promise((ok,fail) => { proc.on('error',fail); proc.on('close',ok) })
  assert.equal(code, 0)
  return  JSON.parse(output)
}
const report = { first, height, root, runtime: process.version, trials: [] }
await mkdir(work, { mode: 0o700 })
try {
  const original = await create({ listen: [tcp], first })
  const dead = address(original)
  await original.node.stop()
  const relay = await create({ listen: [tcp], relay: true, first })
  const hop = address(relay)
  const provider = await create({ listen: [tcp, hop + '/p2p-circuit'], first })
  const direct = address(provider)
  const circuit = hop + '/p2p-circuit/p2p/' + provider.node.peerId
  const { announce, report: verified } = await serve(provider, source, pins, root)
  report.changes = verified.changes
  report.profile_pin = verified.profile_pin
  report.wallet197 = verified.legacy
  assert.equal(verified.legacy, height === 13 ? 'refused v4' : 'profile recognized')
  assert.equal(Object.values(verified.accounts).reduce((n,a) => n + a[0], 0), 10000)
  if (height === 96) assert.deepEqual(verified.changes.map(c => [c.authorized, c.first_vote]), [[43,80],[79,null]])
  const issued = Date.now()
  const base = { schema: 'sovereign-test-routes-1', protocol, chain: pins.chain, first, serial: 2,
    height, root, issued, expires: issued+900000, https: [], routes: [dead, direct] }
  for (const mode of height === 13 ? ['direct','relay'] : ['relay']) {
    const dir = work + '/' + mode
    const body = { ...base, routes: [dead, mode === 'direct' ? direct : circuit] }
    const ticket = envelope(body)
    const initial = performance.now()
    const onPeer = async p => {
      // Connect for hints. Only proof streams count in transport totals.
      await p.node.dial(multiaddr(mode === 'direct' ? direct : hop), { signal: AbortSignal.timeout(3500) })
      await until(() => provider.node.services.pubsub.getSubscribers(provider.topic).length &&
        p.node.services.pubsub.getSubscribers(p.topic).length, 'subscribe')
      await delay(1400)
      await announce()
      await until(() => p.hints.get(root) === height, 'GossipSub')
    }
    if (mode === 'direct') {
      await assert.rejects(sync(dir, trust, [ticket], { interruptAfter: 7 }), /Planned interruption/)
      await assert.rejects(stat(dir+'/head'), { code: 'ENOENT' })
      await assert.rejects(select(dir, trust, [envelope({ ...body, serial: 1 })]), /Rollback/)
      await assert.rejects(select(dir, trust, [envelope({ ...body, routes: [circuit] })]), /conflict/)
    }
    const { native, metrics, marker } = await sync(dir, trust, mode === 'direct' ? [] : [ticket], { onPeer })
    assert.deepEqual(native, verified)
    assert.equal(metrics[mode] + metrics.reused, 3*height + 2)
    assert.equal(metrics.reused, mode === 'direct' ? 7 : 0)
    assert.ok(metrics.failures > 0)
    let disk_bytes = 0
    for (const name of native.objects) disk_bytes += (await stat(dir + '/' + name)).size
    const row = { mode, gossip: true, disk_bytes, ...marker, ...metrics, sync_ms: Math.round(performance.now()-initial) }
    report.trials.push(row)
    if (height === 13) {
      assert.equal(native.fees, 89)
      const server = await reader(dir, native)
      try {
        row.browser = await receipt(server, mode === 'direct' ? 11 : 13)
      } finally { server.close() }
    }
    console.error('checked', mode, metrics)
  }
  // Stop every original provider, transport and relay before reopening the disk.
  for (const p of nodes.reverse()) await p.node.stop()
  nodes.length = 0
  const dir = work + '/relay'
  const restored = await replay(dir, pins, root)
  assert.deepEqual(restored, verified)
  const cold = await reader(dir, restored)
  try {
    if (height === 13) report.cold_browser = await receipt(cold, 12)
    report.cold = []
    for (const h of height === 13 ? [1,11,12,13] : [1,41,43,79,80,96]) {
      const e = events[h-1]
      const response = await fetch('http://127.0.0.1:' + cold.address().port + '/ipfs/' + e.receipt)
      assert.equal(response.status, 200)
      const buf = Buffer.from(await response.arrayBuffer())
      assert.deepEqual(buf, await read(dir, e.receipt))
      assert.equal(createHash('sha256').update(bytes(JSON.parse(buf)[0])).digest('hex'), e.settlement)
      report.cold.push({ height:h, tx:e.tx, receipt:e.receipt, settlement:e.settlement })
    }
  } finally { cold.close() }
  report.last = restored.last
  report.fees = restored.fees
  report.accounts = restored.accounts
  report.max_rss_kib_node = process.resourceUsage().maxRSS
  console.log(JSON.stringify(report, null, 2))
} finally {
  for (const p of nodes) await p.node.stop()
}
