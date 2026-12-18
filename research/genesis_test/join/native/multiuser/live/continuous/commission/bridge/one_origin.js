async function checked(path,size,hash){
 const res=await fetch(path,{credentials:'omit',cache:'no-store',redirect:'error',mode:'same-origin',
  headers:{'X-Sovereign-Reader':'archive-2'},signal:AbortSignal.timeout(45000)})
 if(res.status!==200||Number(res.headers.get('content-length'))!==size||
    res.headers.get('content-type')!=='application/octet-stream')throw Error('Unavailable')
 const data=new Uint8Array(size), reader=res.body.getReader()
 let pos=0
 for(;;){
  const {done,value}=await reader.read()
  if(done)break
  if(pos+value.length>size){await reader.cancel();throw Error('Too long')}
  data.set(value,pos);pos+=value.length
 }
 await verifyDigest(data,hash)
 if(pos!==size)throw Error('Incomplete')
 return data
}
async function verifyDigest(data,hash){
 const bytes=new Uint8Array(await crypto.subtle.digest('SHA-256',data))
 if(Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('')!==hash)throw Error('Changed')
}
async function unpack(){
 const [index,len,hash]=spec
 const packed=await checked('/app.bin',len,hash)
 const stream=new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))
 const data=new Uint8Array(await new Response(stream).arrayBuffer())
 const files=Object.create(null),transfers=[data.buffer]
 let pos=0
 for(const [path,size,pin] of index){
  if(path.startsWith('/ipfs/'))continue
  files[path]=data.subarray(pos,pos+size)
  await verifyDigest(files[path],pin)
  pos+=size
 }
 if(pos!==data.length)throw Error('Unexpected inventory')
 for(const [path,size,pin] of index){
  if(!path.startsWith('/ipfs/'))continue
  files[path]=await checked(path+'?format=raw',size,pin)
  transfers.push(files[path].buffer)
 }
 const url=URL.createObjectURL(new Blob([files['/verify.js']],{type:'text/javascript'}))
 try{
  const w=new Worker(url)
  w.postMessage(files,transfers)
  return w
 }finally{URL.revokeObjectURL(url)}
}
