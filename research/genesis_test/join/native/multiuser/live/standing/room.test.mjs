import test from 'node:test'
import assert from 'node:assert/strict'
import room from './room.js'
const {health,route,matchFeed,manifestOf,STANDING,PILOT,PILOT_ROOT}=room
const now=1700000000000
const ready={beat:now,online:4,entries:[{}],closed:false,until:now+1000}
test('a running connection requires fresh, valid capacity and lease',()=>{
 assert.equal(health(ready,now),'ready')
 assert.equal(health({...ready,online:3},now),'ready')
 for(const change of [{online:2},{online:5},{online:null},{online:'4'},{beat:now-45001},
  {beat:now+45001},{beat:0},{beat:null},{until:now},{closed:true},{entries:[]},{entries:Array(40)}]){
  assert.notEqual(health({...ready,...change},now),'ready')
 }
 assert.equal(health(ready,now,now),'closed')
})
test('current room never inherits another history from a link',()=>{
 assert.equal(route('').room,STANDING)
 const hash='#receipt/'+PILOT+'/'+PILOT_ROOT+'/'+'a'.repeat(64)
 assert.equal(route(hash).room,PILOT)
 for(const s of ['#room/',hash+'/',hash.slice(0,-1),'#room/'+STANDING+'/abc'])assert.throws(()=>route(s))
})
test('wrong chain, pointer, height or transaction must not pass feed reconciliation',()=>{
 const row={height:1,chain:'a',ids:['b'],cid:'c'}
 const check=entry=>matchFeed({entries:[entry]},[{height:1,txid:'b'}],['c'],'a')
 check(row)
 for(const changed of [{chain:'d'},{height:2},{ids:['b','b']},{ids:['z']},{cid:'d'}]){
  assert.throws(()=>check({...row,...changed}))
 }
})
test('reject truncated, missing and oversized manifests',()=>{
 const list=[PILOT_ROOT]
 const m={profile:PILOT_ROOT,schema:'join-native-history-1',seals:list,receipts:list,checkpoints:list}
 manifestOf(JSON.stringify(m))
 for(const change of [{receipts:[]},{seals:[1]},{schema:''},{seals:Array(41).fill(PILOT_ROOT)}]){
  assert.throws(()=>manifestOf(JSON.stringify({...m,...change})))
 }
})
test('a saved standing tip allows extension, refuses rollback and divergent history',()=>{
 const next='bafkrei'+'a'.repeat(52),prior={height:2,cid:next}
 room.enforcePrefix([PILOT_ROOT],null)
 room.enforcePrefix([PILOT_ROOT,next,PILOT_ROOT],prior)
 assert.throws(()=>room.enforcePrefix([PILOT_ROOT],prior))
 assert.throws(()=>room.enforcePrefix([PILOT_ROOT,PILOT_ROOT],prior))
 assert.throws(()=>room.enforcePrefix([PILOT_ROOT],{}))
})
