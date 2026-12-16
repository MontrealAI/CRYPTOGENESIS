// #205 successor. Acquire before signing, then authenticate the post-wait head.
// The reservation has no wallet keys and cannot authorize a payment.
let turn='', turnRoot=''
async function reserve(){
 const until=Date.now()+180000
 while(Date.now()<until){
  const r=await routes.routeFetch('/turn/'+scope,{method:'POST'})
  if(r.status===429){
   $('status').textContent=tr('Waiting for the previous request…','En attente de la demande précédente…')
   await delay(800+Math.random()*400)
   continue
  }
  allow(r.ok)
  const ticket=await r.json()
  allow(typeof ticket.turn==='string'&&/^[0-9a-f]{48}$/.test(ticket.turn)&&rawID(ticket.root))
  turn=ticket.turn;turnRoot=ticket.root
  await sync()
  allow(writable()&&turnRoot===root)
  return
 }
 throw Error('Busy')
}
async function releaseTurn(){
 const token=turn
 turn=turnRoot=''
 if(token)try{
  await routes.routeFetch('/turn/'+scope,{method:'POST',headers:{'X-TEST-Turn':token}})
 }catch{} // Expiry releases abandoned turns. Never repeat a payment automatically.
}
