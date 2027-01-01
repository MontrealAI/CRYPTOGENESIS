// All authority derives from the built-in profile and the dual-family verifier.
// A source can provide bytes. No source chooses another destination or changes the chain.
const defaultSites=[
 {kind:'range',url:'https://montrealai.github.io/CRYPTOGENESIS/test-y/TEST-Y-H15.zip',tag:'pages'},
 {kind:'records',url:'https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/e182f87cda44834c68e74d972fd1a9135703f575/docs/test-y/ledger/',tag:'git'}
]
const hex=s=>new Uint8Array(s.match(/../g).map(x=>parseInt(x,16)))
function cid(hash) {
 const alphabet='abcdefghijklmnopqrstuvwxyz234567'
 let out='b',acc=0,n=0
 for(const b of hex('01551220'+hash)){
  acc=acc*256+b;n+=8
  while(n>=5){n-=5;out+=alphabet[(acc>>n)&31];acc&=(1<<n)-1}
 }
 return n?out+alphabet[acc<<(5-n)]:out
}
function shell(){
 const out=new Uint8Array(pin.bytes)
 for(const [offset,b64] of zipFrame) out.set(Uint8Array.from(atob(b64),x=>x.charCodeAt(0)),offset)
 return out
}
const untrusted=async (url,range,size,signal,charge)=>{
 const h=range?{Range:'bytes='+range}:{}
 const r=await fetch(url,{headers:h,cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',
  redirect:'error',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
 let stream
 try{
  accept(r.status===(range?206:200))
  const cr=r.headers.get('content-range')
  if(range&&cr!==null)accept(cr==='bytes '+range+'/'+pin.bytes)
  let at=0;const out=new Uint8Array(size)
  stream=r.body.getReader()
  while(true){
   const {done,value}=await stream.read()
   if(done)break
   charge(value.length);accept(at+value.length<=size)
   out.set(value,at);at+=value.length
  }
  accept(at===size);return out
 }finally{if(stream)await stream.cancel().catch(()=>{});else if(r.body)await r.body.cancel().catch(()=>{})}
}
async function synchronize({sources,store,signal,progress,verified,offline}){
 const whole=shell(),pending=[],sourcesUsed=new Set(),bad=new Set()
 const stats={count:0,received:0,refused:0,reused:0,requests:0,invalidLocal:0,readOnly:false,routes:[]}
 const emit=(phase)=>progress({...stats,phase,routes:[...sourcesUsed].sort()})
 const charge=n=>{stats.received+=n;accept(stats.received<=pin.bytes*3)}
 async function keep(hash,data){try{await store.write(hash,data)}catch{stats.readOnly=true}}
 for(const [i,row] of pin.files.entries()){
  signal.throwIfAborted()
  const [name,at,size,hash]=row
  let data=offline?.subarray(at,at+size)
  if(!offline){
   try{data=await store.read(hash,size)}catch{stats.invalidLocal++}
  }
  if(data&&data.length===size&&await sum(data)===hash){
   whole.set(data,at);stats.count++;if(!offline)stats.reused++
  }else{if(data)stats.invalidLocal++;accept(!offline);pending.push([i,name,at,size,hash])}
 }
 emit('records')
 async function task(){
  while(pending.length){
   signal.throwIfAborted()
   const [i,name,at,size,hash]=pending.shift()
   let found=false
   for(let step=0;step<sources.length;step++){
    const source=sources[(i+step)%sources.length]
    if(bad.has(source.tag))continue
    signal.throwIfAborted();accept(stats.received<=pin.bytes*3)
    const range=source.kind==='range'?at+'-'+(at+size-1):null
    let bytes
    try{
     stats.requests++
     bytes=await untrusted(source.url+(range?'':source.kind==='ipfs'?cid(hash):name),range,size,signal,charge)
     accept(await sum(bytes)===hash)
    }catch{stats.refused++;bad.add(source.tag);continue}
    signal.throwIfAborted();whole.set(bytes,at);await keep(hash,bytes)
    sourcesUsed.add(source.tag);stats.count++;found=true;emit('records');break
   }
   if(!found)throw Error('route')
  }
 }
 if(offline)accept(await sum(offline)===pin.sha256)
 const settled=await Promise.allSettled(Array.from({length:Math.min(4,pending.length)},task))
 signal.throwIfAborted()
 if(settled.some(x=>x.status==='rejected')){emit('hold');throw Error('route')}
 accept(stats.count===31);emit('signatures')
 const v=await inspect(whole)
 signal.throwIfAborted()
 if(offline)for(const [,at,n,h] of pin.files)await keep(h,whole.slice(at,at+n))
 stats.routes=[...sourcesUsed].sort()
 await verified(whole,v,stats)
 return {...v,transport:stats}
}
