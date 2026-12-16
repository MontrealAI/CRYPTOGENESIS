import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {createHash,randomBytes} from 'node:crypto'
const sha=s=>createHash('sha256').update(s).digest('hex')
const one=randomBytes(32).toString('hex')
const src=(await readFile(new URL('relay.js',import.meta.url),'utf8')).replace('__OWNER_HASH__',sha(one))
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))
const data=new Map()
const env={BUCKET:{
 get:async key=>data.has(key)?{body:data.get(key),json:()=>JSON.parse(data.get(key))}:null,
 head:async key=>data.has(key),
 put:async (key,v,o)=>{if(o&&data.has(key))return null;data.set(key,v);return true},
 list:async({prefix,limit})=>({objects:[...data.keys()].filter(k=>k.startsWith(prefix)).slice(0,limit).map(key=>({key}))}),
 delete:async key=>data.delete(key)
}}
const origin='https://room.example'
async function call(path,value,key){
 const body=JSON.stringify(value)
 const headers={'Content-Type':'application/json','Origin':origin}
 if(key)headers['X-Room-Owner']=key
 if(body)headers['Content-Length']=String(body.length)
 const r=await worker.fetch(new Request(origin+path,{method:body?'POST':'GET',body,headers}),env)
 return [r.status,await r.json()]
}
test('standing room is pinned once and surviving receipts are read-only',async()=>{
 const init={expiry:Date.now()+60000},room=sha(JSON.stringify(init)),tx=sha('tx'),packet={id:tx,key:'intent',item:{body:{}}}
 const f={entries:[{ids:[sha('h1')],requests:[]}],online:4,closed:false,until:init.expiry}
 const post=(action,value)=>call('/'+action+'/'+room,value,one)
 assert.equal((await call('/tick/'+room,f))[0],403)
 assert.equal((await post('session',init))[0],200)
 assert.equal((await post('tick',f))[0],200)
 assert.equal((await post('standby',{}))[0],200)
 const cfg2={...init,other:true},other=sha(JSON.stringify(cfg2))
 await call('/session/'+other,cfg2,one)
 await call('/tick/'+other,f,one)
 assert.equal((await call('/standby/'+other,{},one))[0],409)
 assert.deepEqual(await call('/current'),[200,{room}])
 const submit=()=>call('/submit/'+room,packet)
 for(const _ of [1,2])assert.equal((await submit())[0],200)
 assert.deepEqual((await post('pull',{}))[1],packet)
 assert.equal((await post('pull',{ack:tx}))[1],null)
 f.entries.push({ids:[tx],requests:[]})
 await post('tick',f)
 assert.deepEqual(await submit(),[200,{known:tx}])
 assert.equal((await post('pull',{}))[1],null)
 for(const beat of [undefined,null,Date.now()-46000,Date.now()+60000]){
  data.set('feed/'+room,JSON.stringify({...f,beat}))
  assert.equal((await submit())[0],403)
 }
 for(const changes of [{online:2},{online:5},{online:'3'},{closed:null},{until:Date.now()-1},{closed:true}]){
  await post('tick',{...f,...changes})
  assert.equal((await submit())[0],403)
  assert.equal((await call('/session/'+room))[0],200)
  assert.equal((await call('/feed/'+room))[1].entries.length,2)
 }
})
