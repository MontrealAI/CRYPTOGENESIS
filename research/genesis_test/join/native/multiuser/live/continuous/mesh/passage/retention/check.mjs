// Original h516 proof-only archive. No consensus simulation, signer, listener or live lease.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { tmpdir } from 'node:os'
import { performance } from 'node:perf_hooks'
import { get } from 'node:http'
import { EventEmitter } from 'node:events'
import { gunzipSync } from 'node:zlib'
import { floorCheck, follow, handler, local } from './operator.mjs'
import { Archive, anchor, cid, file } from './archive.mjs'

const [archive, floor, output] = process.argv.slice(2,5).map(p=>resolve(p))
const socket = process.argv[5] === '--socket'
const temp = await mkdtemp(join(tmpdir(),'retention-'))
const source = join(temp,'source'), store = join(temp,'store')
const zipPin = 'a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'
const finalPin = 'dcd46f1189f26c785b153aa0d5ca70e70883863e1653da80ea6b10e292e92d89'
const earlierPin = 'b3f2be927d5c9e4ebf165fb2d307095e876c3803e3f95525ffc4c0279bb380be'
const early = 'bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu'
const receipt = 'bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri'
const quota = 320*1024*1024
const start = performance.now()
let a
try {
  assert.equal(execFileSync('sha256sum',[archive],{encoding:'utf8'}).slice(0,64),zipPin)
  await mkdir(source,{mode:0o700})
  await mkdir(store,{mode:0o700})
  execFileSync('python3',['-I','-m','zipfile','-e',archive,source])
  const end = await anchor(join(source,'target-516.json'),finalPin)
  const before = await anchor(floor,earlierPin)
  const oldBytes = await file(join(source,early)), rawReceipt = await file(join(source,receipt))
  console.log('Pinned inputs',end.root,process.version)
  a = await Archive.open(store,4096)
  await assert.rejects(a.ingest(source,before),/Payload quota/)
  assert.equal(a.head,null)
  await a.close()
  a = await Archive.open(store,quota)
  await assert.rejects(a.ingest(source,before,n=>{if (n===24) throw Error('stop')}),/stop/)
  await assert.rejects(a.get(before.root),/Unknown proof/)
  await a.close()
  a = await Archive.open(store,quota)
  assert.equal(a.head,null)
  const resume = await a.ingest(source,before)
  assert.equal(resume.advanced,515)
  console.log('Recovered after payload limit and interrupted copy',resume)
  assert.deepEqual(await a.ingest(source,before),{advanced:0,added:0})
  await assert.rejects(a.ingest(source,{...before,tip:end.tip}),/Changed head/)
  await assert.rejects(a.ingest(source,end,()=>{throw Error('cut')}),/cut/)
  await a.close()
  a = await Archive.open(store,quota)
  assert.deepEqual(a.head,before)
  await assert.rejects(a.get(end.root),/Unknown proof/)
  assert.deepEqual(await a.get(early),oldBytes)
  // Archived target in the follower's local marker format. No live event or signature.
  const binding = '43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c'
  await writeFile(join(source,'beacon.json'),JSON.stringify({binding,target:end}),{flag:'wx'})
  await assert.rejects(follow(a,source,'0'.repeat(64)),/binding/)
  const advance = await follow(a,source,binding)
  assert.deepEqual(advance,{advanced:1,added:3})
  await assert.rejects(a.ingest(source,before),/Rollback/)
  const importMs = Math.round(performance.now()-start)
  await a.close()
  await rm(source,{recursive:true})
  a = await Archive.open(store,quota)
  const begin = performance.now()
  await floorCheck(a,before)
  await assert.rejects(floorCheck(a,{...before,root:end.root}),/conflict/)
  const audit = await a.audit(end)
  assert.equal(audit.objects,2066)
  assert.equal(audit.bytes,285468728)
  assert.equal(audit.aliases,515)
  const auditMs = Math.round(performance.now()-begin)
  const at = performance.now()
  assert.deepEqual(await a.get(early),oldBytes)
  assert.deepEqual(await a.get(receipt),rawReceipt)
  const lookupMs = +(performance.now()-at).toFixed(2)
  await assert.rejects(a.get(cid(Buffer.from('unlisted'))),/Unknown proof/)
  // Export just the original two-block public graph for the separate native check.
  await mkdir(output,{mode:0o700})
  const run = join(temp,'runtime')
  await mkdir(run,{mode:0o700})
  const service = socket ? await local(a,run) : null
  const route = handler(a)
  const request = path => new Promise((done,fail)=>{
    if (!socket) {
      const response = new EventEmitter()
      let code, gzip
      response.writeHead = (status,h) => { code=status; gzip=h['Content-Encoding']; return response }
      response.end = b => { response.emit('close'); done({code,b,gzip}) }
      route({method:'GET',url:path,headers:{'accept-encoding':'gzip'}},response).catch(fail)
      return
    }
    get({socketPath:join(run,'proof.sock'),path,headers:{'Accept-Encoding':'gzip'},agent:false},res=>{
      const chunks=[]
      res.on('data',b=>chunks.push(b))
      res.once('end',()=>done({code:res.statusCode,b:Buffer.concat(chunks),gzip:res.headers['content-encoding']}))
      res.once('error',fail)
    }).once('error',fail)
  })
  const m = JSON.parse(oldBytes)
  const keys = [end.first,early,m.profile,...m.checkpoints,...m.seals,...m.receipts]
  try {
    for (const k of keys) {
      const r = await request('/ipfs/'+k+'?format=raw')
      assert.equal(r.code,200)
      const data = r.gzip==='gzip' ? gunzipSync(r.b) : r.b
      assert.equal(cid(data),k)
      if (k===receipt) assert.equal(r.gzip,'gzip')
      await writeFile(join(output,k),data,{flag:'wx'})
    }
    const bare = await request('/ipfs/'+receipt)
    assert.equal(bare.gzip,undefined)
    assert.deepEqual(bare.b,rawReceipt)
    for (const path of ['/','/feed','/submit','/ipfs/'+cid(Buffer.from('other'))]) {
      assert.equal((await request(path)).code,404)
    }
    console.log('PASS nine receipt graph objects, gzip and native identity,',socket?'Unix socket':'in-process handler only')
  } finally { if (service) await new Promise(done=>service.close(done)) }
  console.log('After removal of the input copy and offline restart',JSON.stringify(audit))
  console.log('Grant manifest and receipt bytes matched. Incremental import reused 1 of 4 objects.')
  console.log('Scratch measurements',JSON.stringify({importMs,auditMs,lookupMs,
    peakProcessKiB:process.resourceUsage().maxRSS, cpuMicros:process.cpuUsage()}))
  // Check that changes to a committed lookup cannot silently change an old receipt.
  a.db.prepare('UPDATE links SET old=? WHERE h=2').run(cid(Buffer.from('other')))
  await assert.rejects(a.get(early),/Unknown proof/)
  await assert.rejects(a.get(cid(Buffer.from('other'))),/Damaged legacy index/)
  a.db.prepare('UPDATE links SET old=? WHERE h=2').run(early)
  await a.close()
  a = undefined
  const bytes = args=>Number(execFileSync('du',[...args,'-s','--block-size=1',store],{encoding:'utf8'}).split(/\s/)[0])
  console.log('Helia store bytes',JSON.stringify({logical:bytes(['--apparent-size']),allocated:bytes([])}))
  console.log('PASS private offline retention only. No field operator, quorum, active route or browser timing.')
} finally {
  if (a) await a.close()
  await rm(temp,{recursive:true,force:true})
}
