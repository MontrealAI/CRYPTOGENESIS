// Operator utility. No consensus runtime, signing, ledger or transaction API.
import { createHeliaLight } from "helia/light"
import { FsBlockstore } from "blockstore-fs"
import { FsDatastore } from "datastore-fs"
import { CarWriter,CarReader } from "@ipld/car"
import { sha256 } from "multiformats/hashes/sha2"
import { CID } from "multiformats/cid"
import { WebSocketServer } from "ws"
import http from "node:http"
import fs from "node:fs/promises"
import path from "node:path"
const [mode,dir,arg,extra]=process.argv.slice(2)
const raw=async data=>CID.createV1(85,await sha256.digest(data))
const canonical=x=>Array.isArray(x)?"["+x.map(canonical).join(",")+"]":
 x&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}":JSON.stringify(x)
async function build(){
 const read=f=>fs.readFile(f,"utf8")
 return (await read("page.html")).replace("/*RULES*/",()=>globalThis.rules).replace("/*CLIENT*/",()=>globalThis.client)
}
globalThis.rules=await fs.readFile("rules.js","utf8")
globalThis.client=await fs.readFile("client.js","utf8")
const app=await build()
if(mode==="build"){
 await fs.mkdir(dir,{recursive:true})
 await fs.writeFile(path.join(dir,"index.html"),app)
 await fs.writeFile(path.join(dir,"Join-in-Browser.html"),(await fs.readFile("studio.html","utf8")).replace("APP_B64",Buffer.from(app).toString("base64")))
 console.log(String(await raw(Buffer.from(app))))
}else if(mode==="pack"){
 const {g,data}=JSON.parse(await fs.readFile(arg))
 const list=[...data,g].map(x=>Buffer.from(canonical(x)))
 list.push(Buffer.from(app))
 const ids=await Promise.all(list.map(raw))
 if(data[0].history!==String(ids[1])||data[0].receipts!==String(ids[2]))throw Error("bundle")
 const {writer,out}=CarWriter.create(ids)
 const chunks=[]
 const sink=(async()=>{for await(const chunk of out)chunks.push(chunk)})()
 for(let i=0;i<ids.length;i++)await writer.put({cid:ids[i],bytes:list[i]})
 await writer.close();await sink
 const base=path.join(dir,"h"+data[0].h)
 const manifest=Object.fromEntries(["checkpoint","history","receipts","genesis","app"].map((k,i)=>[k,String(ids[i])]))
 await fs.writeFile(base+".car",Buffer.concat(chunks))
 await fs.writeFile(base+".json",canonical(manifest))
 const cfg={g,anchor:{cid:manifest.checkpoint,h:data[0].h,tip:data[0].tip},relays:[],gateways:[]}
 const snapshot={cfg,raw:Object.fromEntries(ids.slice(0,3).map((v,i)=>[String(v),list[i].toString("hex")]))}
 await fs.writeFile(base+".html",app.replace("/*SNAPSHOT*/",()=> "window.SNAPSHOT="+canonical(snapshot).replaceAll("<","\\u003c")+";"))
 console.log(JSON.stringify(manifest))
}else if(mode==="serve"){
 const port=Number(arg)
 await fs.mkdir(dir,{recursive:true})
 const node=await createHeliaLight({blockstore:new FsBlockstore(path.join(dir,"blocks")),datastore:new FsDatastore(path.join(dir,"meta"))}).start()
 const log=x=>console.log(JSON.stringify({port,...x}))
 async function pin(c){
   for await(const b of c.blocks()){
     if(!(await raw(b.bytes)).equals(b.cid))throw Error("bad CAR")
     if(!await node.pins.isPinned(b.cid)){
       await node.blockstore.put(b.cid,b.bytes)
       for await(const _ of node.pins.add(b.cid)){}
     }
     if(!await node.pins.isPinned(b.cid))throw Error("pin")
     log({pinned:String(b.cid)})
   }
 }
 let loading=false
 async function update(){
   if(loading)return
   loading=true
   try{
     for(const f of await fs.readdir(dir))if(f.endsWith(".car")){
       const name=path.join(dir,f)
       await pin(await CarReader.fromBytes(await fs.readFile(name)))
       await fs.rename(name,name+".saved")
     }
   }finally{loading=false}
 }
 await update()
 const timer=setInterval(()=>update().catch(console.error),500)
 const web=http.createServer(async(req,res)=>{
   res.setHeader("Access-Control-Allow-Origin","*")
   res.setHeader("Cache-Control","no-store")
   try{
     if(req.method!=="GET")throw Error()
     if(req.url==="/"||req.url==="/index.html"){
       res.setHeader("Content-Type","text/html;charset=utf-8");return res.end(app)
     }
     const match=/^\/ipfs\/(bafkrei[a-z2-7]{52})\?format=raw$/.exec(req.url)
     const id=CID.parse(match[1])
     if(!await node.pins.isPinned(id))throw Error()
     const chunks=[];for await(const b of node.blockstore.get(id))chunks.push(b)
     const data=Buffer.concat(chunks)
     if(!(await raw(data)).equals(id))throw Error()
     log({get:String(id),bytes:data.length})
     res.setHeader("Content-Type","application/vnd.ipld.raw")
     res.end(data)
   }catch{res.writeHead(404).end()}
 })
 const ws=new WebSocketServer({server:web,path:"/mesh",maxPayload:1048576,perMessageDeflate:false})
 ws.on("connection",s=>{
   s.on("error",()=>s.terminate())
   s.on("message",(buf,binary)=>{
     if(!binary)for(const p of ws.clients)if(p!==s&&p.readyState===1&&p.bufferedAmount<2097152)p.send(buf,{binary:false})
   })
 })
 web.listen(port,"127.0.0.1",()=>log({ready:true}))
 process.on("SIGTERM",async()=>{
   clearInterval(timer);for(const c of ws.clients)c.terminate()
   web.close();await node.stop();process.exit(0)
 })
}else throw Error("build DIR | pack DIR EXPORT | serve DIR PORT")
