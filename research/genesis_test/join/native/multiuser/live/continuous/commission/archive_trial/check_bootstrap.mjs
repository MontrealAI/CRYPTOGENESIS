// One loopback machine, two disposable directory listeners and a single local mirror.
// The caller checks the installed distribution, archive pins and each cold native read.
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { mkdir, readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { pathToFileURL } from 'node:url'
import { observe, retrieve } from './retrieve.mjs'

process.umask(0o077)
const [app,source,root,phase] = process.argv.slice(2)
assert.ok(['first','restart'].includes(phase))
const load = name => import(pathToFileURL(join(app,name)))
const { Mirror } = await load('storage.mjs')
const { offer } = await load('mirror.mjs')
const { Subscriber, choose, collect, encode, protocol, publish, start, validate } =
  await load('beacon/peer/swarm.mjs')
const expected = JSON.parse(await readFile(new URL('./mirror2.json',import.meta.url)))
const keys = JSON.parse(await readFile(new URL('./objects.json',import.meta.url)))
const pins = join(root,'pins')
const floor = JSON.parse(await readFile(join(root,'floor')))
const dir = join(root,'ipfs')
let pulls = 0
const mirror = await Mirror.open({dir, pins, digest:expected.pins_sha256, temp:root,
  through:2, disk:64<<20, traffic:256<<20, fetch:async k=>{
    pulls++
    assert.equal(phase,'first')
    return {bytes:await readFile(join(source,k)),path:'offline'}
  }})
const tcp = '/ip4/127.0.0.1/tcp/0'
const addr = p => p.node.getMultiaddrs().find(a=>!a.toString().includes('circuit')).toString()
const {privateKey,publicKey:key} = generateKeyPairSync('ed25519')
const {first,chain} = floor
const trust = {first,chain,key,minimum:1,loopback:true,allowed:['127.0.0.1'],bootstrap:[]}
let relay, provider, ticket, down
const servers = []
const runs = []
try {
  await mirror.boot(floor)
  const head = mirror.store.head
  assert.equal(head.height,2)
  if (phase==='restart') assert.equal(pulls,0)
  // Never let an external read repair itself by fetching from the original source.
  mirror.opts.fetch=async()=>{throw Error('No fetch source')}
  for (const index of [1,2]) {
    const server = createServer((req,res)=>{
      if (down===index || req.url!=='/beacon.json' || !ticket) return res.writeHead(503).end()
      res.writeHead(200,{'content-type':'application/json','cache-control':'no-store'}).end(encode(ticket))
    })
    servers.push(server)
    await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok))
    trust.bootstrap.push('http://127.0.0.1:'+server.address().port)
  }
  relay=await start({listen:[tcp],first,relay:true})
  const hop=addr(relay)
  provider=await start({listen:[tcp,hop+'/p2p-circuit'],first})
  await offer(provider,mirror)
  let version=0
  for (down of [0,1,2]) for (const via of ['direct','relay']) {
    const route=via==='direct'?addr(provider):hop+'/p2p-circuit/p2p/'+provider.node.peerId
    const issued=Date.now()
    const body={schema:'node-native-routes-1',protocol,first,chain,version:++version,
      issued,expires:issued+300000,routes:[route]}
    ticket={body,signature:sign(null,encode(body),privateKey).toString('base64')}
    const {origins}=await observe(trust,collect,choose,validate,down)
    if (!down) assert.deepEqual(origins.map(o=>o.status),['selected','selected'])
    const reader=new Subscriber(trust)
    const before=mirror.contribution.summary()
    try {
      await reader.refresh()
      assert.equal(reader.stats.bootstrapUnavailable,Number(down!==0))
      await reader.maintain()
      let hint
      for(let i=0;i<30 && !hint;i++) {
        await publish(provider,head,trust).catch(()=>{})
        hint=await reader.next(0,450)
      }
      assert.deepEqual(hint,head)
      const folder=phase+'-'+down+'-'+via
      await mkdir(join(root,folder),{mode:0o700})
      const objects=await retrieve(keys,via,async k=>{
        const r=await reader.get(k)
        return {path:r.path,data:Buffer.from(r.data,'base64')}
      },join(root,folder))
      for(let i=0;i<50 && mirror.contribution.summary()[via]<before[via]+9;i++) await delay(50)
      const after=mirror.contribution.summary()
      assert.equal(after[via]-before[via],9)
      assert.equal(after.bytes-before.bytes,1515347)
      assert.equal(reader.stats.payload,1515347)
      runs.push({folder,via,down,objects,origins,observedHint:hint.height})
    } finally { await reader.close() }
  }
  const {direct,relay:relayed,bytes}=mirror.contribution.summary()
  console.log(JSON.stringify({phase,pulls,runs,direct,relayed,bytes,field:false}))
} finally {
  for(const s of servers) if(s.listening) await new Promise(resolve=>s.close(resolve))
  if(provider) await provider.node.stop()
  if(relay) await relay.node.stop()
  await mirror.close()
}
