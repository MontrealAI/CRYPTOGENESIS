// Node unit tests for the exact worker selector and content-addressed reader.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import vm from 'node:vm'
import {join} from 'node:path'
const dir=process.argv[2]
const read=path=>readFile(join(dir,path))
let broken=false
const context=vm.createContext({TextDecoder,crypto,AbortSignal,onmessage:null,fetch:async path=>{
  const data=await read(path)
  if(broken)data[0]^=1
  return new Response(data)
}})
vm.runInContext(await read('verify.js'),context)
const pins=JSON.parse(await read('catalog.json'))
let links=0,denied=0
for(const pin of Object.values(pins)){
  for(const [i,id] of pin.ids.entries()){
    const [match,index]=context.select(pins,'receipt/'+pin.root+'/'+id)
    assert.equal(match.chain,pin.chain)
    assert.equal(index,i)
    links++
    const another=Object.values(pins).find(v=>v.chain!==pin.chain)
    for(const wrong of [another.root,...pin.prefixes.slice(0,i)]){
      assert.throws(()=>context.select(pins,'receipt/'+wrong+'/'+id),/unknown/)
      denied++
    }
  }
  await context.load('blocks/'+pin.root,1048576,pin.root)
  broken=true
  await assert.rejects(context.load('blocks/'+pin.root,1048576,pin.root),/digest/)
  broken=false
}
assert.throws(()=>context.select(pins,'receipt'),/unknown/)
console.log({links,denied,alteredRoots:Object.keys(pins).length})
