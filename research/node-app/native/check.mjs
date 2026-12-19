// Runs next to the pinned, isolated u1 reader. Never start a transport.
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { performance } from 'node:perf_hooks'
import { Mirror } from './storage.mjs'
import { anchor, cid, file } from './archive.mjs'

const [work, digest, expected, phase] = process.argv.slice(2)
const cold = phase === 'cold'
assert.ok(cold || phase === 'ingest')
const link = 'bafkreifeszsg22x2rdrweiw62xgrxpnr7c35z7ynkvs6447gdehzlqso7y'
const receipt = 'bafkreiayg4wdojqxgvqymdidzb3mb6gg3yoetun7asas5nu67gxy3zduue'
const tx = '6585849f8ef5a27764a94d09bb02a68ee16b5164d1ce6f75f4bd9fd3a2814f41'
const target = await anchor(join(work, 'target.json'), expected)
const started = performance.now()
let reads = 0
const m = await Mirror.open({
  dir: join(work, 'store'), temp: work, pins: join(work, 'pins.json'),
  digest, through: 0, disk: 64 * 2 ** 20, traffic: 256 * 2 ** 20,
  fetch: async key => {
    reads++
    assert.ok(!cold, 'Cold replay requested staging data')
    return { bytes: await file(join(work, 'staging', key)), path: 'offline' }
  }
})

try {
  assert.deepEqual(m.store.head, cold ? target : null)
  await m.boot(target) // native.py calls reader.advance for each certified block
  assert.ok(m.available)
  assert.deepEqual(m.store.head, target)
  const { height, objects, bytes, aliases } = await m.store.audit(target)
  assert.deepEqual([height, objects, bytes, aliases], [11, 46, 7249097, 10])
  assert.equal(reads, cold ? 0 : 46)
  assert.deepEqual(m.paths, { offline: reads, direct: 0, relay: 0 })
  const manifest = await m.store.get(link)
  const packet = await m.store.get(receipt)
  assert.equal(cid(manifest), link)
  assert.equal(cid(packet), receipt)
  const receipts = JSON.parse(manifest).receipts
  assert.equal(receipts.length, 7)
  assert.equal(receipts.at(-1), receipt)
  assert.deepEqual(JSON.parse(packet).map(p => p.packet.id), [tx])
  await assert.rejects(m.advance(target), /Stale or frozen/)
  const bad = Buffer.from(packet)
  bad[0] ^= 1
  await assert.rejects(m.meter.take(async () => ({ bytes: bad, path: 'offline' }),
    receipt, packet.length), /Peer mismatch/)
  assert.deepEqual(await m.store.get(receipt), packet)
  assert.deepEqual(m.store.head, target)
  if (cold) {
    // The only data path here is the verified, reopened Helia store.
    const read = async key => {
      const b = await m.store.get(key)
      assert.equal(cid(b),key)
      return JSON.parse(b)
    }
    let key = target.root
    const rows = []
    const first = await read(target.first)
    const profile = await read(first.profile)
    for (let h = height; h; h--) {
      const chunk = await read(key)
      assert.equal(chunk.height,h)
      assert.equal(chunk.profile,first.profile)
      rows.unshift({checkpoints:await read(chunk.checkpoints),
                    receipts:await read(chunk.receipts),seals:await read(chunk.seals)})
      key = chunk.previous
    }
    assert.equal(key,null)
    assert.equal(reads,0)
    await writeFile(join(work,'cold.json'),JSON.stringify({profile,rows}),{flag:'wx',mode:0o600})
  }
  console.log(JSON.stringify({
    height, objects, bytes, aliases, reads, link, receipt, tx, root: target.root,
    elapsed_ms: Math.round(performance.now() - started), writes_to_chain: false,
    refused: ['stale advance', 'damaged object'], current_balance: null
  }))
} finally {
  await m.close()
}
