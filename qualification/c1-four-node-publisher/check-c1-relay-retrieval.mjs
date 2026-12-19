// Review lab only: actual C1 stream/Helia code with an explicitly disposable fixture root.
// No public socket, network service, private receipt, external endpoint, or validator.
import assert from 'node:assert/strict'
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises'
import { join } from 'node:path'
import { createLibp2p } from 'libp2p'
import { tcp } from '@libp2p/tcp'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { identify } from '@libp2p/identify'
import { generateKeyPair } from '@libp2p/crypto/keys'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { circuitRelayTransport, circuitRelayServer } from '@libp2p/circuit-relay-v2'
import { multiaddr } from '@multiformats/multiaddr'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import { openC1Receiver } from './receiver.mjs'
const dir=await mkdtemp(join(process.cwd(),'disposable-c1-recovery-'))
const evidence={}
const nodes=[], stores=[], targets=[], debit={source:0,mirrorFetch:0,mirrorServe:0,borrowerFetch:0}
const abort=new AbortController()
const config={connectionEncrypters:[noise()],streamMuxers:[yamux()]}
try {
  const objects=new Map()
  const keyOf=async bytes=>CID.createV1(0x55,await sha256.digest(bytes)).toString()
  const fixture=async tag=>{
    const bytes=Buffer.from('NON-CHAIN disposable C1/IPFS fixture: '+tag)
    const k=await keyOf(bytes); objects.set(k,bytes); return k
  }
  const proofs=await Promise.all(Array.from({length:9},(_,i)=>fixture('proof-'+i)))
  const app={'/':[await fixture('app-index')],'/app.bin':await Promise.all(Array.from({length:10},(_,i)=>fixture('app-'+i)))}
  const manifest=Buffer.from(JSON.stringify({app,proofs}))
  const root=await keyOf(manifest)
  objects.set(root,manifest)
  assert.equal(objects.size,21)
  const source=await readFile(new URL('./replica.mjs',import.meta.url),'utf8')
  const pinned=source.match(/^export const root = '([^']+)'$/m)
  assert(pinned)
  assert.notEqual(root,pinned[1])
  // Keep every audited behavior unchanged except the exact test-only trust anchor.
  const simulated=source.replace(pinned[0], "export const root = '"+root+"'")
  const temp=new URL('./'+dir.split('/').pop()+'-fixture-replica.mjs',import.meta.url)
  let fixtureModule
  try { await writeFile(temp,simulated,{flag:'wx'}); fixtureModule=await import(temp) }
  finally { await rm(temp,{force:true}) }
  const {openStore,replica}=fixtureModule
  const key=()=>generateKeyPair('Ed25519')
  const id=k=>peerIdFromPrivateKey(k).toString()
  const [sourceKey,mirrorReceiverKey,mirrorBorrowerKey,borrowerKey]=await Promise.all([key(),key(),key(),key()])
  async function relay (from,to) {
    let charge=0
    const node=await createLibp2p({...config,
      addresses:{listen:['/ip4/127.0.0.1/tcp/0']},transports:[tcp()],
      connectionGater:{
        denyInboundRelayReservation: p=>p.toString()!==to,
        denyOutboundRelayedConnection: async(a,b)=>{
          if (a.toString()!==from||b.toString()!==to||charge!==0) return true
          charge++; return false
        }
      },
      services:{identify:identify(),relay:circuitRelayServer({reservations:{
        maxReservations:1,reservationTtl:60000,applyDefaultLimit:true,
        defaultDurationLimit:12000,defaultDataLimit:1048576n}})}
    })
    nodes.push(node)
    const address=node.getMultiaddrs()[0].toString()
    assert.match(address,/^\/ip4\/127\.0\.0\.1\/tcp\/\d+\/p2p\//)
    return {node,address,charge:()=>charge,record:{id:node.peerId.toString(),ip:'127.0.0.1',port:Number(address.split('/')[4])}}
  }
  const a=await relay(id(mirrorBorrowerKey),id(sourceKey))
  const b=await relay(id(borrowerKey),id(mirrorReceiverKey))
  async function store(name){const s=await openStore(join(dir,name));stores.push(s);return s}
  function meter(...names) {
    return (direction,_id,bytes)=>{
      assert.equal(bytes,1048576)
      const bucket=names[direction==='fetch'?0:1]
      assert(bucket)
      if(debit[bucket]===21)return false
      debit[bucket]++
      return true
    }
  }
  async function publish(s,relay,k,readerId){
    const target=await openC1Receiver({
      plan:{profile:'loopback-review',sourceAddress:'127.0.0.1',end:Date.now()+45000,readers:[readerId],relays:[relay.record]},
      privateKey:k,approvedSource:'127.0.0.1',authorized:()=>!abort.signal.aborted,signal:abort.signal,
      attach:(node,admitted,readers)=>s.attach(node,readers,admitted)
    })
    targets.push(target)
    assert.deepEqual(target.routes,[relay.address+'/p2p-circuit/p2p/'+id(k)])
    return target
  }
  async function borrow(r,relay,k,targetPeer){
    const node=await createLibp2p({...config,privateKey:k,addresses:{listen:[]},
      transports:[tcp(),circuitRelayTransport({discoverRelays:0})],
      services:{identify:identify({runOnLimitedConnection:true})}})
    nodes.push(node)
    const addr=relay.address+'/p2p-circuit/p2p/'+targetPeer
    const connection=await node.dial(multiaddr(addr),{force:true,signal:AbortSignal.timeout(4000)})
    assert.equal(connection.remotePeer.toString(),targetPeer)
    assert.equal(connection.remoteAddr.toString(),addr)
    assert.equal(connection.direct,false)
    assert(connection.limits)
    // Static pinned peer in the fixture; no discovery/GossipSub claim from this test.
    await r.sync({node,candidates:()=>[targetPeer]})
    await node.stop()
  }
  const originalStore=await store('source')
  const sourceReplica=replica(originalStore,()=>!abort.signal.aborted,meter(null,'source'))
  await sourceReplica.recover(k=>objects.get(k))
  const original=await publish(sourceReplica,a,sourceKey,id(mirrorBorrowerKey))
  const mirrorStore=await store('mirror')
  await assert.rejects(mirrorStore.get(root))
  const mirror=replica(mirrorStore,()=>!abort.signal.aborted,meter('mirrorFetch','mirrorServe'))
  await borrow(mirror,a,mirrorBorrowerKey,original.peerId)
  assert(mirror.ready()); assert.equal(a.charge(),1)
  // Replacement serves from its retained store after complete source withdrawal.
  await original.stop()
  await a.node.stop()
  await originalStore.stop()
  await rm(join(dir,'source'),{recursive:true,force:true})
  for (const k of objects.keys()) assert.deepEqual(await mirrorStore.get(k),objects.get(k))
  const replacement=await publish(mirror,b,mirrorReceiverKey,id(borrowerKey))
  const borrowerStore=await store('borrower')
  await assert.rejects(borrowerStore.get(root))
  const borrower=replica(borrowerStore,()=>!abort.signal.aborted,meter('borrowerFetch',null))
  await borrow(borrower,b,borrowerKey,replacement.peerId)
  assert(borrower.ready()); assert.equal(b.charge(),1)
  for (const k of objects.keys()) assert.deepEqual(await borrowerStore.get(k),objects.get(k))
  await replacement.stop()
  await b.node.stop()
  await mirrorStore.stop()
  await borrowerStore.stop()
  const reopened=await store('borrower')
  const offline=replica(reopened,()=>!abort.signal.aborted,()=>false)
  await offline.recover()
  for (const k of objects.keys()) assert.deepEqual(await reopened.get(k),objects.get(k))
  assert.deepEqual(debit,{source:21,mirrorFetch:21,mirrorServe:21,borrowerFetch:21})
  console.log(JSON.stringify({scope:'loopback, synthetic data only',root,objects:objects.size,
    relayA:a.charge(),relayB:b.charge(),sourceDeletedBeforeBorrower:true,borrowerInitiallyEmpty:true,
    offlineRestart:true,...debit},null,2))
} finally {
  abort.abort()
  await Promise.allSettled(targets.map(x=>x.stop()))
  await Promise.allSettled(nodes.map(x=>x.stop()))
  await Promise.allSettled(stores.map(x=>x.stop()))
  await rm(dir,{recursive:true,force:true})
}
