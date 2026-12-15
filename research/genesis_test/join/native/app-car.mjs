// Build a raw CIDv1 chunk manifest and a multi-root CAR for the exact static app.
import {CarWriter} from '@ipld/car'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {createHash} from 'node:crypto'
import {readFile,writeFile,readdir} from 'node:fs/promises'
const files={}, blocks=new Map()
async function add(bytes){
  const cid=CID.createV1(85,await sha256.digest(bytes))
  blocks.set(cid.toString(),{cid,bytes})
  return cid.toString()
}
for(const f of (await readdir('web',{recursive:true,withFileTypes:true})).filter(f=>f.isFile())
  .map(f=>f.parentPath+'/'+f.name).sort()){
  if(f.includes('__pycache__')||f.includes('.part'))throw Error('Build in a clean directory')
  const data=await readFile(f)
  const record={bytes:data.length,sha256:createHash('sha256').update(data).digest('hex'),chunks:[]}
  for(let i=0;i<data.length;i+=524288)record.chunks.push(await add(data.subarray(i,i+524288)))
  files[f.slice(4)]=record
}
const root=await add(Buffer.from(JSON.stringify({schema:'join-native-app-1',files})))
const {writer,out}=CarWriter.create([...blocks.values()].map(b=>b.cid))
const stream=(async()=>{const list=[];for await(const chunk of out)list.push(chunk);return Buffer.concat(list)})()
for(const block of blocks.values())await writer.put(block)
await writer.close()
await writeFile('app.car',await stream)
await writeFile('app.json',JSON.stringify({root,files},null,2)+'\n')
console.log(root)
