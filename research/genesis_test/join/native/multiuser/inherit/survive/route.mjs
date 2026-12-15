// Local Helia. Import every raw reference explicitly. No peers, remote writes or key material.
import {createHeliaLight} from 'helia/light'
import {FsBlockstore} from 'blockstore-fs'
import {FsDatastore} from 'datastore-fs'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {readFile,mkdir} from 'node:fs/promises'
import {join} from 'node:path'
import http from 'node:http'

import {WebSocketServer} from 'ws'
import {createInterface} from 'node:readline'
const [dir,blocks]=process.argv.slice(2)
await mkdir(dir,{recursive:true,mode:0o700})
const helia=createHeliaLight({blockstore:new FsBlockstore(join(dir,'data')),datastore:new FsDatastore(join(dir,'index'))})
await helia.start()
const pattern=/^bafkrei[a-z2-7]{52}$/
function parse(name){
 if(typeof name!=='string'||!pattern.test(name))throw Error('Invalid raw reference')
 return CID.parse(name)
}
async function verify(cid,raw){
 if(raw.length>1048576||!cid.equals(CID.createV1(0x55,await sha256.digest(raw))))throw Error('Incorrect raw bytes')
 return raw
}
async function read(cid){
 if(!await helia.pins.isPinned(cid))throw Error('Not pinned')
 return verify(cid,Buffer.concat(await Array.fromAsync(helia.blockstore.get(cid,{offline:true}))))
}
// Disposable loopback fixture. Only the parent can publish indexed manifests.
let isolated=false,reads=0,ready=0
const send=x=>console.log(JSON.stringify(x))
const index=new Map(),seen=new Set()
const server=http.createServer(async(req,res)=>{
 try{
  const m=/^\/ipfs\/(bafkrei[a-z2-7]{52})\?format=raw$/.exec(req.url)
  if(isolated||req.method!=='GET'||!m)throw Error()
  const bytes=await read(parse(m[1]))
  reads++
  res.writeHead(200,{'Access-Control-Allow-Origin':'*','Cache-Control':'no-store','Content-Type':'application/vnd.ipld.raw'})
  res.end(bytes)
 }catch{res.writeHead(503);res.end()}
})
const sockets=new WebSocketServer({noServer:true,maxPayload:2097152})
let prefix=''
const counts={}
function fanout(sender,topic,data){
 if(!prefix||!topic.startsWith(prefix))return
 const key=topic.slice(prefix.length)
 if(!['request','intent','round','sealed','partial','cert','notice','lookup'].includes(key))return
 counts[key]=(counts[key]||0)+1
 for(const peer of sockets.clients){
  if(peer!==sender&&peer.topics?.has(topic)&&peer.readyState===1)peer.send(JSON.stringify([topic,data]))
 }
}
server.on('upgrade',(req,socket,head)=>{
 if(isolated||req.url!='/mesh'){socket.destroy();return}
 sockets.handleUpgrade(req,socket,head,ws=>{
  ws.on('error',()=>{})
  ws.on('message',data=>{
   try{
    const req=JSON.parse(data)
    if(isolated)return
    if(Array.isArray(req)){
     const [topic,data]=req
     if(topic==='listen'&&Array.isArray(data)){
      ws.topics=new Set(data)
      ws.send('["ready",{}]')
     }else if(ws.topics&&typeof topic==='string')fanout(ws,topic,data)
     return
    }
    if(index.has(req.id))ws.send(JSON.stringify(index.get(req.id)))
    else if(req.item&&/^[0-9a-f]{64}$/.test(req.id)&&!seen.has(req.id)){
     seen.add(req.id)
     send({submission:req})
     if(prefix&&['intent','request'].includes(req.key))fanout(ws,prefix+req.key,{value:req.item,tag:crypto.randomUUID()})
     ws.send(JSON.stringify({queued:req.id}))
    }
   }catch{ws.close()}
  })
  ready++
  ws.send('{"ready":true}')
 })
})
server.listen(0,'127.0.0.1',()=>send({port:server.address().port}))
for await(const line of createInterface({input:process.stdin})){
 const record=JSON.parse(line)
 if(record.attach){
  prefix=record.attach+'/'
  send({ok:true})
 }else if(record.isolate){
  isolated=true
  for(const ws of sockets.clients)ws.terminate()
  send({isolated,reads,ready,counts})
 }else if(record.stats)send({isolated,reads,ready,counts,submissions:seen.size})
 else{
  if(isolated)throw Error('Unavailable route')
  async function pin(name){
   const cid=parse(name)
   if(!await helia.pins.isPinned(cid)){
    await helia.blockstore.put(cid,await verify(cid,await readFile(join(blocks,name))))
    for await(const _ of helia.pins.add(cid,{depth:0})){}
   }
   return read(cid)
  }
  const doc=JSON.parse(await pin(record.cid))
  if(doc.schema!=='join-native-history-1'||!record.height||
    ![doc.seals,doc.checkpoints,doc.receipts].every(a=>Array.isArray(a)&&a.length===record.height))
    throw Error('Incomplete manifest')
  const refs=new Set([doc.profile,...doc.seals,...doc.checkpoints,...doc.receipts])
  for(const ref of refs)await pin(ref)
  for(const id of ['current',...record.ids,...record.requests])index.set(id,record)
  send({pinned:refs.size+1,height:record.height})
 }
}
for(const ws of sockets.clients)ws.terminate()
server.close()
await helia.stop()
