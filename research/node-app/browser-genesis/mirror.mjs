// Offline opt-in adapter for the disposable ledger only. No native store access.
import {createHeliaLight} from 'helia/light'
import {FsBlockstore} from 'blockstore-fs'
import {FsDatastore} from 'datastore-fs'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {readFile,writeFile,mkdir,lstat} from 'node:fs/promises'
import {join} from 'node:path'
import {ledger} from './ledger.mjs'

const [action,root,file,pin,tip,expected]=process.argv.slice(2)
const L=ledger()
process.umask(0o077)
L.need(['retain','recover'].includes(action)&&root.endsWith('/browser-test-store'))
if(action==='retain') await mkdir(root,{mode:0o700})
const stat=await lstat(root)
L.need(stat.isDirectory()&&stat.uid===process.getuid()&&!(stat.mode&0o077))
const node=createHeliaLight({blockstore:new FsBlockstore(join(root,'blocks')),
  datastore:new FsDatastore(join(root,'pins'))})
async function validate(bytes){
  L.need(bytes.length<=65536)
  const data=JSON.parse(Buffer.from(bytes).toString())
  const state=await L.replay(data,pin)
  L.need(state.height>0&&state.tip===tip&&Buffer.from(bytes).equals(Buffer.from(JSON.stringify(data))))
  return CID.createV1(85,await sha256.digest(bytes))
}
await node.start()
try{
  if(action==='retain'){
    const f=await lstat(file)
    L.need(f.isFile()&&f.size<=65536)
    const bytes=await readFile(file)
    const cid=await validate(bytes)
    await node.blockstore.put(cid,bytes)
    for await(const _ of node.pins.add(cid,{depth:0})){}
    L.need(await node.pins.isPinned(cid))
    console.log(cid.toString())
  }else{
    const cid=CID.parse(expected)
    L.need(cid.code===85&&await node.pins.isPinned(cid))
    const parts=[]
    let n=0
    for await(const part of node.blockstore.get(cid,{offline:true})){
      n+=part.length
      L.need(n<=65536)
      parts.push(part)
    }
    const bytes=Buffer.concat(parts)
    L.need(cid.equals(await validate(bytes)))
    await writeFile(file,bytes,{flag:'wx'})
  }
}finally{await node.stop()}
