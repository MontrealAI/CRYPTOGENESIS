// A separate, operator-enabled TEST mirror or relay. No validator, wallet or admission code.
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { lstat } from 'node:fs/promises'
import { once } from 'node:events'
import { DatabaseSync } from 'node:sqlite'
import { bounded } from './observer.mjs'
import { lines } from './pipe.mjs'
import { check, connect, encode, ensure, hash, identity, network, protocol, publish, read, share, valid } from './swarm.mjs'

// Visibility follows an authenticated local native process. Rebuild this disposable disk
// index on restart. Partial rows never become retrievable, even during an asynchronous import.
export class ExportIndex {
  constructor(dir,policy) {
    this.dir = dir
    this.t = policy
    this.db = new DatabaseSync('')
    this.db.exec('PRAGMA cache_size=-2048; CREATE TABLE proof(cid TEXT PRIMARY KEY, h INTEGER NOT NULL) WITHOUT ROWID')
    this.insert = this.db.prepare('INSERT OR IGNORE INTO proof VALUES (?,?)')
    this.query = this.db.prepare('SELECT 1 FROM proof WHERE cid=? AND h<=?')
  }
  has(key) {
    return !!this.query.get(key, this.head?.height ?? 0)
  }
  close() { this.db.close() }

  async advance(event) {
    ensure(event.state === 'verified_history' && event.writes === false && event.current_balance === null, 'Native result required')
    const t = check(this.t,event.target)
    const last = this.head?.height ?? 0
    ensure(t.height > last, 'Stale provider result')
    let cursor = t.root, profile = this.profile, row
    this.db.exec('BEGIN')
    try {
      const take = async (key,h) => {
        const data = await read(this.dir,key)
        this.insert.run(key,h)
        return data
      }
      const parts = ['seals','receipts','checkpoints']
      for (let h=t.height; h>last; h--) {
        const buf = await take(cursor,h)
        ensure(buf.length <= 4096, 'Chunk bound')
        row = JSON.parse(buf)
        profile ??= row.profile
        ensure(row.schema === 'node-native-chunk-1' && row.height === h && valid(row.profile) &&
          row.profile === profile && Object.keys(row).length === 7, 'Wrong chunk')
        for (const part of parts) {
          const data = await take(row[part],h)
          if (h === t.height && part === 'checkpoints') {
            ensure(JSON.parse(data).statement.block_id === t.tip, 'Different checkpoint')
          }
        }
        cursor = row.previous
      }
      ensure(cursor === (this.head?.root ?? null), 'Broken history')
      if (!last) {
        const first = {schema:'join-native-history-1',profile}
        for (const part of parts) first[part] = [row[part]]
        ensure(encode(first).equals(await take(t.first,1)), 'Different first manifest')
        ensure(JSON.parse(await take(profile,1)).chain === t.chain, 'Different network')
      }
      this.db.exec('COMMIT')
      this.head = t
      this.profile = profile
    } catch (e) {
      this.db.exec('ROLLBACK')
      throw e
    }
  }
}

export function placement(raw,digest,role,id) {
  ensure(hash(raw) === digest, 'Placement pin required')
  const p = JSON.parse(raw)
  ensure(['relay','provider'].includes(role) && p.schema === 'node-native-placement-1' && p.role === role &&
    p.peer === id && valid(p.first) && typeof p.chain === 'string' && p.chain.length && p.listen &&
    (role === 'provider' || !p.via), 'Role or placement')
  const config = network({binding:digest,protocol,allowed:p.allowed,listen:p.listen,via:p.via,routes:[]},{digest})
  return {config,policy:p}
}

async function run([role,dir,identityPath,path,digest,...extra]) {
  process.umask(0o077)
  ensure(!extra.length, 'Arguments')
  const {key,id} = await identity(identityPath)
  const {config,policy} = placement(await bounded(path),digest,role,id)
  if (role === 'provider') {
    const s = await lstat(dir)
    ensure(s.isDirectory() && s.uid === process.getuid() && !(s.mode & 0o077), 'Private export directory')
  } else ensure(dir === '-', 'No proof directory for relay')
  const peer = await connect({pins:{cid:policy.first}},config,key,role==='relay',()=>{})
  let view,timer,busy=false
  const announce = async () => {
    if (!view?.head || busy) return
    busy = true
    try { await publish(peer,view.head,policy) }
    catch { console.error('Announcement unavailable, retrying on the next interval') }
    finally { busy = false }
  }
  try {
    if (role === 'relay') {
      await Promise.race([once(process,'SIGINT'), once(process,'SIGTERM')])
      return
    }
    view = new ExportIndex(dir,policy)
    await share(peer,dir,{objects:view},()=>{})
    timer = setInterval(announce,15000)
    // Only a pipe from the verified local follower. Never connect stdin to a remote peer.
    for await (const line of lines()) {
      const event = JSON.parse(line)
      if (event.state !== 'verified_history') continue
      await view.advance(event)
      await announce()
    }
  } finally {
    clearInterval(timer)
    await peer.node.stop()
    view?.close()
  }
}
if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  await run(process.argv.slice(2))
}
