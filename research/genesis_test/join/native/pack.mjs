import {CarWriter} from '@ipld/car'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {createHash} from 'node:crypto'
import {readFile,writeFile} from 'node:fs/promises'
const {seals,checkpoints,receipts,...profile}=JSON.parse(await readFile(process.argv[2]))
const canonical=x=>Array.isArray(x)?'['+x.map(canonical).join(',')+']':
 x&&typeof x==='object'?'{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}':JSON.stringify(x)
const blocks=[]
async function add(value){
 const bytes=Buffer.from(canonical(value))
 if(bytes.length>1048576)throw Error('Raw block too large')
 const cid=CID.createV1(85,await sha256.digest(bytes))
 blocks.push({cid,bytes})
 return cid.toString()
}
const cid=await add({...(receipts?{receipts:await Promise.all(receipts.map(add))}:{}),schema:'join-native-history-1',profile:await add(profile),
 seals:await Promise.all(seals.map(add)),checkpoints:await Promise.all(checkpoints.map(add))})
const {writer,out}=CarWriter.create(blocks.map(x=>x.cid))
const output=(async()=>{const parts=[];for await(const part of out)parts.push(part);return Buffer.concat(parts)})()
for(const block of blocks)await writer.put(block)
await writer.close()
await writeFile(process.argv[3],await output)
console.log(JSON.stringify({cid,chain:profile.chain,pin:profile.pin,height:seals.length,
 tip:checkpoints.at(-1).statement.block_id,head:createHash('sha256').update(canonical(checkpoints.at(-1))).digest('hex')}))
