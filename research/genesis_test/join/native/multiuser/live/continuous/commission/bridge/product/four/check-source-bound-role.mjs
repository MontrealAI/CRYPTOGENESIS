import assert from 'node:assert/strict'
import {networkInterfaces} from 'node:os'
import {createLibp2p} from 'libp2p'
import {tcp} from '@libp2p/tcp'
import {noise} from '@libp2p/noise'
import {yamux} from '@libp2p/yamux'
import {identify} from '@libp2p/identify'
import {setTimeout as sleep} from 'node:timers/promises'
import {sourceBoundTcp,requireSourceAddress,boundDialOptions} from './source-tcp.mjs'
const empty=new Set()
try { for(const entry of Object.values(networkInterfaces()).flat()) empty.add(entry.address) } catch {}
const absent=['10.253.253.254','192.168.254.253','172.16.253.254'].find(a=>!empty.has(a))
assert(absent)
assert.throws(()=>sourceBoundTcp({profile:'private-overlay',source:absent,approvedSource:absent}),/assigned role IPv4/)
assert.throws(()=>sourceBoundTcp({profile:'loopback-review',source:'127.0.0.2',approvedSource:'127.0.0.3'}),/assigned role IPv4/)
assert.throws(()=>requireSourceAddress({profile:'private-overlay',source:'127.0.0.1',approvedSource:'127.0.0.1'}),/assigned role IPv4/)
const nodes=[]
try{
 async function create(transport,listen=[]){
  const n=await createLibp2p({transports:[transport],addresses:{listen},
    connectionEncrypters:[noise()],streamMuxers:[yamux()],services:{identify:identify()}})
  nodes.push(n);return n
 }
 const receiver=await create(tcp(),['/ip4/127.0.0.1/tcp/0'])
 const dest=receiver.getMultiaddrs()[0], observed=[]
 for(const exact of ['127.0.0.2','127.0.0.3']){
   const n=await create(sourceBoundTcp({profile:'loopback-review',source:exact,approvedSource:exact}))
   assert.throws(()=>boundDialOptions(exact,{localAddress:'127.0.0.9'}),/source override refused/)
   // libp2p public dial API strips this unsupported option; receiver must still see fixed factory source.
   await n.dial(dest,{force:true,signal:AbortSignal.timeout(1500),localAddress:'127.0.0.9'})
   let seen
   for(let i=0;i<30&&!seen;i++){
     seen=receiver.getConnections(n.peerId)[0]
     if(!seen)await sleep(20)
   }
   assert(seen);assert.equal(seen.remotePeer.toString(),n.peerId.toString())
   assert.equal(seen.remoteAddr.getComponents()[0].value,exact)
   observed.push(exact)
 }
 console.log(JSON.stringify({result:'PASS',scope:'same configured production TCP factory using loopback-review fixture',
   missingAndMismatchRejectedBeforeSetup:true,transportOverrideRefused:true,publicDialOverrideIgnored:true,remoteObserved:observed},null,2))
}finally{ for(const n of nodes.reverse())await n.stop() }
