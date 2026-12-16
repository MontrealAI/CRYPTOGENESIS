import test from 'node:test'
import assert from 'node:assert/strict'
import worker from './archive.mjs'
import room from '../room.js'
const id=room.STANDING
const entry={height:1,cid:'bafkreiehgo6pnpdehh6ygrkctnl7lalsj25ma7edfz7oyfkvz575wprw5m',
 ids:['03135990bc2c834c13bda42d98fee99dd15423ece89cd63c39537e30b975cc30']}
const get=(path,obj,method='GET')=>worker.fetch(new Request('https://example.org/'+path,{method}),{
 BUCKET:{get:async()=>obj&&new Response(typeof obj==='string'?obj:JSON.stringify(obj))}
})
test('retired preview refuses all mailbox operations before storage access',async()=>{
 for(const op of ['submit','publish','tick','session','standby','pull']){
  const response=await worker.fetch(new Request('https://example.org/'+op+'/'+id,{method:'POST'}),{})
  assert.equal(response.status,405)
 }
})
test('even a fresh-looking stale record cannot reopen the preview',async()=>{
 const now=Date.now()
 const record={entries:[entry],online:4,beat:now,until:now+30000,closed:false,pending:null}
 const snapshot=await (await get('feed/'+id,record)).json()
 assert.equal(snapshot.beat,now)
 assert.equal(snapshot.retired,true)
 assert.equal(snapshot.online,0)
 assert.equal(snapshot.closed,true)
 assert.notEqual(room.health(snapshot,now),'ready')
 for(const entries of [[],[entry,entry],[{...entry,cid:'wrong'}],[{...entry,ids:[]}]]){
  assert.equal((await get('feed/'+id,{...record,entries})).status,409)
 }
})
test('keep the original room binding and reject substitution',async()=>{
 assert.deepEqual(await (await get('current',{room:id})).json(),{room:id})
 assert.equal((await get('current',{room:room.PILOT})).status,409)
})
test('session and raw proof bytes remain unchanged, including historical links',async()=>{
 for(const p of ['session/'+id,'session/'+room.PILOT,'ipfs/'+entry.cid+'?format=raw']){
  assert.equal(await (await get(p,'{"a":"Ω"}')).text(),'{"a":"Ω"}')
  assert.equal((await get(p,null)).status,404)
 }
 assert.equal((await get('queue/'+id,'no')).status,404)
})
