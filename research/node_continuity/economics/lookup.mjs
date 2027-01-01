// Offline historical lookup only. Run on the pinned repository's docs/test-y.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {runInNewContext} from 'node:vm'
import {spawnSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'

const file = fileURLToPath(import.meta.url)
const arms = ['request', 'wave', 'rehash', 'snapshot']
const input = process.argv[2]
const mode = process.argv[3]
const source = 'e182f87cda44834c68e74d972fd1a9135703f575'
const code = 'bd104f2def8e4b4683b66e220ceded2b6504244cc802e179f2ea20965d370bf7'
const pins = '3438ea3eb277ac7abd6be87d4c2ca98097a78ec3045d8affcb505d40d765eb5d'
const names = ['genesis.json', ...Array.from({length: 15}, (_, i) =>
  ['block-' + (i + 1), 'witness-' + (i + 1)]).flat()]
const expected = [
  ['352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0', 250],
  ['58ddcb6fb51760d8479ff2a3f1d4da4a0ea10f622fa74e0c48306a6727c360ed', 700],
  ['d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a', 888]
]
const hash = (x, enc) => createHash('sha256').update(x).digest(enc)
const hex = x => hash(x, 'hex')

function bind (records) {
  assert.equal(records.size, names.length)
  // Fixed name order, fixed 32-byte contribution per member.
  const digest = hex(Buffer.concat(names.map(n => hash(records.get(n)))))
  assert.equal(digest, pins, 'different media')
  return digest
}

async function sample () {
  assert(arms.includes(mode))
  const start = process.hrtime.bigint()
  const cpu = process.cpuUsage()
  const script = readFileSync(join(input, 'proof.js'))
  assert.equal(hex(script), code)
  const scope = {atob, btoa, Map, TextDecoder, TextEncoder, Uint8Array}
  runInNewContext(script.toString('utf8'), scope, {filename: 'proof.js'})
  let retained, reads = 0, passes = 0, ledgerBytes = 0
  async function open () {
    const records = new Map(names.map(n => [n, readFileSync(join(input, 'ledger', n))]))
    for (const raw of records.values()) ledgerBytes += raw.length
    reads++
    const key = code + ':' + bind(records)
    if (mode === 'rehash' && retained?.key === key) return retained.receipts
    const result = await scope.verifyHistory(records)
    passes++
    assert.deepEqual([result.height, result.validatorVotes, result.witnessVotes,
      result.ownerSignatures, result.holderSignatures, result.signatures], [15, 45, 30, 14, 1, 180])
    const receipts = expected.map(([id, amount], i) => {
      const height = i + 13
      const raw = records.get('block-' + height).toString('utf8')
      const record = JSON.parse(raw)
      assert.equal(JSON.stringify(record), raw)
      const tx = record.body.transactions[0]
      assert.equal(tx.body.kind, 'transfer')
      assert.equal(record.body.height, height)
      assert.deepEqual([hex(JSON.stringify(tx)), tx.body.payload.amount, tx.body.payload.fee], [id, amount, 9])
      return Object.freeze({height, id, amount, fee: 9})
    })
    retained = Object.freeze({key, receipts: Object.freeze(receipts)})
    return retained.receipts
  }
  const answers = []
  for (let wave = 0; wave < 2; wave++) {
    let rows = mode === 'snapshot' ? retained?.receipts : undefined
    for (let i = 0; i < expected.length; i++) {
      if (!rows || mode === 'request') rows = await open()
      const row = rows.find(r => r.id === expected[i][0])
      assert.equal(row.height, 13 + i)
      answers.push(row)
    }
  }
  const usage = process.cpuUsage(cpu)
  const elapsedUs = Number((process.hrtime.bigint() - start) / 1000n)
  const peakKiB = process.resourceUsage().maxRSS
  const records = new Map(names.map(n => [n, readFileSync(join(input, 'ledger', n))]))
  bind(records)
  records.get('witness-15')[0] ^= 1
  assert.throws(() => bind(records), /different media/)
  assert.deepEqual([reads, passes], {request: [6, 6], wave: [2, 2], rehash: [2, 1], snapshot: [1, 1]}[mode])
  assert.equal(ledgerBytes, reads * 2559240)
  return {mode, reads, passes, ledgerBytes, elapsedUs, userUs: usage.user, systemUs: usage.system,
    peakKiB, answersSHA256: hex(JSON.stringify(answers)), changedMediaRefusedByBinder: true}
}

if (!input) throw Error('usage: node lookup.mjs /path/to/docs/test-y')
if (mode) {
  console.log(JSON.stringify(await sample()))
} else {
  const samples = []
  for (let round = 0; round < 3; round++) {
    for (const arm of arms.slice(round).concat(arms.slice(0, round))) {
      const child = spawnSync(process.execPath, [file, input, arm], {encoding: 'utf8'})
      assert.equal(child.status, 0, child.stderr)
      samples.push(JSON.parse(child.stdout))
    }
  }
  assert.equal(new Set(samples.map(r => r.answersSHA256)).size, 1)
  console.log(JSON.stringify({source, scriptSHA256: hex(readFileSync(file)), proofSHA256: code,
    orderedRecordDigestSHA256: pins, node: process.version, platform: process.platform, arch: process.arch,
    scope: 'offline fixed TEST-Y H15, 6 lookups per sample, signature and link verification only', samples}, null, 2))
}
