import {CarReader} from '@ipld/car'
import {exporter} from 'ipfs-unixfs-exporter'
import {readFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
const car=await CarReader.fromBytes(await readFile(process.argv[2]+'/app.car'))
const {root,entries}=JSON.parse(await readFile(process.argv[2]+'/manifest.json'))
assert.equal(String((await car.getRoots())[0]),root)
for(const [path,size,keys] of entries){
 const file=await exporter(root+'/'+path,{async *get(cid){yield (await car.get(cid)).bytes}})
 const chunks=[]
 for await(const b of file.content())chunks.push(b)
 const data=Buffer.concat(chunks)
 assert.equal(data.length,size)
 assert.deepEqual(data,Buffer.concat(await Promise.all(keys.map(async k=>(await car.get((await import('multiformats/cid')).CID.parse(k))).bytes))))
}
console.log(entries.length,'UnixFS paths passed')
