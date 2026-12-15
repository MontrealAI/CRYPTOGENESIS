// Operator-side upload of public, content-addressed app chunks to approved writers.
import {readFile} from 'node:fs/promises'
import {CarReader} from '@ipld/car'
const car=await CarReader.fromBytes(await readFile('app.car'))
for(const url of process.argv.slice(2)){
 const target=new URL(url)
 if(!(target.protocol==='https:'||target.hostname==='127.0.0.1')||target.origin!==url)throw Error('Expected approved writer origin')
 for await(const block of car.blocks()){
   const response=await fetch(url+'/ipfs/'+block.cid+'?format=raw',{method:'PUT',body:block.bytes,redirect:'error'})
   if(!response.ok)throw Error('Pin failed')
 }
}
