// Engineering exercise only. Run inside a disposable copy of the TEST mesh.
import assert from 'node:assert/strict'
import { createHash, generateKeyPairSync, sign } from 'node:crypto'
import { createServer } from 'node:http'
import { readFile, writeFile } from 'node:fs/promises'
import { createInterface } from 'node:readline'
import { generateKeyPair } from '@libp2p/crypto/keys'
import { lpStream } from '@libp2p/utils'
import { multiaddr } from '@multiformats/multiaddr'
import { Subscriber, choose, encode, protocol, publish, start } from './beacon/peer/swarm.mjs'

const [port] = process.argv.slice(2)
assert.match(port, /^[1-9][0-9]{3,4}$/)
const targetBytes = await readFile('target.json')
const sha = b => createHash('sha256').update(b).digest('hex')
assert.equal(sha(targetBytes), '3b8f4ab458f76516400dfbf232a85a971d5b4d9f1c897da5bfcabcacf2995969')
const target = JSON.parse(targetBytes)
const { chain, first } = target
const tx = '6585849f8ef5a27764a94d09bb02a68ee16b5164d1ce6f75f4bd9fd3a2814f41'
const digest = 'b5bafddc1812515c82c1ea62560b8e3aed0c840b972b57a89437dd860ae6e391'
const receipt = '/sovereign/test/desktop-receipt/1.0.0'
const size = 7246153, chunk = 65536, host = '127.0.0.1'
const base = 'http://' + host + ':' + port
const tcp = '/ip4/127.0.0.1/tcp/0'
const addr = p => p.node.getMultiaddrs().find(a => !a.toString().includes('circuit')).toString()
const digestAck = (nonce, bytes) => sha(Buffer.concat([Buffer.from(nonce),bytes]))
const id = peer => sha(peer.node.peerId.toString())
const opts = () => ({signal:AbortSignal.timeout(30000),runOnLimitedConnection:true})
const read = async (io, deadline) => Buffer.from((await io.read(deadline)).subarray())
const { privateKey, publicKey:key } = generateKeyPairSync('ed25519')
const transportKey = await generateKeyPair('Ed25519')
const trust = { first, chain, key, minimum:1, loopback:true, allowed:[host] }
let ticket
const directory = createServer((req,res) => {
  if (!ticket || req.method!=='GET' || req.url!=='/beacon.json') return res.writeHead(404).end()
  res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'}).end(encode(ticket))
})

async function bridge(stream, connection, receiver) {
  try {
    assert.equal(connection.remotePeer.toString(),receiver)
    const deadline=opts()
    const io=lpStream(stream,{maxDataLength:64,maxBufferSize:512})
    assert.equal((await read(io,deadline)).toString(),tx)
    const settings={signal:deadline.signal,redirect:'error',credentials:'omit',cache:'no-store'}
    const response=await fetch(base+'/proof/'+tx,settings).catch(()=>null)
    if (!response) {
      await io.write(Buffer.from('unavailable'),deadline)
      return await stream.close(deadline)
    }
    assert.equal(response.status,200)
    assert.equal(response.headers.get('content-length'),String(size))
    const nonce=response.headers.get('x-proof-challenge')
    assert.match(nonce,/^[0-9a-f]{48}$/)
    const bytes=Buffer.from(await response.arrayBuffer())
    assert.equal(sha(bytes),digest)
    await io.write(Buffer.from(nonce),deadline)
    for(let i=0;i<size;i+=chunk) await io.write(bytes.subarray(i,i+chunk),deadline)
    const proof=await read(io,deadline)
    assert.equal(proof.toString(),digestAck(nonce,bytes))
    const ack=await fetch(base+'/received',{...settings,method:'POST',body:proof})
    assert.equal(ack.status,204)
    await io.write(Buffer.from('ack'),deadline)
    await stream.close(deadline)
  } catch(e) { stream.abort(e) }
}

