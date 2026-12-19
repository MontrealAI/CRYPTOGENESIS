importScripts('py/pyodide.js','pq.js','journal.js')
const ready=(async()=>{
  const py=await loadPyodide({indexURL:new URL('py/',location.href).href})
  await py.loadPackage(['sqlite3','hashlib','ssl','lzma'])
  const core=await(await fetch('core.zip')).arrayBuffer()
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',core)),b=>b.toString(16).padStart(2,'0')).join('')
  if(hash!=='4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380') throw Error('Core digest')
  py.unpackArchive(core,'zip')
  py.runPython(await(await fetch('port.py')).text())
  py.runPython(await(await fetch('field.py')).text())
  return py
})()
let failed=false, release, guard
onmessage=async ({data})=>{
  try{
    if(failed)throw Error('Worker stopped')
    if(['seat','enroll_role'].includes(data[0])){
      await new Promise((resolve,reject)=>navigator.locks.request('JOIN-native-'+data[1],{ifAvailable:true},lock=>{
        if(!lock)return reject(Error('Seat busy'))
        return new Promise(done=>{release=done;resolve()})
      }).catch(reject))
      guard=await journal(data[1])
    }
    const py=await ready
    if(data[0]==='unlock'){
      if(globalThis.walletSeeds||guard)throw Error('Already open')
      const [_,secret,chain]=data
      const enc=new TextEncoder()
      const material=await crypto.subtle.importKey('raw',secret,'HKDF',false,['deriveBits'])
      secret.fill(0)
      globalThis.walletSeeds=new Map()
      for(const [name,n] of [['ml-dsa-65',32],['slh-dsa-sha2-128f',48]]){
        const bytes=await crypto.subtle.deriveBits({name:'HKDF',hash:'SHA-256',salt:enc.encode(chain),info:enc.encode('JOIN-1 / valueless TEST / wallet 1 / '+name)},material,n*8)
        walletSeeds.set(name,new Uint8Array(bytes))
      }
      postMessage({result:true})
      return
    }

    if(guard)await guard.check()
    py.globals.set('request', JSON.stringify(data))
    const result=py.runPython('json.dumps(dispatch(*json.loads(request)))')
    if(guard)await guard.save(py)
    postMessage({result:JSON.parse(result)})
  }catch(e){failed=true;postMessage({error:String(e)})}
}
