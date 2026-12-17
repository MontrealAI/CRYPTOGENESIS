// Signer-free, local IPFS custody for the linked TEST graph. No wallet or consensus API.
import { createHash } from 'node:crypto'
import { constants } from 'node:fs'
import { lstat, open, realpath } from 'node:fs/promises'
import { isAbsolute, join } from 'node:path'
import { DatabaseSync } from 'node:sqlite'
import { createHeliaLight } from 'helia/light'
import { FsBlockstore } from 'blockstore-fs'
import { FsDatastore } from 'datastore-fs'
import { CID } from 'multiformats/cid'
import { create } from 'multiformats/hashes/digest'

const limit = 1048576
const parts = ['checkpoints','receipts','seals']
export const valid = k => typeof k === 'string' && /^bafkrei[a-z2-7]{52}$/.test(k)
const hash = b => createHash('sha256').update(b).digest()
export const cid = b => CID.createV1(0x55, create(0x12, hash(b))).toString()
const encode = obj => Buffer.from(JSON.stringify(obj))
export function need(ok, msg) { if (!ok) throw Error(msg) }

export async function file(path, max = limit) {
  const fd = await open(path, constants.O_RDONLY | constants.O_NONBLOCK | constants.O_NOFOLLOW)
  try {
    const info = await fd.stat()
    need(info.isFile() && info.size > 0 && info.size <= max, 'Object size or type')
    const b = Buffer.alloc(info.size + 1)
    need((await fd.read(b)).bytesRead === info.size, 'Short or changing input')
    return b.subarray(0,info.size)
  } finally { await fd.close() }
}

export function target(t) {
  need(Object.keys(t).sort().join() === 'chain,first,height,root,schema,tip' &&
    t.schema === 'node-native-target-1' && valid(t.first) && valid(t.root) &&
    [t.chain,t.tip].every(k=>typeof k === 'string' && /^[0-9a-f]{96}:[0-9a-f]{96}$/.test(k)) &&
    Number.isSafeInteger(t.height) && t.height > 0, 'Target format')
  return t
}

export async function anchor(path, sha) {
  const b = await file(path,2048)
  need(hash(b).toString('hex') === sha, 'Independent target digest required')
  return target(JSON.parse(b))
}

function header(b, height, profile) {
  need(b.length <= 4096, 'Oversized header')
  const row = JSON.parse(b)
  need(row.schema === 'node-native-chunk-1' && Object.keys(row).length === 7 &&
    row.height === height && (height === 1 ? row.previous === null : valid(row.previous)) &&
    valid(row.profile) && (!profile || profile === row.profile) && parts.every(k=>valid(row[k])),
    'Wrong linked header')
  return row
}

// Reconstruct original canonical v1 links only while they fit the original client.
// Later linked headers have no dependency on this bounded compatibility buffer.
function legacy(profile) {
  const m = {checkpoints:[],profile,receipts:[],schema:'join-native-history-1',seals:[]}
  let size = encode(m).length
  return (row, materialize = true) => {
    size += m.seals.length ? 186 : 183
    if (size > limit) return null
    for (const part of parts) m[part].push(row[part])
    if (!materialize) return true
    const b = encode(m)
    need(b.length === size,'Unexpected legacy encoding')
    return b
  }
}

