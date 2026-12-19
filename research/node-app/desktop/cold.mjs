// Run with the desktop closed. Read only pinned blocks, never open the packaged CAR.
import { createPublicKey, createHash } from 'node:crypto'
import { homedir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { lstat } from 'node:fs/promises'
import { openStore, digest, authorize } from './application/preserve.mjs'
import { pack } from './application/unixfs.mjs'
import { need, file } from './archive.mjs'
const dir=dirname(fileURLToPath(import.meta.url))
const folder=join(homedir(),'.local/share/sovereign-test-app-218')
const start='01fdced62796dd80b469d08e518b11403e5bf3f9a1b2e5a2fe92609aca13d14d'
const challenge=process.argv[2]
need(/^[a-f0-9]{32}$/.test(challenge),'Supply a fresh public 128-bit challenge')
const stat=await lstat(folder)
need(stat.isDirectory()&&stat.uid===process.getuid()&&!(stat.mode&0o077),'Private store')
need((await lstat(join(folder,'app.db'))).isFile(),'Retained store required')
const fixture=await file(join(dir,'review.json'),8192)
need(digest(fixture)==='60b94c2765e272a21496c9ae6a999e6ee588a5e5e01536c743713816aad41cd4','Fixture')
const anchor={start,keys:JSON.parse(fixture).keys.map(k=>createPublicKey(k))}
const store=await openStore(folder,anchor)
try {
  const envelope=JSON.parse(store.latest().envelope)
  authorize(envelope,anchor,null)
  const files=new Map()
  for (const [path,length,keys] of envelope.body.entries) {
    const parts=[]
    for (const key of keys) parts.push(await store.read(key))
    const data=Buffer.concat(parts)
    need(data.length===length,'Size')
    files.set(path,data)
  }
  const app=await pack(files)
  need(app.root===envelope.body.root&&files.size===52,'Root')
  const h=createHash('sha256').update('TEST-app-218/1/'+challenge)
  for(const [key,bytes] of app.blocks){
    const b=await store.read(key)
    need(b.equals(bytes),'Block mismatch')
    h.update(key).update(b)
  }
  console.log(JSON.stringify({scope:'local-review-only',root:app.root,files:files.size,
    blocks:app.blocks.size,challenge,response:h.digest('hex')}))
} finally {await store.close()}
