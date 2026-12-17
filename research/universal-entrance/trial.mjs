import {rawHandler,heliaStore} from './helia.mjs'
import {discover,directory,check,cid,pack,recover,preserve,admit,serve} from './core.mjs'
import {readFile} from 'node:fs/promises'
const bytes=s=>new TextEncoder().encode(s)
const page=await readFile(process.argv[2])
const demo=new Map([['index.html',page]])
const a=pack(demo)
const b=pack(new Map([...demo,['docs/test.txt',bytes('TEST · sans valeur')],['parts.bin',new Uint8Array(524289)]]))
let passed=0
function ok(x) { check(x,'failed assertion'); passed++ }
async function refuses(f) {
  try { await f() } catch { passed++; return }
  throw Error('expected refusal')
}
ok(a.root===pack(demo).root)
ok(b.root===pack(new Map([...demo,['parts.bin',new Uint8Array(524289)],['docs/test.txt',bytes('TEST · sans valeur')]])).root)
const policy={network:cid(bytes('synthetic TEST genesis')),compatibility:'reader-test-1',current:a.root}
const routes=bytes(JSON.stringify([policy.network,['https://east.invalid','https://west.invalid']]))
const first={network:policy.network,compatibility:policy.compatibility,root:a.root,
  directory:cid(routes),version:1,parent:null,from:10,until:20}
const next={...first,root:b.root,parent:a.root,version:2}
const pin=r=>cid(bytes(JSON.stringify(r)))
policy.release=pin(first)
const newer={...policy,current:b.root,release:pin(next)}
ok(directory(routes,first).length===2)
await refuses(()=>directory(bytes('changed'),first))
await refuses(()=>admit({...next,until:30},newer,first,15))
ok(admit(first,policy,null,10)===a.root)
ok(admit(next,newer,first,19)===b.root)
for (const change of [{parent:null},{version:1},{network:b.root},{compatibility:'wallet-test-1'},{root:a.root},{until:19},{from:20}])
  await refuses(()=>admit({...next,...change},{...newer,release:pin({...next,...change})},first,19))
await refuses(()=>admit(first,newer,null,11))
const disk=new Map()
const local={read:async k=>disk.get(k),put:async(k,v)=>disk.set(k,v.slice())}
const options={limit:1048576}
const publisher=k=>a.blocks.get(k)
await refuses(()=>preserve(a.root,[publisher],local,options))
ok(!disk.size)
options.retain=true
const mirror=await preserve(a.root,[publisher],local,options)
a.blocks.clear()
await refuses(()=>recover(a.root,[publisher],options.limit))
let budget=options.limit
const read=serve(mirror,options,async n=>(budget-=n)>=0)
await refuses(()=>read(a.root))
options.share=true
const cold=await recover(a.root,[publisher,()=>bytes('altered'),read],options.limit)
ok(cid(cold.files.get('index.html'))===cid(page))
await refuses(()=>read(b.root))
await refuses(()=>recover(a.root,[read],page.length))
const bad=k=>k===a.root?disk.get(k):bytes('changed')
await refuses(()=>recover(a.root,[bad],options.limit))
const seed=k=>k===first.directory?routes:null
const connect=name=>name.includes('east')?bad:read
const bootstrap={...policy,limit:options.limit}
const result=await discover(first,bootstrap,null,()=>11,[()=>bytes('bad'),seed],connect)
ok(cid(result.files.get('index.html'))===cid(page))
await refuses(()=>discover(first,bootstrap,null,()=>11,[publisher],connect))
let t=10
await refuses(()=>discover(first,bootstrap,null,()=>t+=5,[seed],connect))
const handler=rawHandler(read)
let status,body
const res={writeHead(code){status=code},end(data){body=data}}
await handler({method:'GET',url:'/ipfs/'+a.root+'?format=raw'},res)
ok(status===200 && cid(body)===a.root)
await handler({method:'GET',url:'/wallet.html'},res)
ok(status===404)
const cache=new Map()
const fake={blockstore:{
  async *get(k){if(!cache.has(k))throw Error('absent');yield cache.get(k)},
  has:k=>cache.has(k),put:(k,b)=>cache.set(k,b)
}}
const testStore=heliaStore(fake,{parse:k=>k},()=>true)
const retained=await preserve(a.root,[read],testStore,options)
ok(cid(retained.files.get('index.html'))===cid(page))
budget=0
await refuses(()=>read(a.root))
await refuses(()=>pack(new Map([...demo,['../secret',page]])))
let downloads=0
const updated=await preserve(b.root,[k=>{downloads++;return b.blocks.get(k)}],local,options)
ok(downloads===b.blocks.size-1)
ok(updated.files.get('parts.bin').length===524289)
console.log(JSON.stringify({passed,bytes:page.length,root:a.root,successor:b.root,downloads}))
