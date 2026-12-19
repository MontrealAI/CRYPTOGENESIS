// Execute the exact assembled verifier in a new context with no network or DOM.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { runInNewContext } from 'node:vm'
import assert from 'node:assert/strict'
import { performance } from 'node:perf_hooks'
import { join } from 'node:path'

const [page,receiver,trial] = process.argv.slice(2)
const report = JSON.parse(readFileSync(join(trial,'report.json')))
assert.equal(report.matched_transfers,6)
function load(path) {
  const html = readFileSync(path,'utf8')
  for (const tag of ['script','style']) {
    const part = html.split('<'+tag+'>')[1].split('</'+tag+'>')[0]
    const hash = createHash('sha256').update(part).digest('base64')
    assert.ok(html.includes(tag+"-src 'sha256-"+hash+"'"))
  }
  const code = html.split('<script>')[1].split('\n;\n')[0]
  return runInNewContext(code+'\nverifySample', {crypto,TextEncoder,TextDecoder})
}
async function check(verify,file,row) {
  const t0 = performance.now()
  let h = 0
  const result = await verify((n,total) => {assert.equal(n,++h); assert.equal(total,11)},file)
  assert.equal(h,11)
  assert.equal(result.receipts.length,11)
  assert.equal(result.root,row.root)
  assert.equal(result.receipts[6].tx,row.transaction)
  assert.equal(result.receipts[6].receipt,row.receipt)
  console.log(JSON.stringify({input:file ? row.route : 'bundled',ms:Math.round(performance.now()-t0)}))
}
await check(load(page),undefined,report.routes[0])
await assert.rejects(load(receiver)(()=>{}))
for (const row of report.routes) {
  const bytes = readFileSync(join(trial,row.route,'history.json'))
  const verify = load(receiver)
  await check(verify,new Blob([bytes]),row)
  bytes[17] ^= 1
  await assert.rejects(verify(()=>{},new Blob([bytes])))
  await assert.rejects(verify(()=>{},new Blob([bytes.subarray(1)])))
}
console.log('PASS · one bundled check, six fresh imports without bundle, missing or damaged inputs refused')
