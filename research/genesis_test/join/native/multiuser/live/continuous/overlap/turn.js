// The turn expires. It can only delay submission. Native verification is unchanged.
let turn=''
async function reserve(){
 const until=Date.now()+180000
 while(Date.now()<until){
  const r=await fetch(api+'/turn/'+scope,{method:'POST',redirect:'error',
   credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(8000)})
  if(r.status===429){
   $('status').textContent=tr('Waiting to sign…','En attente de signature…')
   await delay(800+Math.random()*400)
   continue
  }
  allow(r.ok)
  const ticket=(await r.json()).turn
  allow(typeof ticket==='string'&&/^[0-9a-f]{48}$/.test(ticket))
  turn=ticket
  return
 }
 throw Error('Busy')
}
async function releaseTurn(){
 const token=turn
 turn=''
 if(token)try{
  await fetch(api+'/turn/'+scope,{method:'POST',headers:{'X-TEST-Turn':token},
   credentials:'omit',redirect:'error',signal:AbortSignal.timeout(3000)})
 }catch{} // Expiry frees abandoned reservations. Never resubmit on a timeout.
}
