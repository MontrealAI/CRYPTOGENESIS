'use strict'
// The fragment selects a record. Authority comes only from the build.
const utf = new TextDecoder('utf-8', {fatal:true})
const sha = async raw => new Uint8Array(await crypto.subtle.digest('SHA-256',raw))
const hex = bytes => Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('')
function cid(hash) {
  let v=0, bits=0, out='b'
  const abc='abcdefghijklmnopqrstuvwxyz234567'
  for(const b of [1,85,18,32,...hash]){
    v=(v<<8)|b; bits+=8
    while(bits>=5){bits-=5;out+=abc[v>>bits&31]}
  }
  return out+(bits?abc[v<<(5-bits)&31]:'')
}
async function load(path, limit, expected) {
  const r=await fetch(path,{cache:'no-store',redirect:'error',credentials:'omit',signal:AbortSignal.timeout(45000)})
  if(!r.ok || Number(r.headers.get('Content-Length'))>limit)throw Error('unavailable')
  const raw=await r.arrayBuffer()
  if(raw.byteLength>limit)throw Error('budget')
  if(expected){
    const hash=await sha(raw)
    if((expected.length===64?hex(hash):cid(hash))!==expected)throw Error('digest')
  }
  return raw
}
function select(all, request){
  if(Object.hasOwn(all,request))return [all[request],request==='continuity'?13:request==='jobs'?8:request==='prior'?4:3]
  const match=/^receipt\/(bafkrei[a-z2-7]{52})\/([a-f0-9]{64})$/.exec(request)
  if(match){
    for(const pin of Object.values(all)){
      const at=pin.ids.indexOf(match[2])
      if(at>=0 && (pin.root===match[1] || pin.prefixes.indexOf(match[1])>=at))return [pin,at]
    }
  }
  throw Error('unknown')
}
async function run(request){
  const all=JSON.parse(utf.decode(await load('catalog.json',32768,'CATALOG_SHA')))
  const [pin,at]=select(all,request)
  const count=pin.height*(pin.kind==='jobs'?2:3)+2
  let done=0
  async function block(name){
    if(!/^bafkrei[a-z2-7]{52}$/.test(name))throw Error('cid')
    const raw=await load('blocks/'+name,1048576,name)
    postMessage({phase:'blocks',done:++done,count})
    return utf.decode(raw)
  }
  const root=JSON.parse(await block(pin.root))
  const parts={profile:await block(root.profile)}
  for(const k of ['seals','checkpoints',...(pin.kind==='jobs'?[]:['receipts'])]){
    if(root[k].length!==pin.height)throw Error('length')
    parts[k]=await Promise.all(root[k].map(block))
  }
  postMessage({phase:'engine'})
  importScripts('py/pyodide.js','pq.js')
  const py=await loadPyodide({indexURL:new URL('py/',location.href).href})
  await py.loadPackage(['sqlite3','hashlib','ssl','lzma'])
  py.unpackArchive(await load('core.zip',3000000,'61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd'),'zip')
  for(const name of ['port.py','reader.py'])py.FS.writeFile(name,new Uint8Array(await load(name,65536)))
  py.runPython('import reader')
  if(['jobs','continuity'].includes(pin.kind))py.runPython('reader.historical_jobs_only()')
  postMessage({phase:'replay',count:pin.height})
  py.globals.set('packet',JSON.stringify({pin,parts}))
  const result=JSON.parse(py.runPython('reader.decode(packet)'))
  if(result.events[at].id!==pin.ids[at])throw Error('wrong event')
  postMessage({phase:'verified',pin,at,result,count,receipts:root.receipts})
}
onmessage=({data})=>run(data).catch(error=>{
  console.error(String(error))
  postMessage({phase:error.message==='unknown'?'unknown':'failed',reason:String(error).slice(-180)})
})
