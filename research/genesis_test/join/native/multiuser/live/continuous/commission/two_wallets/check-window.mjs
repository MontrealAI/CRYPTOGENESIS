// Unit controls only. The two-browser run supplies native verification.
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { runInNewContext } from 'node:vm'
const src=readFileSync(new URL('./live/client.js',import.meta.url),'utf8')
const key=h=>'bafkrei'+'a'.repeat(51)+'abcdefghijklmnopqrstuvwxyz'[h]
function trial(height,pending='id2',pages=false){
  let cursor=0, stop=0
  const localStorage={pending,removeItem(k){delete this[k]}}
  const feed={height,tail:Array.from({length:Math.min(8,height)},(_,i)=>key(height-Math.min(8,height)+i+1)),cid:key(height)}
  const page=end=>pages&&end?{height:end,cid:key(end),tail:Array.from({length:8},(_,i)=>key(end-7+i))}:feed
  const ctx={page,TextEncoder,TextDecoder,localStorage,feed,fetch(){throw Error('unexpected transport')},
    load(k){if(k===key(stop))throw Error('offline');return k},
    native(expr,k){
      if(expr==='chain.height')return cursor
      assert.equal(expr,'checkblock(v)')
      if(k!==key(cursor+1))throw Error('wrong sequence')
      cursor++
      return {height:cursor,id:'id'+cursor}
    }}
  const run=runInNewContext(src+'\ntip=async end=>page(end);block=load;call=native;selected=["B"];catchUp',ctx)
  return {run,feed,localStorage,interrupt(n){stop=n}}
}
for(const mutate of [f=>f.height=-1,f=>f.tail.reverse(),f=>f.tail.pop(),f=>f.cid=key(1),f=>f.tail[0]='bad',f=>f.tail[1]=key(1)]){
  const a=trial(3)
  mutate(a.feed)
  await assert.rejects(a.run())
  assert.equal(a.localStorage.pending,'id2')
}
for(const a of [trial(9),trial(4,'absent')]){
  await assert.rejects(a.run())
  assert.ok(a.localStorage.pending)
}
const a=trial(8)
a.interrupt(3)
await assert.rejects(a.run(),/offline/)
assert.equal(a.localStorage.pending,'id2')
a.interrupt(0)
const result=await a.run()
assert.equal(result.last.height,8)
assert.equal(result.found.height,2)
assert.equal(a.localStorage.pending,undefined)
console.log('PASS malformed, missing, beyond window and interrupted recovery')

const b=trial(23,'id2',true)
b.interrupt(18)
await assert.rejects(b.run(),/offline/)
assert.equal(b.localStorage.pending,'id2')
b.interrupt(0)
const recovered=await b.run()
assert.equal(recovered.found.height,2)
assert.equal(recovered.last.height,23)
console.log('PASS pending retained across pages after row cache eviction')
