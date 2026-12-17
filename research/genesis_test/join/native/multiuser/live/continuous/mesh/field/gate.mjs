// Stateless payment-only adapter. Keep on a different account/machine from the proof store.
import { createServer } from 'node:http'
import { ensure,valid,verify,limit } from '../peer.mjs'
import { bytes } from '../sync.mjs'
import { canon,bases,hash,get } from './routes.mjs'

export function payment(t,record) {
  const {key,item,id}=record
  const b=item.body
  ensure(Object.keys(record).sort().join(',')==='id,item,key' &&
    b.chain_id===t.pins.chain && /^[0-9a-f]{64}$/.test(id),'Envelope')
  if (key==='request') {
    ensure(b.kind==='sponsor_account' && b.actor==='sponsor' && b.payload.amount===100 &&
      b.payload.fee===14 && id===hash(bytes(canon(b))),'Grant')
  } else {
    ensure(key==='intent' && b.kind==='transfer' && b.actor.startsWith('guest-') &&
      b.payload.fee===9 && Number.isSafeInteger(b.payload.amount) && b.payload.amount>0 &&
      id===hash(bytes(canon(item))),'Transfer')
  }
  return id
}

export function fresh(t,f,now=Date.now()) {
  return f.closed===false && Number.isSafeInteger(f.beat) && Math.abs(now-f.beat)<=45000 &&
    Number.isSafeInteger(f.until) && f.until>now && Number.isInteger(f.online) &&
    f.online>=3 && f.online<=4 && valid(f.renewal) && Array.isArray(f.entries) &&
    f.entries.length>=1 && f.entries.length<=512 && f.entries[0].cid===t.pins.cid &&
    f.entries.every((r,i)=>r.height===i+1 && r.chain===t.pins.chain && valid(r.cid))
}

export async function forward(t,upstream,record,load=get,send=fetch) {
  const id=payment(t,record)
  const f=JSON.parse(await load(upstream+'/feed/'+t.room))
  ensure(fresh(t,f),'Paused')
  // Exactly one POST. Only the wallet can reconcile and resume the original intent.
  const r=await send(upstream+'/submit/'+t.room,{method:'POST',redirect:'error',credentials:'omit',
    signal:AbortSignal.timeout(12000),headers:{Origin:t.origin,'Content-Type':'application/json'},body:bytes(record)})
  if (r.status!==200) { await r.body?.cancel(); throw Error('Unconfirmed') }
  const chunks=[]
  let n=0
  for await (const chunk of r.body) {
    n+=chunk.length
    ensure(n<=4096,'Acknowledgement size')
    chunks.push(chunk)
  }
  const ack=JSON.parse(Buffer.concat(chunks))
  ensure(Object.keys(ack).length===1 && (ack.known===id || ack.queued===id),'Wrong acknowledgment')
  return bytes(ack)
}

export async function gateway(t,origin,port) {
  bases([origin])
  ensure(Number.isInteger(port) && port>1023 && port<=65535,'Gateway port')
  let active=0
  const server=createServer({maxHeaderSize:4096,headersTimeout:4000,requestTimeout:15000},async(req,res)=>{
    const submit=req.url==='/submit/'+t.room
    if (req.headers.origin && req.headers.origin!==t.origin) return res.writeHead(403).end()
    res.setHeader('Access-Control-Allow-Origin',t.origin)
    res.setHeader('Vary','Origin')
    res.setHeader('Cache-Control','no-store')
    if (submit && req.method==='OPTIONS') return res.writeHead(204,{
      'Access-Control-Allow-Methods':'POST','Access-Control-Allow-Headers':'Content-Type'}).end()
    if (active>=8) return res.writeHead(503).end()
    active++
    try {
      if (submit && req.method==='POST') {
        ensure(req.headers.origin===t.origin && req.headers['content-type']?.split(';')[0]==='application/json','Origin')
        const chunks=[]
        let n=0
        for await (const chunk of req) {
          n+=chunk.length
          ensure(n<=128000,'Size')
          chunks.push(chunk)
        }
        const record=JSON.parse(Buffer.concat(chunks))
        const out=await forward(t,origin,record)
        res.writeHead(200,{'Content-Type':'application/json'}).end(out)
      } else if (req.method==='GET' && req.url==='/feed/'+t.room) {
        const f=JSON.parse(await get(origin+req.url))
        ensure(f.entries[0].cid===t.pins.cid && f.entries[0].chain===t.pins.chain,'Feed')
        if (!fresh(t,f)) Object.assign(f,{closed:true,until:0})
        res.writeHead(200,{'Content-Type':'application/json'}).end(bytes(f))
      } else if (req.method==='GET' && /^\/ipfs\/bafkrei[a-z2-7]{52}(\?format=raw)?$/.test(req.url)) {
        const id=req.url.split('?')[0].slice(6)
        const data=await verify(id,await get(origin+'/ipfs/'+id,limit))
        res.writeHead(200,{'Content-Type':'application/octet-stream'}).end(data)
      } else res.writeHead(404).end()
    } catch { res.writeHead(503).end() }
    finally { active-- }
  })
  server.maxConnections=16
  server.setTimeout(18000)
  await new Promise((ok,fail)=>server.once('error',fail).listen(port,'127.0.0.1',ok))
  return server
}
