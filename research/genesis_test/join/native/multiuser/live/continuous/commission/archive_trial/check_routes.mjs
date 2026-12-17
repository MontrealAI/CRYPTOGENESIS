import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { observe, retrieve, select } from './retrieve.mjs'

// Selection after signature and private-address validation. Offline tests only.
const t = {bootstrap:['one','two']}
const chosen = {body:{version:3}}
const validate = (_, r) => { if (r === 'bad') throw Error(); return r.body }
const choose = (_, a) => { assert.ok(a.includes(chosen)); return chosen }
const probe = (answers, expected) => {
  const asked = []
  return observe(t, async ([origin], path, max) => {
    assert.equal(path,'/beacon.json')
    assert.equal(max,16384)
    asked.push(origin)
    return answers[origin] || []
  }, choose, validate, expected).then(result => {
    assert.deepEqual(asked,t.bootstrap)
    return result.origins.map(r=>r.status)
  })
}
assert.deepEqual(await probe({one:[chosen]},2),['selected','no-document'])
assert.deepEqual(await probe({two:[chosen]},1),['no-document','selected'])
assert.deepEqual(await probe({one:[chosen],two:[{body:{version:2}}]}),['selected','older'])
assert.deepEqual(await probe({one:['bad'],two:[chosen]}),['invalid','selected'])
await assert.rejects(probe({one:[chosen],two:[chosen]},1))
await assert.rejects(probe({one:['bad'],two:[chosen]},1))
await assert.rejects(probe({one:[chosen]},1))
await assert.rejects(probe({one:[chosen]},3))
await assert.rejects(probe({},2))
const wanted = createHash('sha256').update('mirror').digest('hex')
const direct = '/p2p/mirror'
const relay = '/p2p/relay/p2p-circuit/p2p/mirror'
const routes = ['/p2p/other',relay,direct]
assert.deepEqual(select(routes,wanted,'relay'),[relay])
assert.deepEqual(select(routes,wanted,'direct'),[direct])
assert.throws(()=>select([relay],wanted,'direct'))
assert.throws(()=>select([direct],wanted,'relay'))
assert.throws(()=>select(routes,'a'.repeat(64),'direct'))
assert.throws(()=>select(routes,wanted,'other'))
const keys = JSON.parse(await readFile(new URL('./objects.json',import.meta.url)))
const temp = await mkdtemp(join(tmpdir(),'private-reads-'))
try {
  const stub = async () => ({data:Buffer.alloc(1),path:'relay'})
  await assert.rejects(retrieve(keys,'direct',stub,temp))
  await assert.rejects(retrieve(keys.slice(1),'relay',stub,temp))
  await assert.rejects(retrieve([...keys.slice(1),keys[1]],'relay',stub,temp))
  await assert.rejects(retrieve(keys,'relay',async()=>({data:Buffer.alloc(1048577),path:'relay'}),temp))
  await assert.rejects(retrieve(keys,'relay',async()=>{throw Error('offline')},temp))
} finally { await rm(temp,{recursive:true,force:true}) }
console.log('PASS route selection and refusal controls. No network or physical trial.')
