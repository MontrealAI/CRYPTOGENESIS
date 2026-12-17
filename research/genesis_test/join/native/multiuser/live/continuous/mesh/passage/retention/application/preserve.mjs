// The approval record and public key set come from outside the delivery channel.
import { createHash, verify } from 'node:crypto'
import { join } from 'node:path'
import { DatabaseSync } from 'node:sqlite'
import { FsBlockstore } from 'blockstore-fs'
import { FsDatastore } from 'datastore-fs'
import { createHeliaLight } from 'helia/light'
import { CID } from 'multiformats/cid'
import { need, cid, valid } from '../archive.mjs'
import { chunk, pack } from './unixfs.mjs'

export const digest = b=>createHash('sha256').update(b).digest('hex')
export const record = body=>Buffer.from(JSON.stringify(body))
export function authorize({body,signatures},anchor,head) {
  const bytes = record(body), id = digest(bytes)
  need(bytes.length<=65536 && body.schema==='sovereign-test-app-1' &&
    body.compat==='node-access-1' && Number.isSafeInteger(body.version) && body.version>0 &&
    body.entries.length<=128 && signatures.length<=3,'Profile')
  const keys = anchor.keys
  need(keys.length===3 && keys.every(k=>k.type==='public'&&k.asymmetricKeyType==='ed25519') &&
    new Set(keys.map(k=>k.export({format:'der',type:'spki'}).toString('hex'))).size===3,'Independent keys')
  need(keys.filter(k=>signatures.some(s=>verify(null,bytes,k,Buffer.from(s,'base64')))).length>=2,'Approvals')
  if (!head) need(id===anchor.start,'Independent starting release')
  else need(id===head.id || (body.version===head.version+1 && body.previous===head.id &&
    body.root!==head.root),'Continuity')
  return id
}
export async function openStore(path,anchor,quota=96<<20) {
  need(Number.isSafeInteger(quota)&&quota>0,'Quota')
  const db = new DatabaseSync(join(path,'app.db'))
  db.exec('PRAGMA locking_mode=EXCLUSIVE; PRAGMA synchronous=FULL; BEGIN EXCLUSIVE; COMMIT;'+
    'CREATE TABLE IF NOT EXISTS objects(k TEXT PRIMARY KEY,n INTEGER);'+
    'CREATE TABLE IF NOT EXISTS releases(version INTEGER PRIMARY KEY,id TEXT,root TEXT,envelope TEXT)')
  // Recheck the approval chain on reopen. A database alone is never a trust anchor.
  try {
    let prior=null
    for (const row of db.prepare('SELECT * FROM releases ORDER BY version').iterate()) {
      const stored=JSON.parse(row.envelope)
      need(authorize(stored,anchor,prior)===row.id && stored.body.version===row.version &&
        stored.body.root===row.root,'Local history')
      prior=row
    }
  } catch (e) { db.close(); throw e }
  const node = createHeliaLight({blockstore:new FsBlockstore(join(path,'blocks')),
    datastore:new FsDatastore(join(path,'pins'))})
  await node.start()
  const latest = ()=>db.prepare('SELECT * FROM releases ORDER BY version DESC LIMIT 1').get()
  const bs = node.blockstore
  async function read(key) {
    const id = CID.parse(key), parts = []
    let n=0
    for await (const part of bs.get(id,{offline:true})) {
      n+=part.length
      need(n<=chunk,'Oversize block')
      parts.push(part)
    }
    const bytes = Buffer.concat(parts)
    need(digest(bytes)===Buffer.from(id.multihash.digest).toString('hex'),'Corrupt block')
    return bytes
  }
  let busy=false
  async function preserve(envelope,get,consent=false) {
    need(consent===true&&!busy,'Help preserve the network / Aider à préserver le réseau')
    busy=true
    try {
      const copy=structuredClone(envelope)
      const {body}=copy, head=latest(), id=authorize(copy,anchor,head)
      const files=new Map(), fetched=new Map()
      let total=0
      for (const [name,size,keys] of body.entries) {
        need(Number.isSafeInteger(size)&&size>0&&keys.length===Math.ceil(size/chunk)&&
          (total+=size)<=Math.min(quota,64<<20),'Payload limit')
        const parts=[]
        for (const key of keys) {
          need(valid(key),'Raw CID')
          let data=fetched.get(key)
          if (!data) {
            try { data=await read(key) }
            catch {
              data=await get(key)
              need(Buffer.isBuffer(data)&&data.length<=chunk&&cid(data)===key,'Source mismatch')
              fetched.set(key,data)
            }
          }
          parts.push(data)
        }
        const b=Buffer.concat(parts)
        need(b.length===size,'Length')
        files.set(name,b)
      }
      const app=await pack(files)
      need(app.root===body.root&&record(app.entries).equals(record(body.entries)),'Directory mismatch')
      const reserve=db.prepare('INSERT OR IGNORE INTO objects VALUES (?,?)')
      db.exec('BEGIN')
      try {
        for (const [key,b] of app.blocks) reserve.run(key,b.length)
        need(db.prepare('SELECT sum(n) AS n FROM objects').get().n<=quota,'Retention quota')
        db.exec('COMMIT')
      } catch(e) { db.exec('ROLLBACK'); throw e }
      for (const [key,b] of app.blocks) {
        const c=CID.parse(key)
        let ok=false
        try { ok=(await read(key)).equals(b) } catch {}
        if (!ok) {
          if (await bs.has(c)) await bs.delete(c)
          await bs.put(c,b)
        }
        if (!await node.pins.isPinned(c))
          for await (const _ of node.pins.add(c,{depth:0})) {}
        need(await node.pins.isPinned(c)&&(await read(key)).equals(b),'Pin audit')
      }
      if (head?.id!==id) db.prepare('INSERT INTO releases VALUES (?,?,?,?)')
        .run(body.version,id,body.root,JSON.stringify(copy))
      return {files,root:app.root,downloaded:fetched.size}
    } finally { busy=false }
  }
  return {preserve,latest,read,async close(){try{await node.stop()}finally{db.close()}}}
}