export class Archive {
  static async open(dir, quota) {
    const st = await lstat(dir)
    need(isAbsolute(dir) && dir === await realpath(dir) && st.isDirectory() &&
      st.uid === process.getuid() && !(st.mode & 0o077), 'Dedicated private directory required')
    need(Number.isSafeInteger(quota) && quota > 0, 'Explicit payload budget required')
    const a = new Archive()
    a.quota = quota
    a.dir = dir
    a.db = new DatabaseSync(join(dir,'custody.sqlite'))
    try {
      a.db.exec(`
        PRAGMA locking_mode=EXCLUSIVE;
        PRAGMA synchronous=FULL;
        PRAGMA temp_store=FILE;
        PRAGMA cache_size=-2048;
        CREATE TABLE IF NOT EXISTS head(id INTEGER PRIMARY KEY CHECK(id=1), target TEXT);
        CREATE TABLE IF NOT EXISTS objects(k TEXT PRIMARY KEY, size INTEGER NOT NULL, visible INTEGER DEFAULT 0) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS links(h INTEGER PRIMARY KEY,k TEXT UNIQUE,old TEXT UNIQUE,body TEXT);
        CREATE TEMP TABLE stage(h INTEGER PRIMARY KEY,k TEXT UNIQUE,old TEXT UNIQUE,body TEXT);
        CREATE TEMP TABLE included(k TEXT PRIMARY KEY) WITHOUT ROWID;
        BEGIN EXCLUSIVE; COMMIT;
      `)
      const row = a.db.prepare('SELECT target FROM head WHERE id=1').get()
      a.head = row ? target(JSON.parse(row.target)) : null
      a.bytes = a.db.prepare('SELECT coalesce(sum(size),0) AS bytes FROM objects').get().bytes
      need(a.bytes <= quota, 'Existing reservations exceed budget')
      a.node = createHeliaLight({blockstore:new FsBlockstore(join(dir,'blocks')),
        datastore:new FsDatastore(join(dir,'pins'))})
      await a.node.start()
      return a
    } catch (err) { a.db.close(); throw err }
  }

  async close() { try { await this.node.stop() } finally { this.db.close() } }

  async pinned(key, max=limit) {
    need(valid(key),'Invalid CID')
    const id = CID.parse(key)
    need(await this.node.pins.isPinned(id),'Missing IPFS pin')
    const data = []
    let n = 0
    for await (const part of this.node.blockstore.get(id,{offline:true})) {
      n += part.byteLength
      need(n <= max, 'Object exceeds bound')
      data.push(part)
    }
    const b = Buffer.concat(data,n)
    need(cid(b) === key,'Damaged IPFS object')
    return b
  }

  async ingest(source, t, afterPin) {
    need(!this.busy,'Archive update in progress')
    this.busy = true
    try {
      target(t)
      const dir = await realpath(source)
      need(dir === source && dir !== this.dir && !dir.startsWith(this.dir+'/') &&
        !this.dir.startsWith(dir+'/'), 'Separate direct source required')
      const last = this.head?.height ?? 0
      if (last) {
        need(t.first === this.head.first && t.chain === this.head.chain && t.height >= last,
          'Rollback or different chain')
        if (t.height === last) {
          need(t.root === this.head.root && t.tip === this.head.tip,'Changed head')
          return {advanced:0,added:0}
        }
      }
      const db = this.db
      db.exec('DELETE FROM stage; DELETE FROM included')
      const included = db.prepare('INSERT OR IGNORE INTO included VALUES (?)')
      const reserved = db.prepare('SELECT size,visible FROM objects WHERE k=?')
      const reserve = db.prepare('INSERT INTO objects(k,size) VALUES (?,?)')
      let added = 0
      const take = async (key,max=limit) => {
        need(valid(key),'Malformed reference')
        const id = CID.parse(key)
        const old = reserved.get(key)
        if (!old || !(await this.node.pins.isPinned(id))) {
          need(!old?.visible,'Missing retained pin')
          const b = await file(join(dir,key),max)
          need(cid(b) === key,'Source CID mismatch')
          if (!old) {
            need(this.bytes + b.length <= this.quota,'Payload quota')
            reserve.run(key,b.length)
            this.bytes += b.length
          }
          await this.node.blockstore.put(id,b)
          for await (const _ of this.node.pins.add(id,{depth:0})) {}
          added++
          afterPin?.(added)
        }
        const b = await this.pinned(key,max)
        need(b.length === (old || reserved.get(key)).size,'Reserved size mismatch')
        included.run(key)
        return b
      }
      let k = t.root, profile, row
      const stage = db.prepare('INSERT INTO stage(h,k,body) VALUES(?,?,?)')
      for (let h=t.height; h>last; --h) {
        const b = await take(k,4096)
        row = header(b,h,profile)
        profile ??= row.profile
        stage.run(h,k,b.toString())
        for (const part of parts) {
          const data = await take(row[part])
          if (part === 'checkpoints' && h === t.height) {
            const cp = JSON.parse(data).statement
            need(cp.chain_id === t.chain && cp.height === h && cp.block_id === t.tip,
              'Different terminal checkpoint')
          }
        }
        k = row.previous
      }
      need(k === (this.head?.root ?? null),'Unrelated branch')
      if (!last) {
        need(JSON.parse(await take(profile)).chain === t.chain,'Different native profile')
        need((await take(t.first)).equals(legacy(profile)(row)), 'First manifest mismatch')
      } else {
        const prev = await this.pinned(k,4096)
        header(prev,last,profile)
      }
      // Store only the 59-byte lookup key for an old receipt, never a second full prefix.
      const prefix = legacy(profile)
      const update = db.prepare('UPDATE stage SET old=? WHERE h=?')
      const rows = db.prepare('SELECT h,body FROM links UNION ALL SELECT h,body FROM stage ORDER BY h')
      for (const current of rows.iterate()) {
        const b = prefix(JSON.parse(current.body), current.h > last)
        if (!b) break
        if (current.h > last) update.run(cid(b),current.h)
      }
      db.exec('BEGIN IMMEDIATE')
      try {
        db.exec('INSERT INTO links SELECT * FROM stage; UPDATE objects SET visible=1 WHERE k IN (SELECT k FROM included)')
        db.prepare('INSERT OR REPLACE INTO head VALUES(1,?)').run(JSON.stringify(t))
        db.exec('COMMIT')
      } catch (err) { db.exec('ROLLBACK'); throw err }
      this.head = {...t}
      return {advanced:t.height-last,added}
    } finally { this.busy = false }
  }

