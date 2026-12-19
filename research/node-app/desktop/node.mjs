// Started explicitly by the desktop launcher. No remote bind, signer or arbitrary URL.
import { createPublicKey, randomBytes } from 'node:crypto'
import { createServer } from 'node:http'
import { once } from 'node:events'
import { access, lstat, mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawn } from 'node:child_process'
import { homedir } from 'node:os'
import { openStore, digest } from './application/preserve.mjs'
import { source, serve } from './application/delivery.mjs'
import { need, file } from './archive.mjs'

process.umask(0o077)
const dir=dirname(fileURLToPath(import.meta.url))
const folder=join(homedir(),'.local/share/sovereign-test-app-218')
const key=randomBytes(32).toString('hex')
const start='01fdced62796dd80b469d08e518b11403e5bf3f9a1b2e5a2fe92609aca13d14d'
const fixture=await file(join(dir,'review.json'),8192)
need(digest(fixture)==='60b94c2765e272a21496c9ae6a999e6ee588a5e5e01536c743713816aad41cd4','Review keys')
const {keys,signatures}=JSON.parse(fixture)
const anchor={start,keys:keys.map(k=>createPublicKey(k))}
const assets=new Map()
if(await access(join(dir,'native.json')).then(()=>true,()=>false)){
  const table=JSON.parse(await file(join(dir,'native.json'),10000))
  for(const [name,hash] of Object.entries(table)){
    need(/^(py\/)?[A-Za-z0-9][A-Za-z0-9_.-]+$/.test(name),'Asset')
    const data=await file(join(dir,'native',name),16<<20)
    need(digest(data)===hash,'Native runtime mismatch')
    const type=name.endsWith('.js')?'text/javascript':name.endsWith('.wasm')?
      'application/wasm':name.endsWith('.json')?'application/json':'application/octet-stream'
    assets.set('/native/'+name,{type,data})
  }
}
const page=await file(join(dir,'index.html'),10<<20)
let store, snapshot, sharing, busy=false, closing=false, timer
async function retain(){
  const raw=await file(join(dir,'manifest.json'),65536)
  need(digest(raw)===start,'Review inventory')
  const envelope={body:JSON.parse(raw),signatures}
  await mkdir(folder,{recursive:true,mode:0o700})
  const stat=await lstat(folder)
  need(stat.isDirectory()&&stat.uid===process.getuid()&&!(stat.mode&0o077),'Use a private folder')
  store??=await openStore(folder,anchor)
  let get
  snapshot=undefined
  snapshot=await store.preserve(envelope,async k=>{
    if(!get){
      const car=await file(join(dir,'app.car'),32<<20)
      need(digest(car)==='83831e4a944b2a85952746c538b7b2d0b068af91cb0ecf50e5d2ddae90d7f6dc','Review CAR')
      get=source(car)
    }
    return get(k)
  },true)
}
function idle(){
  clearTimeout(timer)
  timer=setTimeout(shutdown,600000)
}
async function shutdown(){
  if(closing)return
  if(busy){setTimeout(shutdown,200);return}
  closing=true
  clearTimeout(timer)
  server.close()
  server.closeIdleConnections()
  await sharing?.close()
  await store?.close()
}
const server=createServer({requestTimeout:5000,headersTimeout:5000},async(req,res)=>{
  res.setHeader('Cache-Control','no-store')
  res.setHeader('Content-Security-Policy',"frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
  res.setHeader('Cross-Origin-Resource-Policy','same-origin')
  res.setHeader('Referrer-Policy','no-referrer')
  res.setHeader('X-Content-Type-Options','nosniff')
  if(closing||req.headers.host!==host)return res.writeHead(403).end()
  if(req.method==='GET'&&assets.has(req.url)){
    const {type,data}=assets.get(req.url)
    return res.writeHead(200,{'Content-Type':type}).end(data)
  }
  if(req.method==='GET'&&req.url==='/')
    return res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(page)
  if(req.method!=='POST'||req.headers.origin!=='http://'+host||
    req.headers['x-node-session']!==key||req.headers['transfer-encoding']||
    Number(req.headers['content-length']??0)!==0)return res.writeHead(403).end()
  if(busy)return res.writeHead(409).end()
  busy=true
  idle()
  try{
    switch(req.url){
      case '/keep': need(!sharing,'Stop first'); await retain(); break
      case '/serve': need(snapshot&&!sharing,'Verify first')
        sharing=await serve(store,snapshot,{share:true}); break
      case '/stop': case '/quit': await sharing?.close(); sharing=undefined; break
      case '/status': break
      default:return res.writeHead(404).end()
    }
    const present=await access(join(folder,'app.db')).then(()=>true,()=>false)
    res.writeHead(200,{'Content-Type':'application/json'}).end(JSON.stringify({
      present,verified:!!snapshot,url:sharing?.url
    }))
    if(req.url==='/quit')setImmediate(shutdown)
  }catch{res.writeHead(422).end()}
  finally{busy=false}
})
server.maxConnections=8
server.listen(0,'127.0.0.1')
await once(server,'listening')
const host='127.0.0.1:'+server.address().port
const url='http://'+host+'/#'+key
idle()
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,shutdown)
if(process.argv[2]==='--test-pipe')process.stdout.write(url+'\n')
else{
  const opener=spawn('xdg-open',[url],{stdio:'ignore'})
  opener.on('error',shutdown)
  opener.on('exit',code=>{if(code)shutdown()})
}
