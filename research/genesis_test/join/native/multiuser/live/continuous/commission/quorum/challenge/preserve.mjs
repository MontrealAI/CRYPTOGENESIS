// Invoked only by propagate.py after mirror2 installed-byte verification.
// This separate local Helia store receives the keyless follower's public CIDs.
import { pathToFileURL } from 'node:url'
import { join } from 'node:path'
import { createInterface } from 'node:readline'
import { strict as assert } from 'node:assert'
const [app, dir, quota, binding, source] = process.argv.slice(2)
const load = file => import(pathToFileURL(join(app,file)))
const { Archive, cid } = await load('archive.mjs')
const { follow } = await load('operator.mjs')
const store = await Archive.open(dir, Number(quota))
try {
  const input = createInterface({input:process.stdin})
  for await (const line of input) {
    const {target,receipt} = JSON.parse(line)
    if (source) {
      const result = await follow(store, source, binding)
      assert.equal(result.advanced,1)
      assert.equal(result.added,target.height === 1 ? 6 : 4)
      assert.deepEqual(store.head,target)
      console.log(JSON.stringify({height:target.height,bytes:store.bytes}))
    } else {
      // New process. No source path, no observer process or peer required.
      const audit = await store.audit(target)
      const proof = await store.get(receipt)
      assert.equal(cid(proof),receipt)
      console.log(JSON.stringify({audit,tx:JSON.parse(proof)[0].packet.id}))
    }
  }
} finally { await store.close() }
