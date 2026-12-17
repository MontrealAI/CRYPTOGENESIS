import http from 'node:http'
import { once } from 'node:events'
import { CID } from 'multiformats/cid'
import { chunk } from './unixfs.mjs'
import { need, valid } from '../archive.mjs'

// Blocks are untrusted. The receiver rebuilds the complete DAG and checks the approved root.
export function source(car) {
  let i=0
  function next() {
    let n=0, shift=0
    do {
      need(i<car.length && shift<=21,'CAR length')
      n+=(car[i]&127)*2**shift
      shift+=7
    } while (car[i++]&128)
    need(n>0&&n<=chunk+64&&i+n<=car.length,'CAR section')
    i+=n
    return car.subarray(i-n,i)
  }
  next()
  const blocks=new Map()
  while (i<car.length) {
    const [id,data]=CID.decodeFirst(next())
    need(blocks.size<1024&&!blocks.has(String(id)),'Duplicate or excessive blocks')
    blocks.set(String(id),data)
  }
  return key=>blocks.get(key)
}
export function remote(origin) {
  const u=new URL(origin)
  need(u.origin===origin && (u.protocol==='https:' ||
    (u.protocol==='http:' && u.hostname==='127.0.0.1')),'Operator origin')
  return async key=>{
    need(valid(key),'CID')
    const r=await fetch(origin+'/ipfs/'+key+'?format=raw',{redirect:'error',credentials:'omit',
      signal:AbortSignal.timeout(8000),headers:{Accept:'application/vnd.ipld.raw'}})
    if (r.status!==200 || r.headers.get('content-encoding') ||
        Number(r.headers.get('content-length'))>chunk) {
      await r.body?.cancel()
      throw Error('Unavailable')
    }
    const parts=[]
    let n=0
    for await (const b of r.body) {
      need((n+=b.length)<=chunk,'Response size')
      parts.push(b)
    }
    return Buffer.concat(parts)
  }
}
const types={html:'text/html; charset=utf-8',css:'text/css',js:'text/javascript',
  wasm:'application/wasm',webp:'image/webp',json:'application/json',pdf:'application/pdf'}
export async function serve(store,snapshot,{share=false,budget=128<<20}={}) {
  need(store.latest()?.root===snapshot.root && Number.isSafeInteger(budget)&&budget>0,'Active release')
  const prefix='/ipfs/'+snapshot.root+'/'
  const keys=new Set(JSON.parse(store.latest().envelope).body.entries.flatMap(x=>x[2]))
  const server=http.createServer(async(req,res)=>{
    try {
      need(req.headers.host==='127.0.0.1:'+server.address().port && req.method==='GET' &&
        store.latest()?.root===snapshot.root,'Origin or retired version')
      const path=req.url.split('?')[0]
      let data,type
      if (path.startsWith(prefix)) {
        const name=path.slice(prefix.length)+(path.endsWith('/')?'index.html':'')
        data=snapshot.files.get(name)
        type=types[name.split('.').pop()]
      } else {
        const key=path.slice(6)
        need(share===true && path.startsWith('/ipfs/')&&keys.has(key),'No sharing')
        data=await store.read(key)
        type='application/vnd.ipld.raw'
      }
      need(data && data.length<=budget,'Missing or over budget')
      budget-=data.length
      res.writeHead(200,{'Content-Type':type||'application/octet-stream','Content-Length':data.length,
        'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
        'Content-Security-Policy':"frame-ancestors 'none'; base-uri 'none'; object-src 'none'"})
      res.end(data)
    } catch { res.writeHead(404).end() }
  })
  server.maxConnections=8
  server.listen(0,'127.0.0.1')
  await once(server,'listening')
  const origin='http://127.0.0.1:'+server.address().port
  return {origin,url:origin+prefix,close:()=>new Promise(resolve=>{
    server.close(resolve); server.closeAllConnections()
  })}
}
