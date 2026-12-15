async function jsonRead(path){
 const response=await fetch(path,{cache:'no-store',credentials:'omit',redirect:'error',signal:AbortSignal.timeout(12000)})
 if(!response.ok)throw Error('Offline')
 return response.json()
}
function subscribe(config){
 let closed=false
 const channel={rx:0,tx:0,close(){closed=true},async find(id,key,item,ms,head){
  const until=Math.min(config.expiry,Date.now()+ms)
  if(item){
   const raw=JSON.stringify({id,key,item})
   channel.tx+=raw.length
   const r=await fetch('/submit/'+scope,{method:'POST',body:raw,headers:{'Content-Type':'application/json'},credentials:'omit',redirect:'error',signal:AbortSignal.timeout(16000)})
   if(!r.ok)throw Error('Pending')
   channel.onqueued?.(id)
  }
  while(!closed&&Date.now()<until){
   const data=await jsonRead('/feed/'+scope)
   channel.rx+=JSON.stringify(data).length
   const current=data.entries.at(-1).cid
   if(id==='current'||data.entries.some(x=>x.ids.includes(id)||x.requests.includes(id))||(head&&head!==current))return current
   await delay(1600)
  }
  throw Error('Pending')
 }}
 return channel
}
