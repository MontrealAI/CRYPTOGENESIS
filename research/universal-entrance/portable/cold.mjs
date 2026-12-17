// Run only with a dedicated offline Helia installation and fresh private directory.
// Usage: node cold.mjs /absolute/path/to/retention /absolute/new/store exported-blocks
import {resolve,join} from 'node:path'
import {mkdir,readFile} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'
import {check,preserve,recover} from '../core.mjs'
import {heliaStore} from '../helia.mjs'
const [installation,dir,source]=process.argv.slice(2)
const root='bafkreiaphebspeapfayjiqpxxgk22tbp7agt5appa5xnpdy2cp4rv5unxi'
const limit=10<<20
check(dir===resolve(dir),'absolute directory')
await mkdir(dir,{mode:0o700})
const {Archive}=await import(pathToFileURL(resolve(installation,'archive.mjs')))
// Use the same CID dependency as the installed ESM retention implementation.
const modulePath=resolve(installation,'node_modules/multiformats')
const pkg=JSON.parse(await readFile(join(modulePath,'package.json'),'utf8'))
const target=pkg.exports['./cid']
const {CID}=await import(pathToFileURL(resolve(modulePath,target.import??target.default??target)))
let budget=limit
let archive=await Archive.open(dir,limit)
try{
 const store=heliaStore(archive.node,CID,(_,n)=>(budget-=n)>=0)
 await preserve(root,[key=>readFile(join(source,key))],store,{retain:true,limit})
}finally{await archive.close()}
archive=await Archive.open(dir,limit)
try{
 const store=heliaStore(archive.node,CID,()=>false)
 const result=await recover(root,[store.read],limit)
 check(result.files.size===2 && result.blocks.size===30,'incomplete')
 console.log(root,'offline reopen OK')
}finally{await archive.close()}
