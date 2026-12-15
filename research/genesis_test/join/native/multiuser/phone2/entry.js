'use strict'
let capability=location.hash.slice(1)
if(capability)history.replaceState(null,'',location.pathname)
async function enterSession(){
 const qa=capability==='check'
 if(qa){
  const secret=await hex(crypto.getRandomValues(new Uint8Array(32)))
  msg.textContent='Preflight · '+await hex(new TextEncoder().encode(secret))
  for(let i=0;i<100;i++){
   const res=await fetch('/enter',{method:'POST',body:'collect.'+secret,cache:'no-store',redirect:'error'})
   if(res.status===200){capability=await res.text();break}
   if(res.status!==204)throw Error('Closed')
   await new Promise(ok=>setTimeout(ok,2500))
  }
 }
 const r=await fetch('/enter',{method:'POST',headers:{'Content-Type':'text/plain'},body:capability,credentials:'same-origin',cache:'no-store',redirect:'error'})
 if(!r.ok){phase=r.status;throw Error('No active invitation')}
 if(capability.startsWith('j.'))sessionStorage.setItem('join-wallet',qa?await hex(new TextEncoder().encode(capability)):'primary')
 capability=''
 return r.json()
}
