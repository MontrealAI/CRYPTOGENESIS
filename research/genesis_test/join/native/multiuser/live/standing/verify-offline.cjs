// Node adapter for a hash-checked reader build. No wallet, relay or validator.
const fs=require('node:fs')
const path=require('node:path')
const vm=require('node:vm')
const {createHash}=require('node:crypto')
const {Worker,isMainThread,workerData,parentPort}=require('node:worker_threads')
const assert=require('node:assert/strict')
const hashes=require('./evidence/reader-v4.json')
const root=isMainThread?path.resolve(process.argv[2]):workerData
function asset(name){
 const expected=hashes['client/'+name]
 assert.ok(expected,'Unlisted asset '+name)
 const data=fs.readFileSync(path.join(root,name))
 assert.equal(createHash('sha256').update(data).digest('hex'),expected,name)
 return data
}
if(!isMainThread){
 globalThis.location={href:'https://offline.invalid/worker.js'}
 globalThis.fetch=async name=>new Response(asset(name))
 globalThis.importScripts=(...names)=>{
  for(const name of names){
   if(name==='py/pyodide.js'){
    const {loadPyodide}=require(path.join(root,name))
    globalThis.loadPyodide=()=>loadPyodide({indexURL:path.join(root,'py')+path.sep,stdout:s=>console.error(s),stderr:s=>console.error(s)})
   }else vm.runInThisContext(asset(name).toString(),{filename:name})
  }
 }
 globalThis.postMessage=msg=>parentPort.postMessage(msg)
 vm.runInThisContext(asset('worker.js').toString(),{filename:'worker.js'})
 parentPort.on('message',data=>globalThis.onmessage({data}))
}else{
 function role(){
  const worker=new Worker(__filename,{workerData:root})
  const call=(...args)=>new Promise((resolve,reject)=>{
   assert.ok(['begin_stream','feed','finish_stream','events'].includes(args[0]))
   const error=e=>reject(e)
   worker.once('error',error)
   worker.once('message',m=>{
    worker.off('error',error)
    if(m.error)reject(Error(m.error))
    else resolve(m.result)
   })
   worker.postMessage(args)
  })
  call.close=()=>worker.terminate()
  return call
 }
 async function check(){
  for(const k of Object.keys(hashes)){
   if(k.startsWith('client/py/'))asset(k.slice(7))
  }
  const name=process.argv[3]
  assert.ok(fs.statSync(name).size<=48*1024*1024)
  const proof=JSON.parse(fs.readFileSync(name,'utf8'))
  const src=['network.js','mesh.js','stream.js','room.js','watch.js'].map(k=>asset(k).toString()).join('\n')
  const end=src.lastIndexOf('\ninit()')
  assert.ok(end>0)
  // Load the same localVerify function, stopping before the first DOM access.
  const evaluate=vm.compileFunction(src.slice(0,end)+'\nreturn localVerify(proof)',[
   'role','proof','location','fetch'
  ])
  const row=await evaluate(role,proof,{search:'?en',origin:'https://offline.invalid'},
    ()=>{throw Error('Unexpected network request')})
  console.log(JSON.stringify({height:row.height,action:row.action,tx:row.txid,
   block:row.block,settlement:row.proof,signers:row.signed}))
 }
 check().catch(e=>{console.error(e.message);process.exitCode=1})
}
