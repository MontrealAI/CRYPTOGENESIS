const enc=new TextEncoder()
const canon=x=>Array.isArray(x)?'['+x.map(canon).join(',')+']':x&&typeof x==='object'?
 '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canon(x[k])).join(',')+'}':JSON.stringify(x)
async function shaHex(raw){
 const hash=await crypto.subtle.digest('SHA-256',raw)
 return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('')
}
function endpoint(raw){
 const u=new URL(raw)
 if(u.origin!==raw||!(u.protocol==='https:'||(u.protocol==='http:'&&u.hostname==='127.0.0.1')))throw Error('Private route required')
 return raw
}
class Bus{
 constructor(routes,chain,topics,ondata){
   this.rx=this.tx=0
   this.open=new Set()
   this.sockets=new Set()
   this.prefix=chain+'/'
   this.stopped=false
   const seen=new Set(),backoff=new Map()
   this.deliver=(key,data)=>{
     if(this.stopped||!topics.includes(key)||!data||typeof data.tag!=='string'||data.tag.length>64||seen.has(data.tag))return
     seen.add(data.tag)
     if(seen.size>600)seen.delete(seen.values().next().value)
     ondata(key,data.value)
   }
   if(topics.includes('round'))directPeer?.buses.add(this)
   const connect=base=>{
     if(this.stopped)return
     const ws=new WebSocket(endpoint(base).replace(/^http/,'ws')+'/mesh')
     this.sockets.add(ws)
     ws.onopen=()=>ws.send(JSON.stringify(['listen',topics.map(t=>this.prefix+t)]))
     ws.onclose=()=>{
       this.open.delete(ws);this.sockets.delete(ws)
       if(!this.stopped){
         const wait=Math.min(60000,(backoff.get(base)||1500)*2)
         backoff.set(base,wait);setTimeout(()=>connect(base),wait)
       }
     }
     ws.onmessage=e=>{
       if(typeof e.data!=='string'||e.data.length>2097152)return
       this.rx+=e.data.length
       let key,data
       try{[key,data]=JSON.parse(e.data)}catch{return}
       if(key==='ready'){this.open.add(ws);backoff.delete(base);return}
       if(typeof key!=='string'||!key.startsWith(this.prefix)||!topics.includes(key.slice(this.prefix.length)))return
       this.deliver(key.slice(this.prefix.length),data)
     }
   }
   routes.forEach(connect)
 }
 send(key,value){
   const data={tag:crypto.randomUUID(),value}
   const count=directPeer?.forward(key,data)||0
   if(count){
     // Preserve this message identity across paths. A lost copy cannot create a new signed intent.
     setTimeout(()=>{if(!this.stopped)this.relay(key,data)},key==='intent'?1300:450)
   }else this.relay(key,data)
 }
 relay(key,data){
   const text=JSON.stringify([this.prefix+key,data])
   for(const ws of this.open)if(ws.readyState===1&&ws.bufferedAmount<4194304){
     ws.send(text);this.tx+=text.length
   }
 }
 async connected(){
   for(let i=0;i<160;i++){if(this.open.size)return;await delay(75)}
   throw Error('No relay')
 }
 close(){if(typeof directPeer!=="undefined")directPeer?.buses.delete(this);this.stopped=true;for(const w of this.sockets)w.close()}
}
async function pinHistory(providers,history){
 const blocks=new Map()
 async function put(obj){
   const raw=enc.encode(canon(obj)),cid=await rawCID(raw)
   if(raw.length>1048576)throw Error('Oversized public block')
   blocks.set(cid,raw);return cid
 }
 const root=await put({...(history.receipts?{receipts:await Promise.all(history.receipts.map(put))}:{}),schema:'join-native-history-1',profile:await put(history.profile),
    seals:await Promise.all(history.seals.map(put)),checkpoints:await Promise.all(history.checkpoints.map(put))})
 const results=await Promise.allSettled(providers.map(async base=>{
    for(const [cid,body] of blocks){
      const r=await fetch(endpoint(base)+'/ipfs/'+cid+'?format=raw',{method:'PUT',body,
         signal:AbortSignal.timeout(6500),redirect:'error',credentials:'omit'})
      if(!r.ok)throw Error('Unable to pin')
    }
 }))
 const copies=results.filter(x=>x.status==='fulfilled').length
 if(!copies)throw Error('No provider')
 if(directPeer)for(const raw of blocks.values())await directPeer.retainVerified(JSON.parse(new TextDecoder().decode(raw)))
 return {cid:root,copies}
}
// A peer hint only locates content. The reader authenticates all bytes and native seals.
async function readFromAny(providers,cid,height){
 for(const base of providers){
   try{return await fetchParts(endpoint(base),cid,height)}catch{}
 }
 throw Error('No verified provider response')
}
function subscribe(cfg){
 const hints=new Map()
 const bus=new Bus(cfg.relays,cfg.pins.chain,['notice'],(key,note)=>{
   if(!note||note.chain!==cfg.pins.chain||!Array.isArray(note.ids)||!Array.isArray(note.requests))return
   if(Number.isSafeInteger(note.height)&&note.height>=cfg.pins.height)hints.set('current',note.cid)
   for(const id of [...note.ids,...note.requests]){
     if(hints.size>32)hints.delete(hints.keys().next().value)
     hints.set(id,note.cid)
   }
 })
 bus.find=async(id,key=null,item=null,ms=90000)=>{
   const until=Date.now()+ms
   let last=0
   while(Date.now()<until){
     if(hints.has(id))return hints.get(id)
     if(Date.now()-last>5000){
       bus.send('lookup',id)
       if(key)bus.send(key,item)
       last=Date.now()
     }
     await delay(160)
   }
   throw Error('Pending')
 }
 return bus
}
