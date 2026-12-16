// Offline transport regression. No live observer, clock, heartbeat or signing operation.
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {Worker}=require('node:worker_threads')
const {createHash}=require('node:crypto')
const {compileFunction}=require('node:vm')
const hashes=require('./build.json')
const [root,mirror]=process.argv.slice(2).map(x=>path.resolve(x))
const read=(...names)=>fs.readFileSync(path.join(...names),'utf8')
for(const [name,expected] of Object.entries(hashes)){
 if(!name.startsWith('client/'))continue
 const data=fs.readFileSync(path.join(root,name.slice(7)))
 assert.equal(createHash('sha256').update(data).digest('hex'),expected,name)
}
let connected=true
async function transport(url){
 if(!connected)throw Error('disconnected')
 const u=new URL(url)
 assert.equal(u.origin,'https://offline.invalid')
 assert.match(u.pathname,/^\/ipfs\/bafkrei[a-z2-7]{52}$/)
 return new Response(read(mirror,u.pathname))
}
const src=['network.js','mesh.js','stream.js','room.js','watch.js'].map(k=>read(root,k)).join('\n')
const end=src.lastIndexOf('\ninit()')
assert.ok(end>0)
const load=compileFunction(src.slice(0,end)+'\nreturn {STANDING,PILOT,cursor,streamTo,validateSession,matchFeed}', ['location','fetch'])
const api=load({search:'?en',origin:'https://offline.invalid'},transport)
async function run(room,from,to){
 const cfg=await api.validateSession(read(mirror,'session',room),room)
 cfg.providers=['https://offline.invalid']
 const rows=JSON.parse(read(mirror,'feed',room)).entries
 const worker=new Worker(require.resolve('../verify-offline.cjs'),{workerData:root})
 const call=(...args)=>new Promise((resolve,reject)=>{
  assert.ok(['begin_stream','feed','finish_stream','events'].includes(args[0]))
  const error=e=>reject(e)
  worker.once('error',error)
  worker.once('message',msg=>{
   worker.off('error',error)
   if(msg.error)reject(Error(msg.error))
   else resolve(msg.result)
  })
  worker.postMessage(args)
 })
 const state=api.cursor(),delivered=[]
 const sync=async height=>{
  await api.streamTo(call,state,cfg,rows[height-1].cid,{progress:h=>delivered.push(h)})
  const events=await call('events'),entries=rows.slice(0,height)
  api.matchFeed({entries},events,entries.map(e=>e.cid),cfg.pins.chain)
  assert.equal(new Set(events.map(e=>e.txid)).size,events.length)
  return events
 }
 try{
  const before=await sync(from)
  if(from===to)return {room,height:from,tx:before[0].txid,settlement:before[0].proof}
  connected=false
  for(let i=from+1;i<=to;i++)await assert.rejects(sync(i),/disconnected/)
  assert.equal(state.height,from)
  assert.deepEqual(await call('events'),before)
  connected=true
  const after=await sync(to)
  assert.deepEqual(after.slice(0,before.length),before)
  assert.deepEqual(await sync(to),after)
  assert.deepEqual(delivered,Array.from({length:to},(_,i)=>i+1))
  await assert.rejects(sync(from),/rollback/)
  return {room,from,to,delivered,newReceipts:after.slice(before.length).map(e=>({
   height:e.height,tx:e.txid,settlement:e.proof})),unchangedOnDuplicate:true,rollbackRefused:true}
 }finally{await worker.terminate()}
}
async function test(){
 const original=await run(api.STANDING,1,1)
 const gap=await run(api.PILOT,9,11)
 assert.equal(gap.newReceipts.length,2)
 assert.equal(gap.newReceipts[1].settlement,'408152ce4957a1592ae8cc3e66d4689874ab5b00eb87e75b8569f0e44191a618')
 console.log(JSON.stringify({scope:'offline archival replay only',original,gap},null,2))
}
test().catch(e=>{console.error(e.message);process.exitCode=1})
