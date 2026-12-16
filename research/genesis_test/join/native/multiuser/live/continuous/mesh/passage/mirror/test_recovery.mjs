// Exercise the installed archive with isolated transports and the closed h516 graph.
// Only the test directory and peer identities are ephemeral. No validator starts.
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { createServer } from 'node:http'
import { mkdir, writeFile, rm } from 'node:fs/promises'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { pathToFileURL } from 'node:url'

process.umask(0o077)
const [app,source,root]=process.argv.slice(2)
const use=name=>import(pathToFileURL(join(app,name)))
const {Mirror}=await use('storage.mjs')
const {offer}=await use('mirror.mjs')
const {anchor,cid}=await use('archive.mjs')
const {Subscriber,encode,protocol,publish,read,start}=await use('beacon/peer/swarm.mjs')
const prefix=await anchor(join(source,'target-11.json'),'64c825c6072ff26fe2d86df5593889e8bfa6e59bcc3ed32748da669c613e2d88')
const target=await anchor(join(source,'target-516.json'),'dcd46f1189f26c785b153aa0d5ca70e70883863e1653da80ea6b10e292e92d89')
const link='bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu'
const receipt='bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri'
const {first,chain}=target
const tcp='/ip4/127.0.0.1/tcp/0'
const addr=peer=>peer.node.getMultiaddrs().find(a=>!a.toString().includes('circuit')).toString()
const {privateKey,publicKey:key}=generateKeyPairSync('ed25519')
const trust={first,chain,key,minimum:1,loopback:true,allowed:['127.0.0.1']}
let version=0,ticket,relay,sourcePeer,survivor,mirror,sub
const directory=createServer((req,res)=>{
  if (req.url!=='/beacon.json' || !ticket) return res.writeHead(404).end()
  res.writeHead(200,{'content-type':'application/json','cache-control':'no-store'}).end(encode(ticket))
})
async function route(peer,path,head) {
  if(sub)await sub.close()
  const routes=[path==='relay'?addr(relay)+'/p2p-circuit/p2p/'+peer.node.peerId:addr(peer)]
  const issued=Date.now()
  const body={schema:'node-native-routes-1',protocol,first,chain,version:++version,issued,
    expires:issued+1800000,routes}
  ticket={body,signature:sign(null,encode(body),privateKey).toString('base64')}
  sub=new Subscriber(trust)
  await sub.refresh()
  await sub.maintain()
  let hint
  for(let i=0;i<40 && !hint;i++) {
    await publish(peer,head,trust).catch(()=>{})
    hint=await sub.next(0,450)
  }
  assert.deepEqual(hint,head)
  return hint
}
const progress=v=>console.log(JSON.stringify({...v,field:false,loopback:true}))
const dir=join(root,'ipfs')
const opts={dir,temp:root,pins:join(source,'pins.json'),through:0,
  digest:'43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c',
  disk:512*2**20,traffic:4*2**30,fetch:async k=>{
    const {data,path}=await sub.get(k)
    return {bytes:Buffer.from(data,'base64'),path}
  }}
async function recover(peer,path,round){
  await route(peer,path,target)
  const folder=join(root,round)
  await mkdir(folder,{mode:0o700})
  async function copy(k) {
    const r=await sub.get(k)
    const b=Buffer.from(r.data,'base64')
    assert.equal(r.path,path)
    assert.equal(cid(b),k)
    await writeFile(join(folder,k),b,{flag:'wx'})
    return JSON.parse(b)
  }
  const old=await copy(link)
  assert.equal(old.receipts.at(-1),receipt)
  for (const k of [first,old.profile,...old.checkpoints,...old.receipts,...old.seals]) await copy(k)
  assert.equal(sub.stats[path],9)
  progress({round,path,objects:sub.stats[path],bytes:sub.stats.payload,receipt,sourcePeerOff:!sourcePeer})
}
try {
  await mkdir(dir,{mode:0o700})
  await new Promise((ok,fail)=>directory.once('error',fail).listen(0,'127.0.0.1',ok))
  trust.bootstrap=['http://127.0.0.1:'+directory.address().port]
  relay=await start({listen:[tcp],first,relay:true})
  const listen=[tcp,addr(relay)+'/p2p-circuit']
  sourcePeer=await start({listen,first})
  // The test fixture is an isolated public-CID directory. No arbitrary file route.
  await offer(sourcePeer,{serve:k=>read(source,k)})
  mirror=await Mirror.open(opts)
  const startAt=performance.now()
  await route(sourcePeer,'relay',prefix)
  await mirror.boot(prefix)
  assert.equal(mirror.store.head.height,11)
  assert.equal(mirror.paths.relay,46)
  progress({prefix:11,relay:mirror.paths.relay})
  const next=await route(sourcePeer,'direct',target)
  await mirror.advance(next)
  const checked=await mirror.scrub()
  assert.equal(checked.height,516)
  assert.equal(checked.objects,2066)
  assert.equal(checked.bytes,285468728)
  progress({checked,paths:mirror.paths,ms:Math.round(performance.now()-startAt)})
  await sub.close(); sub=null
  await sourcePeer.node.stop(); sourcePeer=null
  survivor=await start({listen,first})
  await offer(survivor,mirror)
  await recover(survivor,'direct','direct')
  await sub.close(); sub=null
  await survivor.node.stop();survivor=null
  await mirror.close();mirror=null
  mirror=await Mirror.open({...opts,fetch:async()=>{throw Error('Source offline')}})
  const restart=performance.now()
  await mirror.boot(target)
  assert.deepEqual(mirror.paths,{relay:0,direct:0,offline:0})
  progress({restartMs:Math.round(performance.now()-restart),sourceReads:0})
  survivor=await start({listen,first})
  await offer(survivor,mirror)
  await recover(survivor,'relay','relay')
} finally {
  await sub?.close()
  await survivor?.node.stop()
  await sourcePeer?.node.stop()
  await relay?.node.stop()
  if (directory.listening) await new Promise(resolve=>directory.close(resolve))
  await mirror?.close()
  await rm(dir,{recursive:true,force:true})
}
