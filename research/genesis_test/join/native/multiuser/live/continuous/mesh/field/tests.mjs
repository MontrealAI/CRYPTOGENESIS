// No peer dials, gateways, signer launches or outage simulation.
import test from 'node:test'
import assert from 'node:assert/strict'
import { generateKeyPairSync,sign } from 'node:crypto'
import { readFile,rm,mkdtemp,writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { binding,hash,canon,choose,authenticate,selectHead,prefixes,network } from './routes.mjs'
import { identity,response } from './transport.mjs'
import { archive,reopen,remember } from './field.mjs'
import { protocol,read } from '../peer.mjs'
import { bytes } from '../sync.mjs'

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
test('independent pin, signature, chain, version and validity window',()=>{
  assert.throws(()=>binding(doc,'0'.repeat(64)))
  const e=ticket()
  assert.equal(authenticate(t,e).root,root)
  e.body.version++
  assert.throws(()=>authenticate(t,e),/Signature/)
  for (const update of [{chain:'wrong'},{room:'wrong'},{version:1},{issued:now+10},
    {expires:now},{height:513},{proofs:['http://localhost']},{signals:[addr,addr]}]) {
    assert.throws(()=>authenticate(t,ticket(update),now))
  }
})
test('alternate directory, expiry, cache, rollback and conflicting roots',()=>{
  const prior=ticket(), fresh=ticket({version:4})
  assert.equal(choose(t,[null,fresh],prior).body.version,4)
  assert.equal(choose(t,[],fresh).body.version,4)
  assert.throws(()=>choose(t,[],fresh,now+300001))
  assert.throws(()=>choose(t,[prior],fresh),/rollback/)
  assert.throws(()=>choose(t,[fresh,ticket({version:4,root:pins.cid})],prior),/conflict/)
  assert.throws(()=>choose(t,[ticket({version:5,height:1,root:pins.cid})],fresh),/conflict/)
})
test('private route binding, direct and circuit forms and no identity replacement',async ctx=>{
  const path=await temp(ctx)+'/peer'
  const {id}=await identity(path,true)
  const hop='/ip4/10.2.3.4/tcp/3500/p2p/'+id
  const cfg={binding:t.digest,protocol,allowed:['10.2.3.4'],routes:[hop,hop+'/p2p-circuit/p2p/'+id]}
  network(cfg,t)
  assert.equal((await identity(path)).id,id)
  await assert.rejects(identity(path,true),{code:'EEXIST'})
  for(const update of [{allowed:['127.0.0.1']},{allowed:['8.8.8.8']},{binding:'wrong'},
    {listen:'/ip4/0.0.0.0/tcp/1001'},{routes:[hop.replace('10.2.3.4','10.2.3.5')]}]) {
    assert.throws(()=>network({...cfg,...update},t))
  }
})
test('conflicting feeds, rollback and incompatible authenticated prefix',async()=>{
  const entry={height:1,cid:pins.cid,chain:pins.chain}
  const floor={height:1,root:pins.cid}
  const rows=[entry,{...entry,height:2,cid:root}]
  assert.throws(()=>selectHead(t,floor,[{entries:rows},{entries:[entry,{...entry,height:2}]}]),/Conflicting/)
  assert.throws(()=>selectHead(t,floor,[],{height:13,root}),/Stale/)
  await assert.rejects(prefixes(m,{height:13,root,entries:[]},[{height:1,root}]),/CID/)
})
test('only replayed public CIDs can reach the edge',()=>{
  const req={method:'GET',url:'/ipfs/'+root+'?format=raw',headers:{origin:addr}}
  const view={objects:new Set([root])}
  assert.equal(response(req,addr,view),root)
  for(const update of [{headers:{origin:'https://other.invalid'}},{url:'/ipfs/'+pins.cid},
    {url:'/routes.json'},{url:'/submit/'+t.room},{method:'POST'},{url:'/health'}]) {
    assert.equal(response({...req,...update},addr,view),null)
  }
})
test('fresh process retains the signed floor before first replay',async ctx=>{
  const dir=await temp(ctx)
  assert.equal(await reopen(dir,t),undefined)
  const active=ticket({version:4})
  await remember(dir,t,active)
  await writeFile(dir+'/'+root,await read(base+'/h13',root))
  const pending=await reopen(dir,t)
  assert.deepEqual(pending,active)
  assert.throws(()=>choose(t,[ticket()],pending),/rollback/)
  await assert.rejects(reopen(dir,{...t,digest:'wrong'}),/binding/)
  await assert.rejects(reopen(dir,t,ticket({version:5})),/floor/)
  await rm(dir+'/route.json')
  await assert.rejects(reopen(dir,t),/new field store/)
})
test('partial store resumes, verifies entire native archive and rejects damaged bytes',async ctx=>{
  const dir=await temp(ctx)
  const target={height:13,root,entries:[]}
  await remember(dir,t,ticket())
  let count=0
  const source=k=>read(base+'/h13',k)
  await assert.rejects(archive(dir,t,target,[],null,async k=>{
    if(++count===8) throw Error('Interrupted')
    return source(k)
  }),/Interrupted/)
  assert.equal((await reopen(dir,t)).body.root,target.root)
  let resumed=0
  const n=await archive(dir,t,target,[{height:1,root:pins.cid}],null,k=>{resumed++;return source(k)})
  assert.equal(n.objects.length,53)
  assert.equal(resumed,34)
  assert.equal(n.fees,89)
  await writeFile(dir+'/'+m.seals[0],'damaged')
  await assert.rejects(archive(dir,t,target,[],null,source),/CID/)
})

import { payment,forward,fresh } from './gate.mjs'
const intent=JSON.parse(await read(base+'/h13',m.seals[12])).native_block.body.transactions[0]
const record={key:'intent',item:intent,id:hash(bytes(canon(intent)))}
const feed={entries:[{chain:pins.chain,cid:pins.cid,height:1}],online:3,beat:now,
  until:now+300000,renewal:m.checkpoints[0],closed:false}

test('payments only, no Job or authority change and no altered ID',async()=>{
  assert.equal(payment(t,record),record.id)
  const grant=JSON.parse(await read(base+'/h13',m.seals[1])).native_block.body.transactions[0]
  assert.equal(payment(t,{key:'request',item:grant,id:hash(bytes(canon(grant.body)))}).length,64)
  for (const kind of ['compute','replace_validator','governance']) {
    const item={...intent,body:{...intent.body,kind}}
    assert.throws(()=>payment(t,{...record,item,id:hash(bytes(canon(item)))}))
  }
  assert.throws(()=>payment(t,{...record,id:'0'.repeat(64)}))
})

test('stale and subquorum projections close admission, ambiguous replies do not cause a retry',async()=>{
  const sent=[]
  const send=async(url,options)=>{sent.push(JSON.parse(options.body).id);throw Error('Lost ack')}
  for (const change of [{online:2},{beat:now-46000},{closed:true},{until:now-1}]) {
    const f={...feed,...change}
    assert.equal(fresh(t,f,now),false)
    await assert.rejects(forward(t,addr,record,async()=>bytes(f),send),/Paused/)
  }
  assert.equal(sent.length,0)
  await assert.rejects(forward(t,addr,record,async()=>bytes({...feed,beat:Date.now()}),send),/Lost ack/)
  assert.deepEqual(sent,[record.id])
  await assert.rejects(forward(t,addr,record,async()=>bytes({...feed,beat:Date.now()}),
    async()=>Response.json({queued:'wrong'})),/Wrong acknowledgment/)
})

test('no trust in the route publisher for settlement or receipt placement',async ctx=>{
  const dir=await temp(ctx)
  const changed={...m,receipts:[...m.receipts]}
  changed.receipts[12]=changed.receipts[11]
  const data=bytes(canon(changed))
  const { CID }=await import('multiformats/cid')
  const { sha256 }=await import('multiformats/hashes/sha2')
  const bogus=CID.createV1(0x55,await sha256.digest(data)).toString()
  const target=authenticate(t,ticket({root:bogus}),now)
  await assert.rejects(archive(dir,t,{...target,entries:[]},[target],null,
    async k=>k===bogus ? data : read(base+'/h13',k)),/Native replay failed/)
  await assert.rejects(readFile(dir+'/field.json'),{code:'ENOENT'})
})
