// Authorized private staging only, while all gateways are available and idle.
// No wallet, signed action, offer, spend or write to the ledger.
import {readFile} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'
import {check} from './route_check.mjs'

export async function compare(gateways,site,room,request=fetch){
 const call=async(base,key)=>{
  const headers={Origin:site}
  if(key)headers['X-TEST-Turn']=key
  const r=await request(base+'/turn/'+room,{method:'POST',credentials:'omit',redirect:'error',
      cache:'no-store',headers,signal:AbortSignal.timeout(5000)})
  if(r.headers.get('Access-Control-Allow-Origin')!==site)throw Error('Origin')
  if(r.status===200){
   let size=0,parts=[]
   for await(const b of r.body){
    if((size+=b.length)>512)throw Error('Reservation size')
    parts.push(b)
   }
   const {turn}=JSON.parse(Buffer.concat(parts))
   if(!/^[a-f0-9]{48}$/.test(turn))throw Error('Reservation')
   return turn
  }
  await r.body?.cancel()
  return r.status
 }
 for(const base of gateways){
  const token=await call(base)
  if(typeof token!=='string')throw Error('Cannot reserve')
  try{
   for(const other of gateways.filter(s=>s!==base)){
    const r=await call(other)
    if(typeof r==='string')await call(other,r)
    if(r!==429)throw Error('Reservations are not exclusive')
   }
  }finally{
   if(await call(base,token)!==204)throw Error('Release unconfirmed')
  }
 }
 return {gateways:gateways.length,directionalChecks:gateways.length*(gateways.length-1),
         ledgerSubmissions:0,scope:'Reservation exclusion only'}
}

if(import.meta.url===pathToFileURL(process.argv[1]).href){
 try{
  const [mode,node,dir,pin]=process.argv.slice(2)
  if(mode!=='--private-idle-window')throw Error()
  const read=name=>readFile(dir+'/'+name)
  const d=JSON.parse(await read('routes.json')),sites=JSON.parse(await read('survivors.json'))
  const {room}=await check(node,await read('trust.json'),pin,d,await read('session.json'),sites)
  console.log(JSON.stringify(await compare(d.body.gateways,sites.site,room)))
 }catch{console.error('HOLD · reservation exclusion unproven');process.exitCode=1}
}