async function transfer(sub, stopped=false) {
  sub.active()
  const deadline=opts()
  const node=sub.peer.node
  assert.equal(sub.routes.length,1)
  const conn=await node.dial(multiaddr(sub.routes[0]),deadline)
  const observed=conn.remoteAddr.toString()
  assert.equal(observed,sub.routes[0])
  const path=observed.includes('/p2p-circuit/')?'relay':'direct'
  const stream=await conn.newStream(receipt,deadline)
  try {
    const io=lpStream(stream,{maxDataLength:chunk,maxBufferSize:size+1024})
    await io.write(Buffer.from(tx),deadline)
    const nonce=(await read(io,deadline)).toString()
    if (stopped) {
      assert.equal(nonce,'unavailable')
      await stream.close(deadline)
      return
    }
    assert.match(nonce,/^[0-9a-f]{48}$/)
    const bytes=Buffer.alloc(size)
    for(let i=0;i<size;i+=chunk) {
      const part=await read(io,deadline)
      assert.equal(part.length,Math.min(chunk,size-i))
      part.copy(bytes,i)
    }
    assert.equal(sha(bytes),digest)
    sub.active()
    await io.write(Buffer.from(digestAck(nonce,bytes)),deadline)
    assert.equal((await read(io,deadline)).toString(),'ack')
    await stream.close(deadline)
    return { path,bytes,via:path==='relay'?sha(observed.split('/p2p-circuit/')[0].split('/').at(-1)):null }
  } catch(e) { stream.abort(e); throw e }
}

const input=createInterface({input:process.stdin,terminal:false})[Symbol.asyncIterator]()
let prior,previousHop,mirror
try {
  await new Promise((ok,fail)=>directory.once('error',fail).listen(0,host,ok))
  trust.bootstrap=['http://'+host+':'+directory.address().port]
  const empty=new Subscriber(trust)
  await assert.rejects(empty.refresh(),/No current signed routes/)
  await empty.close()
  let version=0
  for(const label of ['direct','relay-a','relay-b']) {
    let hop,provider,sub
    try {
      const begin=performance.now()
      if (label!=='direct') {
        hop=await start({listen:[tcp],relay:true,first})
        assert.notEqual(id(hop),previousHop)
        previousHop=id(hop)
      }
      const listen=hop?[tcp,addr(hop)+'/p2p-circuit']:[tcp]
      provider=await start({listen,first,privateKey:transportKey})
      mirror??=id(provider)
      assert.equal(id(provider),mirror)
      const route=hop?addr(hop)+'/p2p-circuit/p2p/'+provider.node.peerId:addr(provider)
      const issued=Date.now()
      const body={schema:'node-native-routes-1',protocol,first,chain,version:++version,
        issued,expires:issued+180000,routes:[route]}
      ticket={body,signature:sign(null,encode(body),privateKey).toString('base64')}
      assert.throws(()=>choose(trust,[{...ticket,body:{...body,version:99}}]),/No current signed routes/)
      if(prior) assert.throws(()=>choose(trust,[prior],ticket),/rollback or conflict/)
      prior=ticket
      sub=new Subscriber(trust)
      await sub.maintain()
      const receiver=sub.peer.node.peerId.toString()
      await provider.node.handle(receipt,(s,c)=>bridge(s,c,receiver),{
        maxInboundStreams:1,runOnLimitedConnection:true
      })
      let hint
      for(let i=0;i<30&&!hint;i++){
        await publish(provider,target,trust).catch(()=>{})
        hint=await sub.next(0,450)
      }
      assert.deepEqual(hint,target)
      const connected=performance.now()
      const {path,bytes,via}=await transfer(sub)
      assert.equal(path,hop?'relay':'direct')
      assert.equal(via,hop?id(hop):null)
      const transferMs=Math.round(performance.now()-connected)
      await writeFile(label+'.json',bytes,{flag:'wx',mode:0o600})
      console.log(JSON.stringify({label,path,via,mirror,version,gossipHeight:hint.height,
        connectAndGossipMs:Math.round(connected-begin),transferMs,bytes:bytes.length,sha256:digest}))
      if(label==='relay-b') {
        assert.equal((await input.next()).value,'stopped')
        await transfer(sub,true)
        console.log(JSON.stringify({unavailableAfterStop:true}))
      }
    } finally {
      ticket=null
      await sub?.close()
      await provider?.node.stop()
      await hop?.node.stop()
    }
  }
} finally {
  process.stdin.destroy()
  directory.closeAllConnections()
  directory.close()
}