  // Only committed members can leave the store. Unknown keys never reach a remote service.
  async get(key) {
    need(valid(key),'Malformed CID')
    if (this.db.prepare('SELECT 1 FROM objects WHERE k=? AND visible=1').get(key)) {
      return this.pinned(key)
    }
    const alias = this.db.prepare('SELECT h FROM links WHERE old=?').get(key)
    need(alias,'Unknown proof')
    let prefix, result
    for (const row of this.db.prepare('SELECT h,body FROM links WHERE h<=? ORDER BY h').iterate(alias.h)) {
      const chunk = JSON.parse(row.body)
      prefix ??= legacy(chunk.profile)
      result = prefix(chunk,row.h === alias.h)
      need(result,'Original object exceeds historical client limit')
    }
    need(result && cid(result) === key,'Damaged legacy index')
    return result
  }

  async audit(expected) {
    target(expected)
    const t = this.head
    need(t && Object.keys(t).every(k=>t[k] === expected[k]), 'Unconfirmed retained target')
    const db = this.db
    db.exec('DROP TABLE IF EXISTS temp.checked; CREATE TEMP TABLE checked(k TEXT PRIMARY KEY) WITHOUT ROWID')
    const add = db.prepare('INSERT OR IGNORE INTO checked VALUES(?)')
    const check = async key => {
      const b = await this.pinned(key)
      need(db.prepare('SELECT size FROM objects WHERE k=? AND visible=1').get(key)?.size === b.length,
        'Unpublished or inconsistent object')
      add.run(key)
      return b
    }
    let k = t.root, profile
    const at = db.prepare('SELECT * FROM links WHERE h=?')
    for (let h=t.height; h; --h) {
      const b = await check(k), row = header(b,h,profile)
      const index = at.get(h)
      need(index?.k === k && index.body === b.toString(), 'Incorrect header index')
      profile ??= row.profile
      for (const part of parts) {
        const data = await check(row[part])
        if (part === 'checkpoints' && h === t.height) {
          const cp = JSON.parse(data).statement
          need(cp.chain_id === t.chain && cp.height === h && cp.block_id === t.tip,'Checkpoint')
        }
      }
      k = row.previous
    }
    need(JSON.parse(await check(profile)).chain === t.chain,'Profile')
    await check(t.first)
    const prefix = legacy(profile)
    let aliases = 0, expanded = 0
    for (const row of db.prepare('SELECT * FROM links ORDER BY h').iterate()) {
      const b = prefix(JSON.parse(row.body))
      need(row.h <= t.height && (b ? cid(b) : null) === row.old,'Changed prefix')
      if (row.h === 1) need(row.old === t.first,'First root')
      else if (b) { aliases++; expanded += b.length }
    }
    const summary = db.prepare('SELECT count(*) objects, sum(size) bytes FROM objects WHERE visible=1').get()
    need(summary.objects === db.prepare('SELECT count(*) n FROM checked').get().n,'Extra published keys')
    return {height:t.height,...summary,aliases,expanded,reserved:this.bytes}
  }
}
