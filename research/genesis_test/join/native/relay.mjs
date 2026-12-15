// Loopback qualification aid only. No native runtime, ledger or transaction route.
import {createHeliaLight} from 'helia/light'
import {FsBlockstore} from 'blockstore-fs'
import {FsDatastore} from 'datastore-fs'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {WebSocketServer} from 'ws'
import http from 'node:http'
import fs from 'node:fs/promises'
const [directory,port]=process.argv.slice(2)
await fs.mkdir(directory,{recursive:true})
const node=await createHeliaLight({blockstore:new FsBlockstore(directory+'/blocks'),datastore:new FsDatastore(directory+'/meta')}).start()
const verify=async (cid,bytes)=>{if(!CID.createV1(85,await sha256.digest(bytes)).equals(cid))throw Error('CID mismatch')}
const server=http.createServer(async(req,res)=>{
 res.setHeader('Access-Control-Allow-Origin','*')
 res.setHeader('Cache-Control','no-store')
 res.setHeader('Access-Control-Allow-Methods','PUT,GET,OPTIONS')
 res.setHeader('Access-Control-Allow-Headers','content-type')
 try{
   if(req.method==='OPTIONS')return res.end()
   const cid=CID.parse(/^\/ipfs\/(bafkrei[a-z2-7]{52})\?format=raw$/.exec(req.url)[1])
   if(req.method==='PUT'){
     const data=[]
     let n=0
     for await(const block of req){
       if((n+=block.length)>1048576)throw Error('size')
       data.push(block)
     }
     const value=Buffer.concat(data)
     await verify(cid,value)
     if(!await node.pins.isPinned(cid)){
       await node.blockstore.put(cid,value)
       for await(const _ of node.pins.add(cid)){}
     }
     if(!await node.pins.isPinned(cid))throw Error('pin')
     console.log('pinned',String(cid),n)
     return res.end()
   }
   if(req.method!=='GET'||!await node.pins.isPinned(cid))throw Error('unavailable')
   const chunks=[]
   for await(const block of node.blockstore.get(cid))chunks.push(block)
   const bytes=Buffer.concat(chunks)
   await verify(cid,bytes)
   console.log('read',String(cid),bytes.length)
   res.setHeader('Content-Type','application/vnd.ipld.raw')
   res.end(bytes)
 }catch{res.writeHead(404).end()}
})
const wss=new WebSocketServer({server,path:'/mesh',maxPayload:2097152,perMessageDeflate:false})
wss.on('connection',s=>{
 s.on('error',()=>s.terminate())
 s.on('message',(buf,binary)=>{
   if(binary)return
   try{
     const [topic,body]=JSON.parse(buf)
     if(topic==='listen'&&!s.subs&&Array.isArray(body)&&body.length<=12){
       s.subs=new Set(body)
       s.send('["ready",true]')
     }else if(s.subs){
       for(const p of wss.clients)if(p!==s&&p.subs?.has(topic)&&p.readyState===1&&p.bufferedAmount<8388608)p.send(buf,{binary:false})
     }
   }catch{s.close()}
 })
})
server.listen(Number(port),'127.0.0.1',()=>console.log('ready'))
process.on('SIGTERM',async()=>{
 for(const p of wss.clients)p.terminate()
 server.close();await node.stop();process.exit(0)
})
