const remoteRoom=new URL('../../',location.href)
async function readFromAny(providers,cid,height){
 if(providers.length!==1||providers[0]!==location.origin)throw Error('Provider mismatch')
 return fetchParts(providers[0],cid,height)
}
function subscribe(config){
 let sock,chain=config.pins.chain,stopped=false,inbox=new Map(),inflight=null
 const open=()=>{
  if(stopped||Date.now()>=config.expiry)return Promise.reject(Error('Closed'))
  if(sock?.readyState===1)return Promise.resolve()
  if(inflight)return inflight
  return inflight=new Promise((resolve,reject)=>{
   const ws=sock=new WebSocket('wss://'+location.host+'/mesh')
   const timer=setTimeout(()=>{ws.close();reject(Error('Connect timeout'))},14000)
   ws.onmessage=e=>{
    if(typeof e.data!=='string'||e.data.length>32768)return
    try{
     const r=JSON.parse(e.data)
     obj.rx+=e.data.length
     if(r.queued){obj.onqueued?.(r.queued);return}
     if(r.ready){clearTimeout(timer);resolve();return}
     if(r.chain===chain&&/^bafkrei[a-z2-7]{52}$/.test(r.cid)){
      if(r.height>=(obj.height||config.pins.height)){obj.height=r.height;inbox.set('current',r.cid)}
      for(const id of [...r.ids,...r.requests])inbox.set(id,r.cid)
     }
    }catch{}
   }
   ws.onclose=()=>{clearTimeout(timer);reject(Error('Closed'))}
   ws.onerror=()=>reject(Error('Socket error'))
  }).finally(()=>{inflight=null})
 }
 const obj={rx:0,tx:0,connected:open,close(){stopped=true;sock?.close()},
 send(key,item){if(key==='intent')this.stored=item},
 async find(id,key,item,ms=180000,head=null){
  if(id!=='current'&&!/^[a-f0-9]{64}$/.test(id))throw Error('Transaction mismatch')
  if(id==="current")inbox.delete(id)
  let last=0,sentOn=null,lookup=false,retryAfter=0
  const until=Math.min(config.expiry,Date.now()+Math.max(ms,35000))
  while(!stopped&&Date.now()<until){
   if(inbox.has(id))return inbox.get(id)
   if(head&&inbox.has('current')&&inbox.get('current')!==head)return inbox.get('current')
   if(Date.now()-last>=2200){
    try{
     await open()
     const submit=item&&(sentOn!==sock||Date.now()>=retryAfter)
     const raw=JSON.stringify(submit?{id,key,item}:{id:head&&lookup?'current':id})
     sock.send(raw);if(submit)retryAfter=Date.now()+12000;obj.tx+=raw.length;sentOn=sock;lookup=!lookup;last=Date.now()
    }catch{if(sock?.readyState===1)sock.close();await delay(900)}
   }
   await delay(120)
  }
  throw Error('Pending')
 }}
 return obj
}
