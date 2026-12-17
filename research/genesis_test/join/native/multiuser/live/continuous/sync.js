async function refreshLease(){
 const f=await jsonRead('/feed/'+scope)
 allow(health(f,Date.now())==='ready')
 cfg.expiry=f.until
 return f
}
async function sync(){
 const f=await refreshLease(),cid=f.entries.at(-1).cid
 const prior=await store('anchor')
 const bundle=await credential(f)
 if(cid!==root||prior?.height!==view?.height){
  const next=await worker('sync_current',await read(cid),cfg.pins,prior,bundle)
  allow(next.height===f.entries.length)
  await store('anchor',{height:next.height,tip:next.tip})
  root=cid;view=next
 }else await worker('renew_room',bundle)
