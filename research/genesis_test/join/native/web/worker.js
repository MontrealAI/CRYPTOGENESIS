importScripts('py/pyodide.js','pq.js','journal.js')
const ready=(async()=>{
  const py=await loadPyodide({indexURL:new URL('py/',location.href).href})
  await py.loadPackage(['sqlite3','hashlib','ssl','lzma'])
  const core=await(await fetch('core.zip')).arrayBuffer()
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',core)),b=>b.toString(16).padStart(2,'0')).join('')
  if(hash!=='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd') throw Error('Core digest')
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
    if(guard)await guard.check()
    py.globals.set('request', JSON.stringify(data))
    const result=py.runPython('json.dumps(dispatch(*json.loads(request)))')
    if(guard)await guard.save(py)
    postMessage({result:JSON.parse(result)})
  }catch(e){failed=true;postMessage({error:String(e)})}
}
