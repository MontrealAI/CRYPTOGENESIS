// Offline only. Use the installed, authenticated station1 directory as the first argument.
import {readFile} from 'node:fs/promises'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
const hash = b=>createHash('sha256').update(b).digest('hex')
function requireCheck(ok){if(!ok)throw Error('Configuration refused')}

export async function check(node, trust, pin, signed, session, survivors){
 const root=resolve(node,'research/genesis_test/join/native/multiuser/live/continuous/mesh')
 const {authenticate,binding,bases,canon}=await import(pathToFileURL(root+'/field/routes.mjs'))
 const t=binding(trust,pin)
 const {site,bootstrap,gateway,mirror}=survivors
 bases([site]);bases([bootstrap]);bases([mirror,gateway],2)
 requireCheck(site===t.origin&&t.bootstrap.includes(bootstrap)&&hash(session)===t.room)
 const s=JSON.parse(session)
 requireCheck(s.source==='e555d866a85fbebf918fcf0761ec62bbf0dba388'&&s.direct===false&&
   JSON.stringify(canon(s))===session.toString())
 const d=authenticate(t,signed)
 // The C observer alone cannot serve B's detached witness renewals.
 requireCheck(d.gateways.length>=2&&d.gateways.includes(gateway)&&d.proofs[0]===mirror&&
   d.proofs.includes(gateway)&&!d.gateways.includes(mirror)&&!('node' in d))
 return {room:t.room,trust:pin,route:hash(JSON.stringify(canon(signed))),version:d.version,
   height:d.height,root:d.root,chain:t.pins.chain}
}

if(import.meta.url===pathToFileURL(process.argv[1]).href){
 try{
  const [node,dir,pin]=process.argv.slice(2)
  const read=async name=>{
   const b=await readFile(resolve(dir,name))
   requireCheck(b.length<=16384)
   return b
  }
  const data=await check(node,await read('trust.json'),pin,JSON.parse(await read('routes.json')),
   await read('session.json'),JSON.parse(await read('survivors.json')))
  console.log(JSON.stringify({scope:'Route consistency only',admission:false,...data}))
 }catch{console.error('HOLD · check independent pin, room, signed routes, expiry and survivors');process.exitCode=1}
}
