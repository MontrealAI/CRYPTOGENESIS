// Transport-only test. The fixture is hash-pinned in check_socket.py. The installed
// native acceptance test in check.mjs is separate. Never assert finality from this test.
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { createServer, get } from 'node:http'
import { mkdir, readFile, rm } from 'node:fs/promises'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { Archive, cid } from './archive.mjs'
import { offer, serve } from './mirror.mjs'
import { Meter, Contribution } from './storage.mjs'
import { Subscriber, encode, protocol, publish, start } from './beacon/peer/swarm.mjs'

const [root,receipt,link]=process.argv.slice(2)
const target=JSON.parse(await readFile(join(root,'target.json')))
const {first,chain}=target
const tcp='/ip4/127.0.0.1/tcp/0'
const addr=peer=>peer.node.getMultiaddrs().find(a=>!a.toString().includes('circuit')).toString()
const {privateKey,publicKey:key}=generateKeyPairSync('ed25519')
const trust={first,chain,key,minimum:1,loopback:true,allowed:['127.0.0.1']}
const run=join(root,'run')
const dir=join(root,'blocks')
for (const path of [run,dir]) await mkdir(path,{mode:0o700})
let ticket,relay,provider,server
const directory=createServer((req,res)=>{
  if (req.url!=='/beacon.json' || !ticket) return res.writeHead(404).end()
  res.writeHead(200,{'content-type':'application/json','cache-control':'no-store'}).end(encode(ticket))
})
const store=await Archive.open(dir,32*2**20)
const meter=new Meter(store.db,16*2**20)
const transport={store,contribution:new Contribution(store.db),async serve(k) {
  const data=await store.get(k)
  meter.charge('out',data.length)
  return data
}}
const close=s=>new Promise(resolve=>s.close(resolve))
try {
  await store.ingest(join(root,'source'),target)
  assert.equal((await store.audit(target)).objects,46)
  await rm(join(root,'source'),{recursive:true})
  server=await serve(transport,run)
  const socketPath=join(run,'proof.sock')
  const data=await new Promise((resolve,reject)=>{
    get({socketPath,path:'/ipfs/'+link},res=>{
      const rows=[]
      res.on('data',b=>rows.push(b))
      res.on('end',()=>resolve(Buffer.concat(rows)))
    }).on('error',reject)
  })
  assert.equal(cid(data),link)
  assert.equal(JSON.parse(data).receipts.at(-1),receipt)
  await new Promise((ok,fail)=>directory.once('error',fail).listen(0,'127.0.0.1',ok))
  trust.bootstrap=['http://127.0.0.1:'+directory.address().port]
  relay=await start({listen:[tcp],first,relay:true})
  const hop=addr(relay)
  provider=await start({listen:[tcp,hop+'/p2p-circuit'],first})
  await offer(provider,transport)
  let version=0
  for (const [path,route] of [['direct',addr(provider)],['relay',hop+'/p2p-circuit/p2p/'+provider.node.peerId]]) {
    const issued=Date.now()
    const body={schema:'node-native-routes-1',protocol,first,chain,version:++version,issued,
      expires:issued+300000,routes:[route]}
    ticket={body,signature:sign(null,encode(body),privateKey).toString('base64')}
    const sub=new Subscriber(trust)
    try {
      await sub.refresh()
      await sub.maintain()
      let hint
      for(let i=0;i<30 && !hint;i++) {
        await publish(provider,target,trust).catch(()=>{})
        hint=await sub.next(0,450)
      }
      assert.deepEqual(hint,target)
      transport.delivery=null
      for(const k of [link,receipt]) {
        const result=await sub.get(k)
        assert.equal(result.path,path)
        assert.equal(cid(Buffer.from(result.data,'base64')),k)
      }
      for(let i=0;i<50 && !transport.delivery;i++) await delay(50)
      assert.equal(transport.delivery?.route,path)
      console.log(JSON.stringify({path,link,receipt,archivedHint:hint.height,
        reads:sub.stats[path],bytes:sub.stats.payload,loopback:true,field:false}))
    } finally { await sub.close() }
  }
  assert(meter.usage().outbound>0)
  for(let i=0;i<50 && transport.contribution.summary().relay<2;i++) await delay(50)
  const totals=transport.contribution.summary()
  assert.equal(totals.direct,2)
  assert.equal(totals.relay,2)
  assert.equal(totals.bytes,392670)
  console.log('Completed peer streams only',totals.direct,totals.relay,totals.bytes)
} finally {
  if (server) await close(server)
  if (directory.listening) await close(directory)
  if (provider) await provider.node.stop()
  if (relay) await relay.node.stop()
  await store.close()
}
