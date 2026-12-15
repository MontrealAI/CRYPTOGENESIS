function role(){
  const w = new Worker('worker.js')
  let busy=false
  const call=(...args)=>new Promise((resolve,reject)=>{
    if(busy)return reject(Error('Busy'))
    busy=true
    w.onerror=e=>reject(Error(e.message))
    w.onmessage=({data})=>{
      busy=false
      if(data.error)reject(Error(data.error))
      else resolve(data.result)
    }
    w.postMessage(args)
  })
  call.close=()=>w.terminate()
  return call
}
const delay = ms=>new Promise(resolve=>setTimeout(resolve,ms))
