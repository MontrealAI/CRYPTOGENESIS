// Transport contract tests. Synthetic data, no keys, network or consensus execution.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const file=name=>readFileSync(new URL('../community/'+name,import.meta.url),'utf8')
const source=file('verify.js')
assert(source.includes('const PROFILE = null'))
for(const name of ['index.html','fr.html']){
  const html=file(name)
  assert(html.includes('integrity="sha384-'+createHash('sha384').update(source).digest('base64')+'"'))
  assert(html.includes('id="transfer" hidden'))
}
const chain='1'.repeat(96)+':'+'2'.repeat(96)
const origins=['https://one.invalid','https://two.invalid']
const profile={origins,pins:{chain},submission:'founder-test-1'}
const genesis={native_asset:{symbol:'TEST',decimals:0},native_fees:{transfer:9}}
const history={origin:origins[0],rows:[{accounts:{alice:[100,0],bob:[1,0]},ids:[]}],
  payload:{profile:JSON.stringify({genesis})}}
const tx={approvals:{},body:{actor:'alice',chain_id:chain,kind:'transfer',nonce:0,
  payload:{amount:5,fee:9,to:'bob'},policy_version:1,protocol:1,valid_until:10},proof:{},
  signatures:{'ml-dsa-65':'A'.repeat(4412),'slh-dsa-sha2-128f':'B'.repeat(22784)}}
const wire=JSON.stringify(tx)
const calls=[]
let alternate=null,proof=null,offline=false
let primary=history
const between=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)))
const code=between('const hex =','async function bounded')+between('const request =','async function verifyWorker')+
  between('const canonical=','async function cid')+between('async function prepareTransfer','function transferPanel')
const api=Function('PROFILE','floor','recover','payment','fetch',code+
  'return {prepareTransfer,submitTransfer,reconcileTransfer}')(profile,()=>{},
  async origin=>{if(offline) throw Error();return origin===origins[1]?(alternate??{...history,origin}):primary},
  async()=>{if(!proof) throw Error();return proof},
  async (url,options)=>{calls.push([url,options]);return Response.json({state:'certified'})})
const draft=await api.prepareTransfer(wire,history)
assert.equal(draft.id,createHash('sha256').update(wire).digest('hex'))
for(const bad of [wire+' ',wire.replace('"fee":9','"fee":8'),wire.replace('"fee":9','"fee":9,"fee":9'),
  wire.replace('"amount":5','"amount":95'),wire.replace(chain,chain.replace('1','3')),
  wire.replace('"valid_until":10','"valid_until":1'),wire.replace('"nonce":0','"nonce":1'),
  wire.replace('transfer','compute'),wire.replace('"proof":{}','"proof":{"key":1}')]){
  await assert.rejects(api.prepareTransfer(bad,history))
}
delete profile.submission
await assert.rejects(api.submitTransfer(draft,history,0))
profile.submission='founder-test-1'
await assert.rejects(api.submitTransfer({...draft,id:'bad'},history,0))
assert.equal(calls.length,0)
for(const index of [0,1]){
  await api.submitTransfer(draft,history,index)
  const [url,options]=calls[index]
  assert.equal(url,origins[index]+'/v1/transactions')
  assert.equal(options.method,'POST')
  assert.equal(options.body,wire)
  assert.equal(options.credentials,'omit')
  assert.equal(options.redirect,'error')
  assert.equal((await api.reconcileTransfer(draft)).state,'pending')
}
offline=true
assert.equal((await api.reconcileTransfer(draft)).state,'unknown')
offline=false
alternate={rows:[{ids:[draft.id]}]}
assert.notEqual((await api.reconcileTransfer(draft)).state,'finalized')
proof={sender:'alice',to:'bob',amount:6,fee:9}
assert.notEqual((await api.reconcileTransfer(draft)).state,'finalized')
proof.amount=5
assert.equal((await api.reconcileTransfer(draft)).state,'finalized')
alternate.rows.push({ids:[draft.id]})
assert.notEqual((await api.reconcileTransfer(draft)).state,'finalized')
// A post-operation history is never synthesized as genuine native evidence here.
// The injected worker outcomes describe the client/engine boundary only.
alternate={rows:[{ids:['already-certified-compute-id']},{ids:['already-certified-asset-id']},{ids:[draft.id]}]}
if(proof) proof={sender:'alice',to:'bob',amount:5,fee:9}
assert.equal((await api.reconcileTransfer(draft)).state,'finalized')
proof=null
assert.equal((await api.reconcileTransfer(draft)).state,'unknown') // mixed-history support unavailable in worker
proof={sender:'alice',to:'wrong-recipient',amount:5,fee:9}
assert.equal((await api.reconcileTransfer(draft)).state,'unknown')
alternate.rows.push({ids:[draft.id]})
assert.equal((await api.reconcileTransfer(draft)).state,'unknown')
for(const firstRouteBad of [true,false]){
  const partial=Function('PROFILE','floor','recover','payment','fetch',code+'return {reconcileTransfer}')(profile,()=>{},
    async origin=>{if((origin===origins[0])===firstRouteBad)throw Error('unavailable/unsupported');return history},
    async()=>{throw Error('no proof')},async()=>{throw Error('unexpected network')})
  assert.equal((await partial.reconcileTransfer(draft)).state,'unknown')
}
alternate={rows:[{ids:[]},{ids:[]}]}
assert.equal((await api.reconcileTransfer(draft)).state,'pending')
function noPost(before){assert.equal(calls.length,before)}
const before=calls.length
// Model a freshly replayed route whose certs already include the exact payment.
primary={...history,rows:[{ids:[draft.id],accounts:{alice:[86,1],bob:[6,0]}}]}
proof={sender:'alice',to:'bob',amount:5,fee:9}
assert.equal((await api.submitTransfer(draft,history,0)).state,'finalized')
noPost(before)
proof=null
await assert.rejects(api.submitTransfer(draft,history,0))
noPost(before)
for(const fresh of [
  {...history,rows:Array(10).fill(history.rows[0])}, // expired
  {...history,rows:[{accounts:{alice:[96,1],bob:[1,0]},ids:[]}]}, // nonce changed
  {...history,rows:[]}, // rollback / incomplete
  {...history,origin:origins[1]}, // wrong route
]){
  primary=fresh
  await assert.rejects(api.submitTransfer(draft,history,0))
  noPost(before)
}
primary=history
offline=true
await assert.rejects(api.submitTransfer(draft,history,0))
noPost(before)
offline=false
console.log('TEST adapter contract passed with simulated history and proof callbacks')
