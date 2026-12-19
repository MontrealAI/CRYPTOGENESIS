// Feed only the pinned historical document. Never unlock or submit from this worker.
async function nativeHistory({profile,pins,target,rows}, receipts, progress) {
  const worker=new Worker('/native/worker.js')
  const call=(...args)=>new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(Error('Replay timeout')),90000)
    worker.onmessage=({data})=>{
      clearTimeout(timer)
      if(data.error) reject(Error(data.error))
      else resolve(data.result)
    }
    worker.onerror=e=>{clearTimeout(timer);reject(Error(e.message))}
    worker.postMessage(args)
  })
  try {
    await call('linked_begin',JSON.stringify(profile),pins,false,null)
    const tip=await call('linked_tip',rows.at(-1).checkpoints,rows.length)
    if(tip!==target.tip) throw Error('Wrong checkpoint')
    for(const [i,row] of rows.entries()){
      const batch=[row.seals,row.checkpoints,row.receipts].map(v=>JSON.stringify(v))
      const step=await call('linked_step',batch)
      if(step.height!==i+1||step.events.length!==1||
         step.events[0].txid!==receipts[i].tx||step.tip!==row.checkpoints.statement.block_id)
        throw Error('Native settlement mismatch')
      progress(i+1,rows.length)
    }
    const end=await call('linked_end')
    if(end.height!==rows.length||end.tip!==target.tip||end.enabled!==false)
      throw Error('Incomplete native history')
  } finally {worker.terminate()}
}
