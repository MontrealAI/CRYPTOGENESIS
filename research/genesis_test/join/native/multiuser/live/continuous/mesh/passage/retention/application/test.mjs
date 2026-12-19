import { FsBlockstore } from 'blockstore-fs'
import { CID } from 'multiformats/cid'
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { mkdir, writeFile, readFile } from 'node:fs/promises'
import { join, dirname } from 'node:path'
import { openStore, digest, record } from './preserve.mjs'
import { pack } from './unixfs.mjs'
import { remote, serve, source } from './delivery.mjs'
const [dist,lab]=process.argv.slice(2)
await mkdir(lab,{mode:0o700})
const body=JSON.parse(await readFile(join(dist,'manifest.json')))
const pairs=[1,2,3].map(()=>generateKeyPairSync('ed25519'))
const anchor={start:digest(record(body)),keys:pairs.map(k=>k.publicKey)}
function release(body) {
  return {body,signatures:pairs.slice(0,2).map(k=>sign(null,record(body),k.privateKey).toString('base64'))}
}
const v1=release(body)
let get=source(await readFile(join(dist,'app.car')))
const offline=()=>{throw Error('Unexpected download')}
for (const name of ['a','b','receiver']) await mkdir(join(lab,name))
const a=await openStore(join(lab,'a'),anchor)
await assert.rejects(a.preserve(v1,get),/Help preserve/)
await assert.rejects(a.preserve({...v1,signatures:[v1.signatures[0],v1.signatures[0]]},get,true),/Approvals/)
await assert.rejects(a.preserve(release({...body,compat:'other'}),get,true),/Profile/)
await assert.rejects(a.preserve(v1,()=>Buffer.from('wrong'),true),/Source mismatch/)
const snapshot=await a.preserve(v1,get,true)
const local=await serve(a,snapshot)
await assert.rejects(remote(local.origin)(body.entries[0][2][0]))
await local.close()
const publisher=await serve(a,snapshot,{share:true})
let b=await openStore(join(lab,'b'),anchor)
const replica=await b.preserve(v1,remote(publisher.origin),true)
await b.close()
const rawStore=new FsBlockstore(join(lab,'b','blocks'))
await rawStore.open()
await rawStore.delete(CID.parse(body.entries[0][2][0]))
await rawStore.close()
b=await openStore(join(lab,'b'),anchor)
const repair=await b.preserve(v1,remote(publisher.origin),true)
assert.equal(repair.downloaded,1)
console.log('One missing block repaired')
await publisher.close()
await a.close()
get=null
await b.close()
b=await openStore(join(lab,'b'),anchor)
const cold=await b.preserve(v1,offline,true)
const survivor=await serve(b,cold,{share:true})
const path=join(lab,'receiver')
const tiny=await openStore(path,anchor,1024)
await assert.rejects(tiny.preserve(v1,remote(survivor.origin),true),/limit/)
await tiny.close()
const receiver=await openStore(path,anchor)
const first=await receiver.preserve(v1,remote(survivor.origin),true)
await survivor.close()
await b.close()
for (const [name,data] of first.files) {
  const file=join(lab,'verified',name)
  await mkdir(dirname(file),{recursive:true})
  await writeFile(file,data,{flag:'wx'})
}
const ui=await serve(receiver,first)
console.log('publisher stopped, cold, fresh',replica.downloaded,cold.downloaded,first.downloaded)
await writeFile(join(lab,'url'),ui.url)
if (process.argv.includes('--browser')) {
  const {execFile}=await import('node:child_process')
  const {promisify}=await import('node:util')
  console.log((await promisify(execFile)('python3',['browser.py',ui.url])).stdout)
}
const files=new Map(first.files)
files.set('test/wallet.html',Buffer.concat([files.get('test/wallet.html'),Buffer.from('\n<!-- TEST 2 -->')]))
const next=await pack(files)
const v2=release({...body,previous:anchor.start,version:2,root:next.root,entries:next.entries})
await assert.rejects(receiver.preserve(release({...v2.body,previous:'wrong'}),offline,true),/Continuity/)
await assert.rejects(receiver.preserve(v2,offline,true),/Unexpected download/)
assert.equal(receiver.latest().version,1)
const upgrade=await receiver.preserve(v2,k=>next.blocks.get(k),true)
assert.equal(upgrade.downloaded,1)
await writeFile(join(lab,'successor.html'),upgrade.files.get('test/wallet.html'),{flag:'wx'})
console.log('successor',upgrade.root)
assert.equal((await fetch(ui.url)).status,404)
await ui.close()
await receiver.close()
const reopened=await openStore(path,anchor)
await assert.rejects(reopened.preserve(v1,offline,true),/Continuity/)
assert.equal((await reopened.preserve(v2,offline,true)).downloaded,0)
// Second independent release after publisher shutdown and receiver restart.
// Ephemeral fixture approvals only. Change a different path this time.
files.set('guide/fr.html',Buffer.concat([files.get('guide/fr.html'),Buffer.from('\n<!-- TEST 3 -->')]))
const third=await pack(files)
const v3=release({...body,previous:digest(record(v2.body)),version:3,root:third.root,entries:third.entries})
await assert.rejects(reopened.preserve(release({...v3.body,previous:anchor.start}),offline,true),/Continuity/)
await assert.rejects(reopened.preserve(v3,offline,true),/Unexpected download/)
assert.equal(reopened.latest().version,2)
const result=await reopened.preserve(v3,k=>third.blocks.get(k),true)
assert.equal(result.downloaded,1)
assert.deepEqual(result.files,files)
await reopened.close()
const finalStore=await openStore(path,anchor)
for(const old of [v1,v2]) await assert.rejects(finalStore.preserve(old,offline,true),/Continuity/)
const restored=await finalStore.preserve(v3,offline,true)
assert.equal(restored.downloaded,0)
assert.deepEqual(restored.files,files)
await finalStore.close()
console.log('PASS · two one-chunk successors, cold restart and downgrade refusal',restored.root)
