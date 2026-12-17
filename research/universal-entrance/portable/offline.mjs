// Offline block export and recovery trial. Node 24, no external dependencies.
import { readFile,mkdir,writeFile } from 'node:fs/promises'
import { pack,check,recover,preserve,serve,cid } from '../core.mjs'
import { createHash } from 'node:crypto'
const hashFile=b=>createHash('sha256').update(b).digest('hex')
const input=new Map()
for(const [name,digest] of [
 ['SOVEREIGN-Introduction-TEST.html','153ba2e8bda9c0b39676357d6f9d4f5af3f1797421de4b140f3b5ea3195882f3'],
 ['SOVEREIGN-Portable-TEST.html','c9ae5f3effd5baa643b7814b29f82e2727176bb7f73a3453174f348304cc59d7']
]){
 const b=await readFile(new URL(name,import.meta.url))
 check(hashFile(b)===digest,'input changed')
 input.set(name.startsWith('SOVEREIGN-Introduction')?'index.html':name,b)
}
const dist=pack(input)
const root=dist.root
const limit=10<<20
function peer(){
 const blocks=new Map()
 return {blocks,read:key=>blocks.get(key),put:(key,b)=>blocks.set(key,b.slice())}
}
const a=peer(),b=peer(),policy={limit,retain:true,share:true}
let remaining=3*limit
const debit=n=>(remaining-=n)>=0
await preserve(root,[k=>dist.blocks.get(k)],a,policy)
dist.blocks.clear()
const first=await recover(root,[a.read],limit)
const fromA=serve(first,policy,debit)
await preserve(root,[fromA],b,policy)
a.blocks.clear()
first.blocks.clear()
const survivor=await recover(root,[b.read],limit)
const received=await recover(root,[fromA,serve(survivor,policy,debit)],limit)
for(const [name,value] of input)check(hashFile(received.files.get(name))===hashFile(value),'recovery')
const key=[...b.blocks.keys()].find(k=>k!==root)
b.blocks.get(key)[0]^=1
let rejected=false
try{await recover(root,[b.read],limit)}catch{rejected=true}
check(rejected,'damaged data accepted')
console.log(JSON.stringify({root,count:received.blocks.size,rejected,remaining}))
if(process.argv[2]){
 const dir=process.argv[2]
 await mkdir(dir,{mode:0o700})
 for(const [id,data] of received.blocks){
   check(cid(data)===id,'export')
   await writeFile(dir+'/'+id,data,{flag:'wx',mode:0o600})
 }
}
