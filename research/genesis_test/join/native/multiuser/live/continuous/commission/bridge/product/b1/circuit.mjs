import {createLibp2p} from 'libp2p'
import {tcp} from '@libp2p/tcp'
import {noise} from '@libp2p/noise'
import {yamux} from '@libp2p/yamux'
import {identify} from '@libp2p/identify'
import {pbStream} from '@libp2p/utils'
import {multiaddr} from '@multiformats/multiaddr'
import {HopMessage as H,StopMessage as S, Status} from './node_modules/@libp2p/circuit-relay-v2/dist/src/pb/index.js'
import {spawn,execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
const id=execFileSync('./nodectl',['init']).toString().trim()
const client=()=>createLibp2p({transports:[tcp()],connectionEncrypters:[noise()],streamMuxers:[yamux()],services:{identify:identify()}})
const [a,b]=await Promise.all([client(),client()])
const child=spawn('./nodectl',['start',id,'39101','39103',String(Math.floor(Date.now()/1000)+28),a.peerId.toString(),b.peerId.toString()],{stdio:['ignore','pipe','inherit']})
const opts={signal:AbortSignal.timeout(14000)}
try{
await new Promise(r=>child.stdout.once('data',r))
const addr=multiaddr('/ip4/127.0.0.1/tcp/39101/p2p/'+id)
const [c,d]=await Promise.all([a.dial(addr,opts),b.dial(addr,opts)])
const hop=async(conn,req)=>{
 const h=pbStream(await conn.newStream('/libp2p/circuit/relay/0.2.0/hop',opts)).pb(H)
 await h.write(req,opts)
 const ans=await h.read(opts)
 console.log(ans.status,ans.limit)
 return [ans,h.unwrap().unwrap()]
}
assert.equal((await hop(d,{type:H.Type.RESERVE}))[0].status,Status.OK)
await b.handle('/libp2p/circuit/relay/0.2.0/stop',async stream=>{
 const s=pbStream(stream).pb(S)
 const req=await s.read(opts)
 assert.deepEqual([...req.peer.id],[...a.peerId.toMultihash().bytes])
 await s.write({type:S.Type.STATUS,status:Status.OK},opts)
 const t=s.unwrap().unwrap()
 t.addEventListener('message',e=>t.send(e.data))
})
for(let i=0;i<3;i++){
 const [ans,x]=await hop(c,{type:H.Type.CONNECT,peer:{id:b.peerId.toMultihash().bytes,addrs:[]}})
 if(i===2){assert.equal(ans.status,Status.PERMISSION_DENIED);break}
 assert.equal(ans.status,Status.OK)
 const got=new Promise(r=>x.addEventListener('message',e=>r(Buffer.from(e.data.subarray())),{once:true}))
 const payload=Buffer.alloc(8192,42)
 x.send(payload)
 assert.deepEqual(await got,payload)
 console.log('echo OK')
 await x.close(opts)
}
console.log('PASS')
}finally{child.kill();await Promise.all([a.stop(),b.stop()])}
