// Signed routing fixture using recorded public CIDs. No HTTP, peers, signers or chain.
import {readFileSync} from 'node:fs'
import {generateKeyPairSync,sign,createHash,webcrypto} from 'node:crypto'
import assert from 'node:assert/strict'
import vm from 'node:vm'
import {check} from './route_check.mjs'
const [node,app]=process.argv.slice(2)
const src=name=>readFileSync(app+'/'+name,'utf8')
const {pins}=JSON.parse(readFileSync(node+'/h13.json'))
const site='https://participant.invalid', gateway='https://b.invalid', mirror='https://c.invalid',
 bootstrap='https://survivor.invalid', original='https://a.invalid'
const {privateKey,publicKey}=generateKeyPairSync('ed25519')
const hash=b=>createHash('sha256').update(b).digest('hex')
const c=vm.createContext({TextEncoder,TextDecoder,URL,URLSearchParams,Response,AbortSignal,crypto:webcrypto,atob,
  location:{origin:site,search:''},navigator:{locks:{request:(_,fn)=>fn()}},
  localStorage:{getItem:()=>null,setItem(){}},document:{getElementById:()=>({}),addEventListener(){}},
  window:{addEventListener(){}},setInterval(){},directPeer:null})
const run=s=>vm.runInContext(s,c)
run(src('network.js')+'\n'+src('room.js')+'\n'+src('mesh.js'))
const canon=x=>Buffer.from(run('canon('+JSON.stringify(x)+')'))
const s={pins,source:'e555d866a85fbebf918fcf0761ec62bbf0dba388',launch:'pq-only-valueless-v1',
 rounds:'standard-dual-pq-rounds-v2',providers:[site],relays:[site],direct:false,ice:[],purpose:'continuous-test'}
const room=hash(canon(s))
const trust=canon({schema:'join-trust-1',session:s,minimum:1,bootstrap:[original,bootstrap],
 key:Buffer.from(publicKey.export({format:'jwk'}).x,'base64url').toString('base64')})
const ticket=(changes={})=>{
 const body={schema:'join-routes-1',room,chain:pins.chain,version:1,issued:Date.now()-2000,expires:Date.now()+300000,
  height:1,root:pins.cid,proofs:[mirror,gateway],gateways:[original,gateway],signals:[],...changes}
 return {body,signature:sign(null,canon(body),privateKey).toString('base64')}
}
const surviving={site,bootstrap,gateway,mirror}
const verify=(d,session=canon(s),p=hash(trust),hosts=surviving)=>check(node,trust,p,d,session,hosts)
const route=ticket()
await verify(route)
const refusals=[
 verify(ticket({proofs:[mirror]})),verify(ticket({node:{routes:[]}})),verify(ticket({gateways:[original]})),
 verify(ticket({expires:Date.now()-1})),verify(route,canon({...s,providers:[gateway]})),
 verify(route,canon(s),'0'.repeat(64)),verify(route,canon(s),hash(trust),{...surviving,bootstrap:site})]
await Promise.all(refusals.map(p=>assert.rejects(p)))
// Exercise the exact browser discovery adapter with signed, offline responses.
const store=new Map()
c.localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)}
c.location.search='?net='+hash(trust)
let mirrorReads=0,turnCalls=0,postCalls=0
c.fetch=async (u,opt)=>{
 if(u==='/trust.json')return new Response(trust)
 if(u.startsWith(original))throw Error('Absent original')
 if(u===bootstrap+'/routes.json')return Response.json(route)
 if(u===mirror+'/ipfs/'+pins.cid+'?format=raw') {
  mirrorReads++
  return new Response(readFileSync(node+'/h13/'+pins.cid))
 }
 if(u===gateway+'/feed/'+room)return Response.json({closed:false,online:3,beat:Date.now(),until:Date.now()+20000,
  entries:[{height:1,cid:pins.cid,chain:pins.chain}]})
 if(u===gateway+'/turn/'+room){
  if(++turnCalls===1)return new Response(null,{status:429})
  if(opt.headers?.['X-TEST-Turn'])return new Response(null,{status:204})
  return Response.json({turn:'a'.repeat(48),root:pins.cid})
 }
 if(u===gateway+'/submit/'+room){
  postCalls++
  assert.equal(opt.headers['X-TEST-Turn'],'a'.repeat(48))
  throw Error('Uncertain reply')
 }
 throw Error('Unexpected request')
}
run(src('discovery.js'))
await run('routes.init()')
await run("jsonRead('/feed/'+routes.status().room)")
const phone=src('phone.js')
run('const scope=routes.status().room, root='+JSON.stringify(pins.cid)+
 ', allow=v=>{if(!v)throw Error()}, $=()=>({}), tr=s=>s, delay=async()=>{}, sync=async()=>{}, writable=()=>true;'+
 phone.slice(phone.indexOf("let turn=''"),phone.indexOf("boot().catch(")))
await run('reserve()')
assert.equal(turnCalls,2)
await assert.rejects(run("subscribe({}).find('request-id','request',{},5)"))
assert.equal(postCalls,1)
await run('releaseTurn()')
assert.equal(turnCalls,3)
assert.equal(mirrorReads,1)
console.log(JSON.stringify({scope:'Offline signed configuration and transport only',refusals:refusals.length,
 recordedRoot:pins.cid,mirrorReads,busyThenReserved:true,uncertainSubmissionCalls:postCalls}))

import {compare} from './edges.mjs'
function allocator(split){
 const owners=new Map()
 return async (url,opts)=>{
  const origin=new URL(url).origin
  const id=split?origin:room
  const token=opts.headers['X-TEST-Turn']
  const headers={'Access-Control-Allow-Origin':site}
  if(token&&token===owners.get(id)){
   owners.delete(id)
   return new Response(null,{status:204,headers})
  }
  if(owners.has(id))return new Response(null,{status:429,headers})
  const turn=hash(url).slice(0,48)
  owners.set(id,turn)
  return Response.json({turn},{headers})
 }
}
const checked=await compare(route.body.gateways,site,room,allocator(false))
assert.equal(checked.directionalChecks,2)
await assert.rejects(compare(route.body.gateways,site,room,allocator(true)),/not exclusive/)
console.log(JSON.stringify({...checked,scope:'Offline contract only',splitAllocatorRefused:true}))
