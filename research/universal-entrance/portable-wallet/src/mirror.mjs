import {pack,check,preserve,recover,serve} from './core.mjs'
import {heliaStore} from './helia.mjs'
import {readFile,mkdir,writeFile} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import {createHash} from 'node:crypto'
const [app,input,output,expected]=process.argv.slice(2)
const {Archive}=await import(pathToFileURL(resolve(app,'archive.mjs')))
const {CID}=await import(pathToFileURL(resolve(app,'node_modules/multiformats/dist/src/cid.js')))
const digest=b=>createHash('sha256').update(b).digest('hex')
const dir=resolve(output),limit=48<<20
await mkdir(dir,{mode:0o700})
const source=await readFile(input)
check(digest(source)===expected,'independent digest')
const {root,blocks}=pack(new Map([['index.html',source]]))
let prior=null
for(const role of ['first','second']){
 const path=dir+'/'+role
 await mkdir(path,{mode:0o700})
 let disk=limit,traffic=limit
 let node=await Archive.open(path,limit)
 try {
  const store=heliaStore(node.node,CID,(_,n)=>(disk-=n)>=0)
  const read=prior?serve(prior,{share:true},n=>(traffic-=n)>=0):key=>blocks.get(key)
  await preserve(root,[read],store,{limit,retain:true})
 }finally{await node.close()}
 blocks.clear()
 prior=null
 node=await Archive.open(path,limit)
 try{
  prior=await recover(root,[heliaStore(node.node,CID,()=>false).read],limit)
  check(digest(prior.files.get('index.html'))===expected,'cold reconstruction')
  console.log(JSON.stringify({role,root,blocks:prior.blocks.size,bytes:limit-disk,digest:expected}))
 }finally{await node.close()}
}
await writeFile(dir+'/recovered.html',prior.files.get('index.html'),{flag:'wx'})
