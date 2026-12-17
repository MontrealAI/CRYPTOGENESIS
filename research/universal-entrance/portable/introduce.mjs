// Only call from a trusted installation with an independently pinned operator record.
// A copied link is a locator. Verify the file locally before opening.
import {check,cid,recover,gateway} from '../core.mjs'
export const root='bafkreiaphebspeapfayjiqpxxgk22tbp7agt5appa5xnpdy2cp4rv5unxi'
export const history='bafkreidr4y6r7bisjpzagavnwgarobwhsw6v6nilhi3ikj3iuzv75jboh4'
export function introductions(data,policy,now){
 check(data instanceof Uint8Array && data.length<=4096 && cid(data)===policy.pin,'introduction pin')
 const doc=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data))
 check(doc.history===history && doc.root===root && doc.version===1 &&
    Number.isSafeInteger(now) && Number.isSafeInteger(doc.from) &&
    Number.isSafeInteger(doc.until) && doc.from<=now && now<doc.until,'identity or deadline')
 check(Array.isArray(doc.origins)&&doc.origins.length>0&&doc.origins.length<=8,'origin count')
 return doc.origins.map(origin=>{
   check(typeof origin==='string' && /^https:\/\/(?:[0-9.]+|\[[a-f0-9:]+\])$/.test(origin) &&
     new URL(origin).origin===origin && policy.allowed.includes(origin),'unapproved IP')
   return {origin,link:origin+'/SOVEREIGN-Portable-TEST.html#'+root}
 })
}
export async function retrieve(data,policy,now=Date.now){
 const routes=introductions(data,policy,now())
 const result=await recover(root,routes.map(r=>gateway(r.origin)),10<<20)
 introductions(data,policy,now())
 return result.files
}
