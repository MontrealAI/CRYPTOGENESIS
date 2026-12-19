// Archive only. Neither a missing transaction nor a tip is authority to retry.
async function traceTransfer(target,pending){
 check(/^[a-f0-9]{64}$/.test(pending))
 check(target.chain===config.start.chain && Number.isSafeInteger(target.height) &&
   target.height>0 && target.height<=64)
 const headers=[]
 let key=target.root
 for(let height=target.height;height>0;height--){
  const chunk=await block(key)
  check(chunk.schema==='node-native-chunk-1' && chunk.height===height && chunk.profile===config.profileCID)
  headers.push(chunk)
  key=chunk.previous
 }
 check(key===null)
 let found=null,last=null
 for(const h of headers.reverse()){
  const [seal,cp,receipts]=await Promise.all([h.seals,h.checkpoints,h.receipts].map(block))
  check(receipts.length===1)
  last=call('checkblock(v)',{seal,cp,receipt:receipts[0]})
  if(last.id===pending){check(!found);found=last}
 }
 check(last.tip===target.tip&&last.height===target.height)
 return {found,last}
}
