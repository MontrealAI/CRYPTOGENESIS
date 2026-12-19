// Private child. No sockets or peer-controlled paths. Only a fully replayed
// public history can be exported. The supervisor owns consent and metering.
import assert from 'node:assert/strict'
import { join } from 'node:path'
import { createHash } from 'node:crypto'
import { createInterface } from 'node:readline'
import { isDeepStrictEqual } from 'node:util'
import { Mirror } from './storage.mjs'
import { anchor, cid, file } from './archive.mjs'

const [app,store,scratch] = process.argv.slice(2)
const pinsHash = '14865b4b2cede1c78ebdd92f25f1989deca40c42a5896620a3723477ecc9ae3d'
const targetHash = '3b8f4ab458f76516400dfbf232a85a971d5b4d9f1c897da5bfcabcacf2995969'
const proofHash = 'b5bafddc1812515c82c1ea62560b8e3aed0c840b972b57a89437dd860ae6e391'
const tx = '6585849f8ef5a27764a94d09bb02a68ee16b5164d1ce6f75f4bd9fd3a2814f41'
const receipt = 'bafkreiayg4wdojqxgvqymdidzb3mb6gg3yoetun7asas5nu67gxy3zduue'
const link = 'bafkreifeszsg22x2rdrweiw62xgrxpnr7c35z7ynkvs6447gdehzlqso7y'
const sha = b => createHash('sha256').update(b).digest('hex')
const pinsPath = join(app,'pins.json')
const pinsBytes = await file(pinsPath)
assert.equal(sha(pinsBytes),pinsHash)
const pins = JSON.parse(pinsBytes)
const target = await anchor(join(app,'target.json'),targetHash)
let reads = 0
const mirror = await Mirror.open({
  dir:store,temp:scratch,pins:pinsPath,digest:pinsHash,through:0,
  disk:16*2**20,traffic:256*2**20,
  fetch:async key=>{
    // A fixed local input only. No network fallback. Unverified staged
    // objects remain invisible until the native child commits the head.
    const bytes = await file(join(app,'staging',key))
    assert.equal(cid(bytes),key)
    reads++
    return {bytes,path:'offline'}
  }
})
async function read(key) {
  const bytes = await mirror.store.get(key)
  assert.equal(cid(bytes),key)
  return JSON.parse(bytes)
}
async function reconstruct(payments) {
  assert.ok(mirror.available && isDeepStrictEqual(mirror.store.head,target))
  const first = await read(target.first)
  const profile = await read(first.profile)
  let key = target.root
  const rows = []
  for (let h=11;h>=1;h--) {
    const chunk = await read(key)
    assert.equal(chunk.height,h)
    assert.equal(chunk.profile,first.profile)
    const receipts=await read(chunk.receipts)
    if (payments && [5,6,7,8,9,11].includes(h)) {
      const {packet}=receipts[0]
      const block=packet.blocks[0]
      const transaction=block.transactions[0]
      const {kind,payload}=transaction.body
      assert.deepEqual([block.height,kind,payload.to,payload.amount,payload.fee],[h,'transfer','bob',h,9])
      assert.equal(sha(Buffer.from(JSON.stringify(transaction))),packet.id)
      payments.unshift({block:h,tx:packet.id,cid:chunk.receipts,amount:payload.amount,fee:payload.fee})
    }
    rows.unshift({checkpoints:await read(chunk.checkpoints),
      receipts,seals:await read(chunk.seals)})
    key=chunk.previous
  }
  assert.equal(key,null)
  const bytes=Buffer.from(JSON.stringify({pins,profile,rows,target}))
  assert.equal(bytes.length,7246153)
  assert.equal(sha(bytes),proofHash)
  return bytes
}
try {
  if (mirror.store.head) assert.deepEqual(mirror.store.head,target)
  await mirror.boot(target)
  const {height,objects,bytes,aliases} = await mirror.store.audit(target)
  assert.deepEqual([height,objects,bytes,aliases],[11,46,7249097,10])
  const manifest = await read(link)
  assert.equal(manifest.receipts.length,7)
  assert.equal(manifest.receipts.at(-1),receipt)
  assert.deepEqual((await read(receipt)).map(p=>p.packet.id),[tx])
  const payments=[]
  await reconstruct(payments)
  console.log(JSON.stringify({payments,height,objects,bytes,reads,tx,receipt,root:target.root}))
  for await (const line of createInterface({input:process.stdin,terminal:false})) {
    if (line==='quit') break
    assert.equal(line,'read')
    const data=await reconstruct()
    process.stdout.write(data)
  }
} finally {
  await mirror.close()
}
