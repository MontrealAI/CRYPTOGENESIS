// Closed TEST history only. No identity, discovery, provider, remote fetch or upload.
import {join} from 'node:path'
import {mkdir,writeFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
import {Mirror} from './storage.mjs'
import {anchor,file,cid} from './archive.mjs'

const [source,store,scratch,profile,keysPath]=process.argv.slice(2)
const spec=JSON.parse(await file(profile))
const keys=keysPath ? JSON.parse(await file(keysPath)) : [spec.link,spec.receipt]
const target=await anchor(join(source,'target.json'),spec.target_sha256)
const full=target.height===516
assert.equal(keys.length,full?9:2)
const report=x=>console.log(JSON.stringify(x))
const mirror=await Mirror.open({
  dir:store,temp:scratch,pins:join(source,'pins.json'),digest:spec.pins_sha256,
  through:0,disk:512*2**20,traffic:4*2**30,
  fetch:async k=>({bytes:await file(join(source,k)),path:'offline'})
})
try {
  const prior=mirror.store.head
  if(prior) assert.deepEqual(prior,target)
  let reads=0
  const load=mirror.load.bind(mirror)
  mirror.load=async (key,limit)=>{
    const b=await load(key,limit)
    if(++reads%50===0) report({reads})
    return b
  }
  await mirror.boot(target)
  assert.deepEqual(mirror.store.head,target)
  const {height,objects,bytes,aliases}=await mirror.store.audit(target)
  assert.deepEqual([height,objects,bytes,aliases],full?[516,2066,285468728,515]:[11,46,6921852,10])
  assert.equal(mirror.paths.direct+mirror.paths.relay,0)
  const dir=join(scratch,'receipt')
  await mkdir(dir,{mode:0o700})
  for(const key of keys) {
    const b=await mirror.store.get(key)
    assert.equal(cid(b),key)
    await writeFile(join(dir,key),b,{flag:'wx',mode:0o600})
  }
  assert.equal(JSON.parse(await file(join(dir,spec.link))).receipts.at(-1),spec.receipt)
  report({height,objects,bytes,aliases,reopened:!!prior,sourceReads:mirror.paths.offline,
    repaired:mirror.repaired,peerReads:0,root:target.root,receipt:spec.receipt})
} finally {
  await mirror.close()
}
