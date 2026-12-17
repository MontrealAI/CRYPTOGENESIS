import {createInterface} from 'node:readline'
// Native replay to Helia, then reopen without the source.
import {Mirror} from '../storage.mjs'
import {file,cid} from '../archive.mjs'
import assert from 'node:assert/strict'
import {resolve,join} from 'node:path'
import {mkdir,writeFile,mkdtemp,rm} from 'node:fs/promises'
const {targets,digest,receipt}=JSON.parse(await file('anchors.json'))
const root=await mkdtemp(resolve('private-'))
const dir=join(root,'store'),pins=join(root,'pins.json')
await mkdir(dir,{mode:0o700})
await writeFile(pins,await file('objects/pins.json'))
for (const cold of [false,true]){
 const temp=await mkdtemp(join(root,'scratch-'))
 const m=await Mirror.open({dir,temp,pins,digest,through:0,disk:64*2**20,traffic:256*2**20,
 fetch:async k=>{assert(!cold,'Source disabled');return {bytes:await file(join('objects',k)),path:'offline'}}})
 try {
  await m.boot(cold?targets.at(-1):targets[0])
  if(!cold)for(const t of targets.slice(1)){
    await m.advance(t)
    console.error('advanced',t.height,t.root)
  }
  const result=await m.store.audit(targets.at(-1))
  const original=await m.store.get(receipt)
  assert.equal(cid(original),receipt)
  assert.equal(result.height,36)
  assert.equal(result.objects,146)
  if(cold)assert.equal(m.paths.offline,0)
  console.error(JSON.stringify({cold,...result,sourceReads:m.paths.offline,receipt}))
  if(cold && process.argv.includes('--serve')){
    console.log('ready')
    for await(const key of createInterface({input:process.stdin})){
      assert(/^bafkrei[a-z2-7]{52}$/.test(key))
      try{console.log((await m.store.get(key)).toString('base64'))}catch{console.log('!')}
    }
  }
 }finally{await m.close()}
}
await rm(root,{recursive:true})
