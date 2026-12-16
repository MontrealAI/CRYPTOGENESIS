// Private valueless TEST. A directory authorizes discovery, never settlement.
import { lstat,readFile,rename,mkdtemp,open } from 'node:fs/promises'
import { dirname,resolve } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { ensure,read,save,replay,protocol,valid } from '../peer.mjs'
import { bytes } from '../sync.mjs'
import { binding,authenticate,bases,network,collect,choose,selectHead,prefixes,hash,canon } from '../field/routes.mjs'
import { archive,fetcher,reopen,remember } from '../field/field.mjs'
import { connect,identity,edge,share } from '../field/transport.mjs'

const missing=e=>{if(e.code!=='ENOENT')throw e}
const same=(a,b)=>JSON.stringify(canon(a))===JSON.stringify(canon(b))
const digest=x=>hash(bytes(canon(x)))
export async function json(path,max=16384){
 const s=await lstat(path)
 ensure(s.isFile()&&s.size<=max,'Invalid metadata')
 return JSON.parse(await readFile(path))
}
export async function trust(path,pin){
 const buf=await readFile(path)
 return binding(buf,pin)
}
async function privateStore(dir){
 const s=await lstat(dir)
 ensure(s.isDirectory()&&s.uid===process.getuid()&&!(s.mode&0o077),'Private proof store required')
}
export function discovery(t,body,policy={}){
 const {node,nextBootstrap}=body
 if(nextBootstrap!==undefined)bases(nextBootstrap,2)
 const sources=[...new Set([...t.bootstrap,...(nextBootstrap??[])])]
 const routes=node?.routes??[]
 if(node!==undefined){
  ensure(node?.protocol===protocol && Array.isArray(node.routes) &&
    new Set(routes).size===routes.length,'Unsupported peer list')
 }
 const {allowed=[],listen,via}=policy
 // Only an operator may authorize inbound bindings and private network ranges.
 // HTTPS-only observers need no peer configuration or persistent identity.
 ensure(Array.isArray(allowed),"Allowlist")
 if(!allowed.length&&!listen&&!via)return {sources,config:null}
 return {sources,config:network({binding:t.digest,protocol,allowed,listen,via,routes},t)}
}
export async function inspect(dir,t){
 await privateStore(dir)
 const index=await json(dir+'/field.json',512<<10).catch(missing)
 if(index){
  ensure(index.binding===t.digest&&valid(index.head?.root)&&Number.isSafeInteger(index.head.height)&&
    index.head.height>=1&&index.head.height<=512&&index.record,'Index or network mismatch')
  authenticate(t,index.record,Date.now(),true)
 }
 const floor=await reopen(dir,t,index?.record)
 if(!index)return {floor}
 const {head,objects,record}=index
 ensure(Array.isArray(objects)&&objects.length===4*head.height+1&&objects.every(valid)&&new Set(objects).size===objects.length,'Invalid object inventory')
 await prefixes(JSON.parse(await read(dir,head.root)),{...head,entries:[]},[record.body])
 // replay() can reconstruct deterministic prefix manifests. Require each one
 // already present for a retention check before invoking the replay.
 for(const id of objects)await read(dir,id)
 const result=await replay(dir,t.pins,head.root,head)
 ensure(result.height===head.height&&same(objects,result.objects),'Incomplete proof copy')
 return {index,floor,result}
}
export function boundary(t,index,floor){
 ensure(index&&floor,'No committed head')
 return digest({schema:'node-test-retention-1',binding:t.digest,head:index.head,
  version:floor.body.version,route:digest(floor.body),objects:index.objects})
}
export async function duplicate(dir,dest,t,expected){
 const {index,floor,result}=await inspect(dir,t)
 ensure(boundary(t,index,floor)===expected,'Wrong recovery boundary')
 const target=resolve(dest)
 ensure(!target.startsWith(resolve(dir)+'/')&&!(await lstat(target).catch(missing)),'New separate destination required')
 const stage=await mkdtemp(dirname(target)+'/.node-copy-')
 // No transport identities, keys, config, diagnostic traces or unchecked files.
 for(const id of result.objects)await save(stage,id,await read(dir,id))
 await save(stage,'route.json',bytes({binding:t.digest,record:floor}))
 await save(stage,'field.json',bytes({binding:t.digest,record:index.record,head:index.head,objects:result.objects}))
 const checked=await inspect(stage,t)
 ensure(boundary(t,checked.index,checked.floor)===expected,'Copy did not verify')
 ensure(!(await lstat(target).catch(missing)),'Destination changed')
 await rename(stage,target)
 const parent=await open(dirname(target),'r')
 try{await parent.sync()}finally{await parent.close()}
 return {boundary:expected,height:result.height,root:result.root,objects:result.objects.length}
}
export async function cycle(dir,t,state,policy,io){
 const {index,floor}=state,prior=index?.head
 const sources=floor&&floor.body.issued<=Date.now()&&Date.now()<floor.body.expires?discovery(t,floor.body,policy).sources:t.bootstrap
 const records=await io.collect(sources,'/routes.json',16384)
 const selected=choose(t,records,floor)
 const live=()=>{ensure(!io.stopping(),'Stopping');return authenticate(t,selected)}
 const b=live()
 const {config}=discovery(t,b,policy)
 if(b.version!==floor?.body.version)state.floor=await remember(dir,t,selected)
 let peer
 try{peer=await io.peer(config,b.expires)}
 catch(e){
  if(config?.listen)throw e
  io.log({action:'peer-unavailable',fallback:'https'})
 }
 const feeds=await io.collect(b.gateways,'/feed/'+t.room,1<<20)
 const target=selectHead(t,b,feeds,prior)
 const anchors=[b,index?.record.body,floor?.body].filter(Boolean)
 for(const e of records){try{anchors.push(authenticate(t,e))}catch{}}
 let result
 if(prior?.root===target.root&&state.result&&b.version===index.record.body.version){
  await prefixes(JSON.parse(await read(dir,prior.root)),target,anchors)
  live()
  return {action:'unchanged',...prior,version:b.version}
 }
 result=await archive(dir,t,target,anchors,prior,io.fetch(peer,peer?config.routes:[],b,live,io.log))
 live()
 const head={height:result.height,root:result.root}
 const next={binding:t.digest,record:selected,head,objects:result.objects}
 await save(dir,'field.json',bytes(next))
 state.index=next;state.result=result
 io.publish(result.objects)
 return {action:'retained',...head,objects:result.objects.length,version:b.version,
  boundary:boundary(t,next,state.floor)}
}
export async function operate(role,dir,t,policy,keyfile,port){
 const state=await inspect(dir,t)
 if(process.env.RETENTION_FLOOR){
  const minimum=await json(process.env.RETENTION_FLOOR)
  ensure(state.index && minimum.binding===t.digest && Number.isSafeInteger(minimum.version) &&
    minimum.version>=t.floor && state.floor.body.version>=minimum.version,'Restored route below operator floor')
  await prefixes(JSON.parse(await read(dir,state.index.head.root)),{...state.index.head,entries:[]},[minimum])
 }
 const mirror=role==='mirror',once=role==='once'
 ensure(mirror||once||role==='observe','Unknown role')
 ensure(mirror?!!policy.listen:!policy.listen&&!policy.via,'Role binding')
 const log=data=>console.log(JSON.stringify({utc:new Date().toISOString(),role,...data}))
 const view={objects:new Set(state.result?.objects??[])}
 let peer,server,active,expired,stop=false,wake=false,until=0
 const key=policy.allowed?.length?(await identity(keyfile)).key:null
 const closePeer=async()=>{
  clearTimeout(expired)
  const old=peer
  peer=null;active=null
  if(old)await old.node.stop()
 }
 const io={log,collect,fetch:fetcher,stopping:()=>stop,
  publish:ids=>{view.objects=new Set(ids)},
  async peer(cfg,expiry){
   if(!cfg)return null
   if(!same(active??null,cfg)){
    await closePeer()
    peer=await connect(t,cfg,key,false,()=>{wake=true})
    if(mirror)await share(peer,dir,view,log)
    active=cfg
   }
   clearTimeout(expired)
   until=expiry
   expired=setTimeout(()=>{closePeer().catch(()=>{stop=true})},Math.max(0,expiry-Date.now()))
   return peer
  }}
 for(const s of ['SIGINT','SIGTERM'])process.on(s,()=>{stop=true})
 log({action:'opened',signer:false,ledgerWrites:false,head:state.index?.head??null})
 try{
  if(mirror)server=await edge(t,dir,view,Number(port),log)
  do{
   wake=false
   try{
    const status=await cycle(dir,t,state,policy,io)
    log(status)
    if(mirror&&peer&&status.action==='retained'&&Date.now()<until){
     await peer.node.services.pubsub.publish(peer.topic,bytes(state.index.head)).catch(()=>{})
    }
   }catch(e){
    if(once)throw e
    await closePeer()
    log({action:'paused',reason:e.message,head:state.index?.head??null})
   }
   if(once)break
   for(let i=0;i<30&&!stop&&!(wake&&i>=3);i++)await delay(1000)
  }while(!stop)
 }finally{server?.close();await closePeer();log({action:'stopped'})}
}
