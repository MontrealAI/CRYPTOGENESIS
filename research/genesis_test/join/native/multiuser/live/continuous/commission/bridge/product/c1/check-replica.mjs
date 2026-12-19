import assert from 'node:assert/strict'
import { streamPair } from '@libp2p/utils'
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { replica, openStore, root, prepare } from './replica.mjs'
import { enroll, resume } from './entrance.mjs'
import { relayWindow, transferWindow } from './relay-window.mjs'
const dir = mkdtempSync(join(tmpdir(),'replica-'))
const [blocks,out] = process.argv.slice(2)
let live=true, fetches=0, sends=0, failed=0, a,b
try {
  const self=await enroll(dir)
  assert(resume(dir,self))
  await assert.rejects(enroll(dir))
  assert.throws(()=>resume(dir,'wrong'))
  const peers=[]
  for (let i=2;i<=3;i++) {
    const path=join(dir,String(i))
    mkdirSync(path,{mode:0o700})
    peers.push({id:await enroll(path),ip:'10.42.0.'+i,port:4401})
  }
  const start=Date.now()-100,end=start+600000,digest='a'.repeat(64)
  for (const [name,n] of Object.entries({circuits:8,replica:64,proof:36,app:44})) {
    const fn=name==='circuits'?relayWindow:transferWindow
    fn(join(dir,name+'.db'),{start,end,digest,bytes:n*1048576},{initialize:true}).close()
  }
  const plan={start,end,digest,self,address:'10.42.0.1',port:4401,peers,seeds:peers}
  let permission=true
  const handle=await prepare(dir,plan,()=>{
    if (!permission) throw Error('External authority withdrawn')
    return true
  })
  assert.equal(handle.ready(),false)
  permission=false
  await new Promise(resolve=>setTimeout(resolve,160))
  const probe=relayWindow(join(dir,"circuits.db"),{start,end,digest,bytes:8*1048576})
  assert.equal(probe.allowed(),false)
  probe.close()
  await Promise.all([handle.stop(),handle.stop()])
  await assert.rejects(prepare(dir,plan,()=>true))
  a=await openStore(join(dir,'one'))
  b=await openStore(join(dir,'two'))
  const source=replica(a,()=>live,()=>{sends++;return true})
  const copy=replica(b,()=>live,()=>{fetches++;return true})
  await assert.rejects(source.recover(()=>Buffer.from('bad')))
  await assert.rejects(source.recover(k=>{
    if(k!==root) throw Error('Interrupted')
    return readFileSync(join(blocks,k))
  }))
  assert.equal(source.ready(),false)
  await source.recover(k=>readFileSync(join(blocks,k)))
  let serve
  await source.attach({handle:(_,f)=>{serve=f}},new Set(['copy']))
  const dead={remotePeer:'dead',newStream(){failed++;throw Error('offline')}}
  const peer={remotePeer:'source',async newStream(protocol) {
    const [client,server]=await streamPair({protocol})
    void serve(server,{remotePeer:'copy'})
    return client
  }}
  const mesh={node:{getConnections:()=>[dead,peer]},candidates:()=>[]}
  await assert.rejects(copy.sync(mesh))
  assert.equal(fetches,0)
  mesh.candidates=()=>['dead','source']
  await copy.sync(mesh)
  assert.deepEqual([failed,fetches,sends],[1,22,21])
  await a.stop();a=null
  await b.stop()
  b=await openStore(join(dir,'two'))
  const restored=replica(b,()=>live,()=>false)
  await restored.recover()
  let proof=0,app=0
  const read=url=>restored.response(url,()=>{proof++;return true},()=>{app++;return true})
  await assert.rejects(restored.response('/',()=>true,()=>false))
  await assert.rejects(read('/admin'))
  await assert.rejects(read('/ipfs/'+root+'?format=raw'))
  const manifest=JSON.parse(await b.get(root))
  mkdirSync(out,{mode:0o700})
  for (const url of ['/', '/app.bin', ...manifest.proofs.map(k=>'/ipfs/'+k+'?format=raw')]) {
    writeFileSync(join(out,url==='/'?'index.html':url.split('/').pop().split('?')[0]),await read(url))
  }
  assert.deepEqual([proof,app],[9,11])
  live=false
  await assert.rejects(read('/'))
  console.log({root,failed,fetches,sends,proof,app,offlineRestore:true})
} finally {
  await a?.stop();await b?.stop();rmSync(dir,{recursive:true,force:true})
}
