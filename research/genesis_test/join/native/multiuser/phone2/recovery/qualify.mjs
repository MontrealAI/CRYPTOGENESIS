// Run as a native kit software test. No public routes, UI automation, or node-side signatures.
// Arguments: verified live kit folder, rebuilt participant web directory, unused output directory.
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {randomUUID,createHash} from 'node:crypto'
const [kit,work,out]=process.argv.slice(2).map(x=>path.resolve(x))
const home=path.dirname(fileURLToPath(import.meta.url))
const read=(p,n)=>fs.readFileSync(path.join(p,n))
const hash=d=>createHash('sha256').update(d).digest('hex')
const save=(file,value)=>fs.writeFileSync(path.join(out,file),JSON.stringify(value),{flag:'wx',mode:0o600})
const {chromium}=await import(pathToFileURL(path.join(kit,'playwright/index.mjs')))
const {unpack,listen,serve,deny,closeServer,host}=await import(pathToFileURL(path.join(kit,'local.mjs')))
const {web}=await unpack(read(kit,'app.car'),'bafkreibtrx2wyqnrwpsr7vbpkycmn7tl7rswqnbnnppzh7dnxgxvqfab4y')
if(hash(web.get('/core.zip'))!=='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd'||
   hash(web.get('/pq.js'))!=='8890b03cb783a349e86d1eea02dea89fc3ea7370abc3de0515eff055971befc8')throw Error('pins')
fs.mkdirSync(out,{mode:0o700})
const app=JSON.parse(read(home,'../app.json'))
const base=path.resolve(work)
for(const [name,entry] of Object.entries(app.files)){
 const buf=read(base,name)
 if(hash(buf)!==entry.sha256)throw Error('unexpected app bytes')
 web.set('/'+name,buf)
}
web.set('/campaign.js',read(home,'recovery.js'))
web.set('/test.html',Buffer.from('<!doctype html><meta charset=utf-8><script src="runtime.js"></script><script src="campaign.js"></script>'))
save('build.json',Object.fromEntries([...web.entries()].map(([k,b])=>[k,hash(b)])))
const prefix='/'+randomUUID()
const server=await listen(0,(req,res)=>{
 if(req.method!=='GET'||!req.url.startsWith(prefix+'/'))return deny(res)
 const file=req.url.slice(prefix.length)
 return web.has(file)?serve(res,file,web.get(file)):deny(res)
})
async function run(task){
 const remote=await chromium.launch({executablePath:process.env.CHROMIUM,headless:true,chromiumSandbox:true,args:['--disable-gpu','--disable-background-timer-throttling']})
 try{
  const test=await remote.newPage()
  test.on('console',m=>{if(m.text().startsWith('CHECK '))console.log(m.text())})
  await test.goto('http://'+host+':'+server.address().port+prefix+'/test.html')
  return await test.evaluate(task)
 }finally{await remote.close()}
}
try{
 const output=await run(()=>checkRecovery())
 save('certified.json',output)
 console.log('all original signers closed')
 web.set('/retained.json',read(out,'certified.json'))
 const replay=await run(async()=>{
  const q=role()
  try{return await q('replay',(await(await fetch('retained.json')).json()).history,true)}finally{q.close()}
 })
 save('replay.json',replay)
 console.log('read-only recovery',replay.rows.length)
}finally{closeServer(server)}
