// Node compatibility harness. Run ONLY with the independently pinned reader.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { runInThisContext } from 'node:vm'
import { gunzipSync } from 'node:zlib'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { root } from './replica.mjs'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
const read = name => readFileSync(join(process.argv[2],name))
const manifest=readFileSync(join(process.argv[3],root))
const cid=async b=>CID.createV1(0x55,await sha256.digest(b)).toString()
assert.equal(await cid(manifest),root)
const html=read('index.html')
assert.deepEqual([(await cid(html))],JSON.parse(manifest).app['/'])
const [index,size,pin]=JSON.parse(html.toString().split('const spec=')[1].split('\n')[0].replace(/;$/,''))
function verify (b,n,h) {
  assert.equal(b.length,n)
  assert.equal(createHash('sha256').update(b).digest('hex'),h)
  return Uint8Array.from(b)
}
const packed=gunzipSync(verify(read('app.bin'),size,pin))
let pos=0
const files=Object.create(null)
for (const [path,n,h] of index) {
  const ipfs=path.startsWith('/ipfs/')
  files[path]=verify(ipfs?read(path.slice(6)):packed.subarray(pos,pos+n),n,h)
  if (!ipfs) pos+=n
}
assert.equal(pos,packed.length)
const corrupt=process.argv.includes('--corrupt')
if (corrupt) files['/ipfs/'+JSON.parse(manifest).proofs[0]][0]^=1
const blobs=new Map()
let result
const original=globalThis.process
Object.assign(globalThis, { self:globalThis, location:new URL('https://offline.invalid/verify.js'),
  importScripts: (...paths)=>{for (const p of paths) runInThisContext(blobs.get(p))},
  postMessage: m=>{if (!m.progress) result=m},
  Blob:class { constructor(parts) {this.source=Buffer.from(parts[0]).toString()} } })
URL.createObjectURL=b=>{const id='blob:'+Math.random();blobs.set(id,b.source);return id}
URL.revokeObjectURL=id=>blobs.delete(id)
globalThis.process=undefined
try {
  runInThisContext(Buffer.from(files['/verify.js']).toString())
  await self.onmessage({data:files})
} finally { globalThis.process=original }
console.log(result)
if (corrupt) assert.equal(result?.failed,true)
else assert.deepEqual([result.verified.height,result.verified.amount,result.verified.votes],[2,100,3])
