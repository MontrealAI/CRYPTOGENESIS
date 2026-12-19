// A locator can accelerate fetching, never authorize spending or settlement.
// Byte and time bounds also apply to a broken or stale index.
async function locatePending(id) {
 if (!/^[0-9a-f]{64}$/.test(id)) return null
 try {
  const r=await fetch('/receipt/'+id,{credentials:'omit',redirect:'error',cache:'no-store',
    referrerPolicy:'no-referrer',signal:AbortSignal.timeout(4000)})
  const size=Number(r.headers.get('Content-Length'))
  if(r.status!==200||r.headers.has('Content-Encoding')||!Number.isInteger(size)||size<=0||size>1024)return null
  const stream=r.body.getReader(), bytes=new Uint8Array(size)
  let at=0
  for(;;){
   const {value,done}=await stream.read()
   if(done)break
   if(at+value.length>size){await stream.cancel();return null}
   bytes.set(value,at);at+=value.length
  }
  if(at!==size)return null
  const row=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes))
  if(row.chain!==cfg.pins.chain||row.id!==id||!Number.isSafeInteger(row.height)||row.height<1||!rawID(row.cid))return null
  const stats={requests:0,bytes:0}
  const block=JSON.parse(await linkedStore.proof(row.cid,stats))
  if(block.schema!=='node-native-chunk-1'||block.height!==row.height)return null
  await linkedStore.proof(block.receipts,stats)
  return row
 }catch{return null}
}

// Only called after native replay, with a payment bound to this wallet.
// Commit receipt and clear pending together, even if the tab closes mid-write.
async function finishPending(p) {
 allow(p.id===pending.id&&p.sender===view.address&&p.kind==='transfer')
 const receipt={...p,chain:cfg.pins.chain}
 await new Promise((ok,no)=>{
  const tx=db.transaction('keys','readwrite',{durability:'strict'})
  const keys=tx.objectStore('keys'),key=slot+':pending',read=keys.get(key)
  tx.oncomplete=ok
  tx.onabort=()=>no(Error('Pending request changed'))
  read.onsuccess=()=>{
   if(read.result?.id!==p.id){tx.abort();return}
   keys.put(receipt,slot+':lastPayment')
   keys.delete(key)
  }
 })
 pending=null
 showProof(p)
 say('final')
}
