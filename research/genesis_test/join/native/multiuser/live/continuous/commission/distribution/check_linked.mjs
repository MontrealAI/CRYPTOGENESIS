// Regression checks against exact local files and the closed h516 reference. No I/O to a network.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { binding, deployment, inspect, linkedInputs, participant, readback, signature, statement } from './verify.mjs'

const [root,fronts,passage,archive,assets,closedPins]=process.argv.slice(2)
const dir=fileURLToPath(new URL('.',import.meta.url))
const candidate=join(dir,'assembly.json')
const inventory=join(passage,'PASSAGE.json'), app=join(passage,'web')
const sha=bytes=>createHash('sha256').update(bytes).digest('hex')
const pair=obj=>{
  const bytes=Buffer.from(JSON.stringify(obj))
  return [bytes,sha(bytes)]
}
const id='linked1'
let refused=0
function reject(action,reason) { assert.throws(action,reason); refused++ }
const checked=linkedInputs(candidate,archive,root,fronts,inventory,app,assets)
assert.deepEqual(checked,{assets:30,fronts:41,source_files:27,release_files:5,
  software_sha256:sha(readFileSync(candidate)),status:'HOLD',public_writes:false})
for (const profile of ['beacon1','pages1',id]) {
  assert.deepEqual(statement(profile),readFileSync(join(dir,profile+'.json')))
}
assert.notDeepEqual(statement(id),statement('beacon1'))
reject(()=>inspect(id,join(root,'mesh/beacon/candidate.json'),archive),/Candidate mismatch/)
reject(()=>inspect('beacon1',candidate,archive),/Candidate mismatch/)
reject(()=>inspect(id,candidate,inventory),/Package mismatch/)
reject(()=>participant(id,inventory,join(fronts,'web')),/Browser bytes mismatch/)
reject(()=>participant('beacon1',inventory,app),/Browser inventory mismatch/)
reject(()=>signature(id,Buffer.alloc(64),Buffer.alloc(32,2).toString('base64url')),/Unauthenticated/)
const pins=JSON.parse(readFileSync(closedPins))
const bootstrap=['https://a.invalid','https://b.invalid']
const trust={schema:'join-trust-1',minimum:1,key:Buffer.alloc(32,1).toString('base64'),bootstrap,
  session:{pins,purpose:'continuous-test',launch:'pq-only-valueless-v1',rounds:'standard-dual-pq-rounds-v2',
    source:'e555d866a85fbebf918fcf0761ec62bbf0dba388',providers:bootstrap,relays:bootstrap,direct:false,ice:[]}}
const peer={schema:'node-native-trust-1',minimum:1,first:pins.cid,chain:pins.chain,
  key:Buffer.alloc(32,2).toString('base64url'),bootstrap,allowed:['10.0.0.1']}
const place=pair({fixture:true})
binding(pair(pins),pair(trust),pair(peer))
reject(()=>deployment(candidate,pair(pins),pair(trust),pair(peer),place),/Retired/)
reject(()=>binding(pair(pins),pair(trust),pair({...peer,first:'wrong'})),/Different peer/)
reject(()=>binding(pair(pins),pair(trust),[pair(peer)[0],sha('other')]),/Independent policy/)
const [bytes,digest]=pair(trust)
const serve=(url,opt)=>{
  const addr=new URL(url)
  assert.equal(addr.origin,'https://example.invalid')
  assert.deepEqual([opt.method,opt.redirect,opt.credentials],['GET','error','omit'])
  const name=addr.pathname.slice(1)||'index.html'
  return new Response(name==='trust.json'?bytes:readFileSync(join(app,name)))
}
const url='https://example.invalid/?net='+digest
const sample=await readback(id,inventory,url,digest,serve)
assert.equal(sample.responses,36)
for (const part of ['trust.json','/?en&','/wallet.html?fr&']) {
  await assert.rejects(readback(id,inventory,url,digest,
    (u,o)=>u.includes(part)?new Response('changed'):serve(u,o)),/Serving different bytes/)
  refused++
}
// Opaque format-only placeholders. No other history is generated, opened or signed.
const alternate={...pins,chain:'a'.repeat(96)+':'+'a'.repeat(96),cid:'bafkrei'+'a'.repeat(52)}
const args=[candidate,pair(alternate),pair({...trust,session:{...trust.session,pins:alternate}}),
  pair({...peer,first:alternate.cid,chain:alternate.chain})]
reject(()=>deployment(...args,[place[0],sha('other')]),/Placement digest/)
const first=deployment(...args,place)
assert.deepEqual(first,deployment(...args,place))
assert.notEqual(first.fingerprint,deployment(...args,pair({replacement:true})).fingerprint)
console.log(JSON.stringify({...checked,statement_sha256:sha(statement(id)),intercepted:sample,
  refusals:refused,network_requests:0,distribution_signature:false,field_evidence:false},null,2))
