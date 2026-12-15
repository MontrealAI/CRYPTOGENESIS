// Loopback transport exercise. No signing, transaction interpretation or ordering on the relay.
async function socket(url){
 const ws=new WebSocket(url), queue=[]
 let count=0
 ws.onmessage=e=>{count+=e.data.length;queue.push(JSON.parse(e.data))}
 await new Promise((ok,no)=>{ws.onopen=ok;ws.onerror=()=>no(Error('Relay unavailable'))})
 return {
   send:(kind,data)=>ws.send(JSON.stringify([kind,data])),
   close:()=>ws.close(),
   bytes:()=>count,
   take:async (kind,n=1)=>{
     const until=Date.now()+120000
     for(;;){
       const hits=queue.filter(x=>x[0]===kind)
       if(hits.length>=n){
         for(const hit of hits)queue.splice(queue.indexOf(hit),1)
         return n===1?hits[0][1]:hits.map(x=>x[1])
       }
       if(ws.readyState!==1||Date.now()>until)throw Error('Relay interrupted '+kind)
       await delay(25)
     }
   }
 }
}
async function rawCID(buffer){
 const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',buffer))
 const abc="abcdefghijklmnopqrstuvwxyz234567"
 let bits=0,v=0,out="b"
 for(const byte of [1,85,18,32,...hash]){
   v=(v<<8)|byte;bits+=8
   while(bits>=5){bits-=5;out+=abc[v>>bits&31]}
 }
 return out+(bits?abc[v<<(5-bits)&31]:"")
}
async function recover(reader,base,pins){
 let bytes=0
 async function get(cid){
   if(!/^bafkrei[a-z2-7]{52}$/.test(cid))throw Error('Invalid CID')
   const r=await fetch(base+'/ipfs/'+cid+'?format=raw',{cache:'no-store',redirect:'error',credentials:'omit'})
   if(!r.ok)throw Error('Missing IPFS block')
   const raw=await r.arrayBuffer()
   if(raw.byteLength>1048576||await rawCID(raw)!==cid)throw Error('CID mismatch')
   bytes+=raw.byteLength
   return new TextDecoder('utf-8',{fatal:true}).decode(raw)
 }
 const start=performance.now(), root=JSON.parse(await get(pins.cid))
 if(root.schema!=='join-native-history-1'||root.seals.length!==pins.height||
     root.checkpoints.length!==pins.height)throw Error('Manifest')
 const profile=await get(root.profile)
 const seals=await Promise.all(root.seals.map(get)),checkpoints=await Promise.all(root.checkpoints.map(get))
 const rows=await reader('recover',{profile,seals,checkpoints},pins)
 return {rows,bytes,ms:Math.round(performance.now()-start)}
}
async function newcomer(base,pins){
 const reader=role()
 const recovered=await recover(reader,base,pins)
 const channel=await socket(base.replace('http','ws')+'/mesh')
 try{
   channel.send('policy',await reader('create'))
   const body=await channel.take('offer')
   channel.send('consent',await reader('consent',body))
   const [registration,seal,cp]=await channel.take('funded')
   const funded=await reader('include',seal,cp,registration)
   const payment=await reader('send')
   channel.send('payment',payment)
   const [last,proof]=await channel.take('settled')
   const result=await reader('include',last,proof,payment)
   return {recovered,funded,result,bytes:channel.bytes()}
 }finally{channel.close();reader.close()}
}
