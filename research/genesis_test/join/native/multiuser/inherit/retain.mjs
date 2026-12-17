// Local Helia. Import every raw reference explicitly. No peers, remote writes or key material.
import {createHeliaLight} from 'helia/light'
import {FsBlockstore} from 'blockstore-fs'
import {FsDatastore} from 'datastore-fs'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {readFile,mkdir} from 'node:fs/promises'
import {join} from 'node:path'
import http from 'node:http'

const [action,dir,...args]=process.argv.slice(2)
if(!dir||!['pin','serve','check'].includes(action))throw Error('pin STORE BLOCKS ROOT... | check STORE ROOT... | serve STORE')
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
if(action==='serve'){
 const server=http.createServer(async(req,res)=>{
  try{
   const m=/^\/ipfs\/(bafkrei[a-z2-7]{52})\?format=raw$/.exec(req.url)
   if(req.method!=='GET'||!m)throw Error()
   const raw=await read(parse(m[1]))
   res.writeHead(200,{'Content-Type':'application/vnd.ipld.raw','Access-Control-Allow-Origin':'*','Cache-Control':'no-store'})
   res.end(raw)
  }catch{res.writeHead(404);res.end()}
 })
 server.listen(0,'127.0.0.1',()=>console.log(server.address().port))
 process.on('SIGTERM',()=>server.close(async()=>{await helia.stop()}))
}else{
 try{
  const origin=action==='pin'?args.shift():null
  const seen=new Map()
  async function get(key){
   const cid=parse(key)
   if(origin){
    await helia.blockstore.put(cid,await verify(cid,await readFile(join(origin,key))))
    if(!await helia.pins.isPinned(cid))for await(const _ of helia.pins.add(cid,{depth:0})){}
   }
   const bytes=await read(cid)
   seen.set(key,bytes.length)
   return bytes
  }
  if(!args.length)throw Error('Missing roots')
  for(const root of args){
   const doc=JSON.parse(await get(root))
   if(doc.schema!=='join-native-history-1'||!Array.isArray(doc.seals)||!doc.seals.length||doc.seals.length>40||
     ![doc.receipts,doc.checkpoints].every(xs=>Array.isArray(xs)&&xs.length===doc.seals.length))throw Error('Incomplete manifest')
   for(const name of [doc.profile,...doc.seals,...doc.checkpoints,...doc.receipts])if(!seen.has(name))await get(name)
  }
  console.log(JSON.stringify({roots:args.length,blocks:seen.size,bytes:[...seen.values()].reduce((a,b)=>a+b,0)}))
 }finally{await helia.stop()}
}
