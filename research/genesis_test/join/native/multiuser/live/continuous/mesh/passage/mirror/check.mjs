// Offline package acceptance from a public proof directory. No signer, listener or upload.
import assert from 'node:assert/strict'
import { mock } from 'node:test'
import { syncBuiltinESMExports } from 'node:module'
import fsp, { cp, mkdir, rm, mkdtemp } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { CID } from 'multiformats/cid'
import { Mirror } from './storage.mjs'
import { anchor, file, cid } from './archive.mjs'
const [source,pins,digest,record,pin,receipt,alias] = process.argv.slice(2)
const target=await anchor(record,pin)
const work=await mkdtemp(join(tmpdir(),'proof-test-'))
let m
const report = v=>console.log(JSON.stringify(v))
try {
  const dir=join(work,'ipfs')
  await mkdir(dir,{mode:0o700})
  const fetch=async k=>({bytes:await file(join(source,k)),path:'offline'})
  const o={dir,pins,digest,temp:work,through:0,disk:512*2**20,traffic:4*2**30,fetch}
  m=await Mirror.open({...o,disk:2048})
  await assert.rejects(m.boot(target),/Payload quota/)
  assert.equal(m.store.head,null)
  await m.close();m=null
  let calls=0
  m=await Mirror.open({...o,fetch:async k=>{if (++calls===20) throw Error('cut');return fetch(k)}})
  await assert.rejects(m.boot(target),/cut/)
  assert.equal(m.store.head,null)
  const reserved=m.store.bytes
  await assert.rejects(m.serve(target.root,'offline'))
  await m.close();m=null
  const start=performance.now()
  m=await Mirror.open(o)
  await m.boot(target)
  const audit=await m.scrub()
  const grant=await m.serve(receipt,'offline')
  const link=await m.serve(alias,'offline')
  assert.equal(cid(grant),receipt)
  assert.equal(cid(link),alias)
  assert.equal(JSON.parse(link).receipts.at(-1),receipt)
  report({verified:audit,reservedBeforeResume:reserved,newPulls:m.paths.offline,receipt,alias,
    elapsed:Math.round(performance.now()-start),traffic:m.meter.usage(),field:false})
  const used=m.meter.usage()
  const disk=m.store.bytes
  const id=CID.parse(receipt)
  await m.blocks.put(id,Buffer.from('damaged'))
  await assert.rejects(m.serve(receipt,'offline'))
  assert.equal(m.available,false)
  const provider=m.opts.fetch
  m.opts.fetch=async()=>{throw Error('unavailable')}
  await assert.rejects(m.scrub(),/unavailable/)
  assert.equal(m.available,false)
  m.opts.fetch=provider
  await m.scrub()
  assert.equal(m.repaired,1)
  await m.blocks.delete(id)
  await assert.rejects(m.serve(receipt,'offline'))
  assert.equal(m.available,false)
  await m.scrub()
  assert.equal(m.repaired,2)
  assert.deepEqual(await m.serve(receipt,'offline'),grant)
  assert.equal(m.available,true)
  await m.close();m=null
  const restored=join(work,'restored')
  await cp(dir,restored,{recursive:true})
  await rm(dir,{recursive:true})
  m=await Mirror.open({...o,dir:restored,disk,fetch:async()=>{throw Error('Source off')}})
  await m.boot(target)
  assert.equal(m.paths.offline,0)
  assert.deepEqual(await m.serve(receipt,'offline'),grant)
  assert.deepEqual(await m.serve(alias,'offline'),link)
  assert(m.meter.usage().outbound>used.outbound)
  m.meter.cap=m.meter.usage().outbound+m.meter.usage().inbound
  await assert.rejects(m.serve(receipt,'offline'),/Traffic quota/)
  report({restart:target.height,sourceOff:true,backupCopy:true,repaired:2,restored:receipt,trafficRefusal:true})
  await m.close();m=null
  const selected=join(work,'selected')
  await mkdir(selected,{mode:0o700})
  m=await Mirror.open({...o,dir:selected,through:2})
  await m.boot(target)
  assert.equal(m.store.head.height,2)
  assert.deepEqual(await m.serve(alias,'offline'),link)
  await assert.rejects(m.serve(target.root,'offline'),/Unknown proof/)
  await assert.rejects(m.advance(target),/frozen/)
  report({selected:await m.scrub(),noFurtherPublication:true})
  const early=m.store.head
  const size=m.store.bytes
  await m.close();m=null
  m=await Mirror.open({...o,dir:selected,through:2,fetch:async()=>{throw Error('Source off')}})
  await m.boot(target)
  assert.deepEqual(await m.serve(receipt,'offline'),grant)
  assert.equal(m.paths.offline,0)
  await m.close();m=null
  const live=join(work,'progress')
  await mkdir(live,{mode:0o700})
  // A real archived 2 -> 3 transition on the same graph. Exhaust payload
  // space, check availability, then increase the budget and retry.
  let row=target.root
  for (let h=target.height;h>3;h--) row=JSON.parse(await file(join(source,row))).previous
  const next=JSON.parse(await file(join(source,row)))
  const tip=JSON.parse(await file(join(source,next.checkpoints))).statement.block_id
  const edge={...target,height:3,root:row,tip}
  m=await Mirror.open({...o,dir:live,disk:size})
  await m.boot(early)
  await assert.rejects(m.advance(edge),/Payload quota/)
  assert.equal(m.store.head.height,2)
  assert.deepEqual(await m.serve(receipt,'offline'),grant)
  await assert.rejects(m.serve(edge.root,'offline'),/Unknown proof/)
  await m.close();m=null
  m=await Mirror.open({...o,dir:live})
  await m.boot(early)
  // Exercise the OS free-space guard without exhausting the operator's disk.
  const space=mock.method(fsp,'statfs',async()=>({bavail:0,bsize:4096}))
  syncBuiltinESMExports()
  try { await assert.rejects(m.advance(edge),/Disk reserve/) }
  finally { space.mock.restore();syncBuiltinESMExports() }
  assert.deepEqual(await m.serve(receipt,'offline'),grant)
  await m.close();m=null
  m=await Mirror.open({...o,dir:live})
  await m.boot(early)
  await m.advance(edge)
  assert.equal(m.store.head.height,3)
  assert.deepEqual(await m.serve(alias,'offline'),link)
  report({pausedAt:2,zeroFreeSpaceInjected:true,selectedRestart:true,servedWhilePaused:true,archivedExtension:3})
} finally {
  if(m)await m.close()
  await rm(work,{recursive:true,force:true})
}
