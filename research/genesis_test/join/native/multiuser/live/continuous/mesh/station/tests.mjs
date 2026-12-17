import test from 'node:test'
import assert from 'node:assert/strict'
import { generateKeyPairSync,sign } from 'node:crypto'
import { readFile,rm,mkdtemp,writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { execFileSync } from 'node:child_process'
import { mkdir,readdir } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import { protocol,read,start } from '../peer.mjs'
import { bytes } from '../sync.mjs'
import { binding,hash,canon } from '../field/routes.mjs'
import { share } from '../field/transport.mjs'
import { fetcher } from '../field/field.mjs'
import { discovery,cycle,inspect,boundary } from './station.mjs'

const base=process.env.FIELD_BASE
const {pins,root}=JSON.parse(await readFile(base+'/h13.json'))
const m=JSON.parse(await read(base+'/h13',root))
const {privateKey,publicKey}=generateKeyPairSync('ed25519')
const addr='https://entry.invalid'
const doc=bytes({schema:'join-trust-1',session:{purpose:'continuous-test',pins,providers:[addr],
  relays:[addr],launch:'pq-only-valueless-v1',rounds:'standard-dual-pq-rounds-v2'},
  key:Buffer.from(publicKey.export({format:'jwk'}).x,'base64url').toString('base64'),
  minimum:2,bootstrap:['https://a.invalid','https://b.invalid']})
const t=binding(doc,hash(doc))
const now=Date.now()
function ticket(changes={}) {
  const body={schema:'join-routes-1',chain:pins.chain,room:t.room,version:3,root,height:13,
    issued:now-10,expires:now+300000,gateways:['https://g.invalid'],proofs:['https://p.invalid'],signals:[],...changes}
  return {body,signature:sign(null,bytes(canon(body)),privateKey).toString('base64')}
}
async function temp(t) {
  const dir=await mkdtemp(tmpdir()+'/node-package-')
  t.after(()=>rm(dir,{recursive:true,force:true}))
  return dir
}
const nextBootstrap=['https://c.invalid','https://d.invalid']
test('replacement sources, operator policy and protocol',()=>{
 const {body}=ticket({nextBootstrap,node:{protocol,routes:[]}})
 assert.deepEqual(discovery(t,body),{sources:[...t.bootstrap,...nextBootstrap],config:null})
 assert.throws(()=>discovery(t,{...body,nextBootstrap:[addr]}))
 assert.throws(()=>discovery(t,{...body,node:{protocol:'unknown',routes:[]}}))
 assert.throws(()=>discovery(t,body,{allowed:['127.0.0.1']}))
})
test('partial fetch, directory succession, backup and fresh restore by receipt',async c=>{
 const home=await temp(c),dir=home+'/live',file=home+'/trust.json'
 await mkdir(dir,{mode:0o700})
 await writeFile(file,doc)
 let current=ticket({nextBootstrap}),state=await inspect(dir,t),requests=[],published=[],asked=[]
 const io={stopping:()=>false,peer:async()=>null,publish:ids=>published.push(ids),
  collect:async(s,p)=>{if(p!=='/routes.json')return [];asked=s;return [current]},
  fetch:()=>async id=>{
   if(requests.length===7&&!state.floor?.body?.node)throw Error('interrupted')
   requests.push(id)
   return read(base+'/h13',id)
  }}
 await assert.rejects(cycle(dir,t,state,{},io),/interrupted/)
 assert.equal(published.length,0)
 state=await inspect(dir,t)
 assert(!state.index)
 current=ticket({version:2})
 await assert.rejects(cycle(dir,t,state,{},io),/rollback/)
 assert.deepEqual(asked,[...t.bootstrap,...nextBootstrap])
 current=ticket({version:4,node:{protocol,routes:[]}})
 const a=await cycle(dir,t,state,{},io)
 assert.equal(a.objects,53)
 assert.equal(requests.length,41)
 assert.equal(new Set(requests).size,41)
 assert.equal(published.length,1)
 assert.equal((await cycle(dir,t,state,{},io)).action,'unchanged')
 assert.equal(a.boundary,boundary(t,state.index,state.floor))
 const run=(role,store,...args)=>JSON.parse(execFileSync('sh',[base+'/station.sh',role,store,file,t.digest,...args],
  {stdio:['ignore','pipe','pipe'],timeout:300000}))
 const dest=home+'/copy',restored=home+'/restored'
 await writeFile(dir+'/unrelated','omit')
 assert.throws(()=>run('backup',dir,dest,'0'.repeat(64)))
 assert.equal(run('backup',dir,dest,a.boundary).boundary,a.boundary)
 assert.equal((await readdir(dest)).length,55)
 assert.equal(run('restore',dest,restored,a.boundary).boundary,a.boundary)
 const floor=home+'/minimum.json'
 await writeFile(floor,bytes({binding:t.digest,height:13,root,version:5}))
 assert.throws(()=>execFileSync('sh',[base+'/station.sh','once',restored,file,t.digest],{
   env:{...process.env,RETENTION_FLOOR:floor},stdio:['ignore','pipe','pipe'],timeout:300000
 }),err=>err.stderr.toString().includes('below operator floor'))
 const old=run('receipt',restored,m.receipts[11])
 assert.equal(old.match.height,12)
 assert.deepEqual(old.match.transactions,['dc6c7993583d1dfe33d484015819ac5535bc0a2ccdadaf3628a4914e1e5736a1'])
 const id=state.result.last[0]
 const byID=run('receipt',restored,id),byCID=run('receipt',restored,m.receipts[12])
 assert.deepEqual(byID.match,byCID.match)
 assert.equal(byID.currentBalance,null)
 assert.equal(byID.match.blockRoot,root)
 assert.equal(byID.match.height,13)
 assert.throws(()=>run('receipt',restored,'0'.repeat(64)))
 await rm(restored+'/'+pins.cid)
 await assert.rejects(inspect(restored,t),{code:'ENOENT'})
 await writeFile(restored+'/'+pins.cid,'corrupt')
 await assert.rejects(inspect(restored,t),/CID mismatch/)
 console.log(JSON.stringify({interrupted:7,resumed:34,objects:a.objects,old:old.match,restored:byID.match}))
})
test('component only, actual direct stream and relay fallback on loopback',async c=>{
 const nodes=[],first=pins.cid,tcp='/ip4/127.0.0.1/tcp/0'
 async function create(opts){const p=await start({first,...opts});nodes.push(p);return p}
 c.after(async()=>{for(const p of nodes.reverse())await p.node.stop()})
 const addr=p=>p.node.getMultiaddrs().find(a=>!a.toString().includes('circuit')).toString()
 const relay=await create({listen:[tcp],relay:true}),hop=addr(relay)
 const provider=await create({listen:[tcp,hop+'/p2p-circuit']})
 const direct=addr(provider),circuit=hop+'/p2p-circuit/p2p/'+provider.node.peerId
 const id=m.receipts[12],logs=[]
 await share(provider,base+'/h13',{objects:new Set([id])},()=>{})
 for(let i=0;i<100&&!provider.node.getMultiaddrs().some(a=>a.toString().includes('circuit'));i++)await delay(100)
 const pull=async routes=>{
  const reader=await create({})
  const data=await fetcher(reader,routes,{proofs:[],gateways:[]},()=>{},e=>logs.push(e))(id)
  assert.deepEqual(data,await read(base+'/h13',id))
 }
 await pull([direct])
 // Deliberately unavailable direct route. Fresh client cannot reuse its predecessor's stream.
 await pull([direct.replace(/tcp\/\d+/,'tcp/0'),circuit])
 assert.deepEqual(logs.map(e=>e.path??e.action),['direct','failed-read','failed-read','relay'])
 console.log(JSON.stringify(logs.map(({path,bytes,action,cid})=>({path,bytes,action,cid}))))
})
