import { enroll,resume } from './entrance.mjs'
import { prepareMesh } from './mesh.mjs'
import { createHeliaLight } from 'helia/light'
import { FsBlockstore } from 'blockstore-fs'
import { FsDatastore } from 'datastore-fs'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import { createServer } from 'node:http'
import { existsSync } from 'node:fs'
import { performance } from 'node:perf_hooks'
const [dir,cmd,self,p,w,e,...members]=process.argv.slice(2)
if(cmd==='init'){console.log(await enroll(dir));process.exit(0)}
const address='127.0.0.1',port=Number(p),web=Number(w),end=Number(e)*1000
const duration=end-Date.now(),until=performance.now()+duration
const allowed=()=>Date.now()<end && performance.now()<until && !existsSync(dir+'/STOP')
if(cmd!=='start'||!allowed()||duration>1800000||!Number.isInteger(web)||web<1024||web>65535||web===port)throw Error('Window or ports')
const peers=[], seeds=[]
for(const m of members){
 const [id,dial,...extra]=m.split('@')
 if(extra.length)throw Error('Roster')
 peers.push({id,ip:address})
 if(dial!==undefined)seeds.push({id,port:Number(dial)})
}
let credits=2,seen=0
const mesh=await prepareMesh({identity:resume(dir,self),address,port,peers,seeds,allowed,
 signal:new AbortController().signal,reserve:()=>allowed()&&credits-->0})
const ipfs=createHeliaLight({blockstore:new FsBlockstore(dir+'/blocks'),datastore:new FsDatastore(dir+'/pins')})
await ipfs.start()
const bytes=Buffer.from('SOVEREIGN TEST | Network only / Réseau uniquement | No chain / Aucune chaîne')
const cid=CID.createV1(0x55,await sha256.digest(bytes))
if(!await ipfs.blockstore.has(cid))await ipfs.blockstore.put(cid,bytes)
const parts=[]
for await(const part of ipfs.blockstore.get(cid,{offline:true}))parts.push(part)
if(!Buffer.concat(parts).equals(bytes))throw Error('IPFS mismatch')
await mesh.start()
const pub=mesh.node.services.pubsub,topic='/sovereign/test/bootstrap/1'
pub.subscribe(topic)
pub.addEventListener('message',({detail:m})=>{
 if(allowed()&&m.type==='signed'&&m.topic===topic&&peers.some(x=>x.id===m.from.toString())&&Buffer.from(m.data).equals(bytes))seen++
})
const status=()=>({network:'TEST',chain:null,peers:mesh.node.getPeers().length,seen,ipfs:String(cid),relay:Boolean(mesh.node.services.relay),end})
const server=createServer({maxHeaderSize:4096,requestTimeout:5000},(q,r)=>{
 if(!allowed()||q.method!=='GET'||q.headers.host!==address+':'+web||!['/','/ipfs/'+cid].includes(q.url))return r.writeHead(403).end()
 r.writeHead(200,{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Connection':'close'})
 r.end(q.url==='/'?bytes+'\n'+JSON.stringify(status(),null,2):bytes)
})
server.maxConnections=4
server.setTimeout(5000,s=>s.destroy())
server.listen(web,address,()=>console.log(JSON.stringify(status())))
const ping=setInterval(()=>{if(allowed())pub.publish(topic,bytes).catch(()=>{})},2000)
let closing=false
async function stop(){
 if(closing)return
 closing=true
 setTimeout(()=>process.exit(1),4000).unref()
 clearInterval(ping);clearInterval(guard);server.close();server.closeAllConnections()
 await Promise.all([mesh.stop(),ipfs.stop()])
 console.log(JSON.stringify(process.resourceUsage()))
 process.exit(0)
}
const guard=setInterval(()=>{if(!allowed())void stop()},100)
process.on('SIGTERM',stop);process.on('SIGINT',stop)
