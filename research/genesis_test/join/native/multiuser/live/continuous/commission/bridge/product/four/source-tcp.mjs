// Exact pinned @libp2p/tcp 11.0.35 source binding. No socket or OS change on import.
import { networkInterfaces } from 'node:os'
import { tcp } from '@libp2p/tcp'
function need (ok){if(!ok)throw Error('Expected locally assigned role IPv4')}
export function requireSourceAddress ({profile,source,approvedSource}){
  need(typeof source==='string'&&source===approvedSource)
  const part=source.split('.').map(Number)
  need(part.length===4&&part.join('.')===source&&part.every(n=>Number.isInteger(n)&&n>=0&&n<=255))
  if(profile==='loopback-review'){
    need(part[0]===127&&part[1]===0&&part[2]===0&&part[3]>=1&&part[3]<=254)
    return source
  }
  need(profile==='private-overlay'&&(part[0]===10||
    (part[0]===172&&part[1]>=16&&part[1]<=31)||(part[0]===192&&part[1]===168)))
  let assigned=false
  try { assigned=Object.values(networkInterfaces()).flat().some(a=>a?.family==='IPv4'&&a.address===source&&!a.internal) }
  catch {}
  need(assigned)
  return source
}
export function boundDialOptions(fixed,options){
  if(options?.localAddress!=null&&options.localAddress!==fixed)
    throw Error('Per-dial source override refused')
  return {...options,localAddress:fixed}
}
export function sourceBoundTcp ({profile,source,approvedSource}){
  const fixed=requireSourceAddress({profile,source,approvedSource})
  return components=>{
    const transport=tcp({dialOpts:{localAddress:fixed}})(components)
    const dial=transport.dial.bind(transport)
    Object.defineProperty(transport,'dial',{value:(address,options)=>{
      requireSourceAddress({profile,source:fixed,approvedSource})
      return dial(address,boundDialOptions(fixed,options))
    }})
    return transport
  }
}
