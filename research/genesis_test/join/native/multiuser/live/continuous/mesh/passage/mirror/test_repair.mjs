// Two independent stores on one machine. Only archived TEST data and loopback peers.
import assert from 'node:assert/strict'
import { mkdir, rm } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'

const [app,source,root]=process.argv.slice(2)
const use=name=>import(pathToFileURL(join(app,name)))
const {Mirror}=await use('storage.mjs')
const {offer}=await use('mirror.mjs')
const {anchor,cid}=await use('archive.mjs')
const {read,start,exchange}=await use('beacon/peer/swarm.mjs')
const {CID}=await import(createRequire(join(app,'storage.mjs')).resolve('multiformats/cid'))
const prefix=await anchor(join(source,'target-11.json'),'64c825c6072ff26fe2d86df5593889e8bfa6e59bcc3ed32748da669c613e2d88')
const receipt='bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri'
const link='bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu'
const first=prefix.first
const tcp='/ip4/127.0.0.1/tcp/0'
const addr=p=>p.node.getMultiaddrs().find(a=>!a.toString().includes('circuit')).toString()
const a=join(root,'original'),b=join(root,'replica')
const opts={temp:root,pins:join(source,'pins.json'),through:0,
  digest:'43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c',
  disk:32*2**20,traffic:64*2**20}
let original,replica,relay,provider,client
try {
  for (const d of [a,b]) await mkdir(d,{mode:0o700})
  original=await Mirror.open({...opts,dir:a,fetch:async k=>({bytes:await read(source,k),path:'offline'})})
  await original.boot(prefix)
  original.opts.fetch=async()=>{throw Error('Source off')}
  relay=await start({listen:[tcp],first,relay:true})
  provider=await start({listen:[tcp,addr(relay)+'/p2p-circuit'],first})
  await offer(provider,original)
  client=await start({first})
  const direct=addr(provider)
  const via=addr(relay)+'/p2p-circuit/p2p/'+provider.node.peerId
  const fetch=route=>async k=>{
    const {path,data}=await exchange(client,route,k)
    return {path,bytes:data}
  }
  replica=await Mirror.open({...opts,dir:b,fetch:fetch(direct)})
  await replica.boot(prefix)
  assert.equal(replica.paths.direct,46)
  assert.deepEqual(await replica.serve(link),await original.serve(link))
  await client.node.stop()
  client=null
  const id=CID.parse(receipt)
  await replica.blocks.put(id,Buffer.from('damaged'))
  await assert.rejects(replica.serve(receipt))
  replica.opts.fetch=async()=>{throw Error('No provider')}
  await assert.rejects(replica.scrub(),/No provider/)
  assert(!replica.available)
  await assert.rejects(replica.serve(link))
  client=await start({first})
  replica.opts.fetch=fetch(via)
  // Allow the separate relay to finish reserving its circuit.
  for (let i=0;i<10;i++) {
    try {await replica.scrub();break} catch (e) {
      if(i===9)throw e
      assert(!replica.available)
      await delay(200)
    }
  }
  assert.equal(replica.paths.relay,1)
  await replica.blocks.delete(id)
  await assert.rejects(replica.serve(receipt))
  assert(!replica.available)
  await replica.scrub()
  assert.equal(replica.repaired,2)
  assert.equal(replica.paths.relay,2)
  assert.equal(cid(await replica.serve(receipt)),receipt)
  assert.equal(JSON.parse(await replica.serve(link)).receipts.at(-1),receipt)
  console.log(JSON.stringify({loopback:true,field:false,height:replica.store.head.height,
    direct:replica.paths.direct,repairByRelay:replica.paths.relay,withheldDuringDamage:true,receipt}))
} finally {
  await client?.node.stop()
  await provider?.node.stop()
  await relay?.node.stop()
  await replica?.close()
  await original?.close()
  for (const d of [a,b]) await rm(d,{recursive:true,force:true})
}
