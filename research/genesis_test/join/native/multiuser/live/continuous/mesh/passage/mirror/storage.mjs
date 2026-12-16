import { fileURLToPath } from 'node:url'
// Only the local native child can commit a target. Helia stores one physical copy.
import { createHash } from 'node:crypto'
import { spawn } from 'node:child_process'
import { mkdtemp, rm, statfs } from 'node:fs/promises'
import { join } from 'node:path'
import { once } from 'node:events'
import { createInterface } from 'node:readline'
import { isDeepStrictEqual as same } from 'node:util'
import { CID } from 'multiformats/cid'
import { FsBlockstore } from 'blockstore-fs'
import { Archive, cid, need, target, valid } from './archive.mjs'
import { floorCheck } from './operator.mjs'

const max = 1048576
export const sha = b => createHash('sha256').update(b).digest('hex')
export const positive = n => Number.isSafeInteger(n) && n > 0

export class Contribution {
  constructor(db) {
    this.db=db
    db.exec("CREATE TABLE IF NOT EXISTS delivered(route TEXT PRIMARY KEY, reads INTEGER, bytes INTEGER, at INTEGER)")
  }
  record(route,n) {
    need(['direct','relay'].includes(route) && positive(n) && n<=max,'Invalid contribution')
    this.db.prepare(`INSERT INTO delivered VALUES(?,1,?,?) ON CONFLICT(route) DO UPDATE SET
      reads=reads+1,bytes=bytes+excluded.bytes,at=excluded.at`).run(route,n,Date.now())
  }
  summary() {
    const result={direct:0,relay:0,bytes:0,last:null}
    for(const r of this.db.prepare('SELECT * FROM delivered ORDER BY at').all()) {
      need(['direct','relay'].includes(r.route) && positive(r.bytes) && positive(r.reads),'Invalid contribution')
      result[r.route]=r.reads
      result.bytes+=r.bytes
      result.last={route:r.route,at:r.at}
    }
    return result
  }
}

export class Meter {
  constructor(db, cap) {
    need(positive(cap),'Traffic allowance')
    this.db = db
    this.cap = cap
    db.exec('CREATE TABLE IF NOT EXISTS denied(dir TEXT PRIMARY KEY, day INTEGER, cap INTEGER)')
    db.exec('CREATE TABLE IF NOT EXISTS traffic(day INTEGER PRIMARY KEY, inbound INTEGER DEFAULT 0, outbound INTEGER DEFAULT 0)')
  }
  usage() {
    const day = Math.floor(Date.now()/86400000)
    const last = this.db.prepare('SELECT * FROM traffic ORDER BY day DESC LIMIT 1').get()
    need(!last || day >= last.day, 'Check clock')
    return last?.day === day ? last : {day,inbound:0,outbound:0}
  }
  limits() {
    const {day,inbound,outbound}=this.usage()
    const refused=this.db.prepare('SELECT dir FROM denied WHERE day=? AND cap>=?').all(day,this.cap)
    const full=inbound+outbound>=this.cap
    return {full,partial:!full && refused.some(r=>r.dir==='out'),
      intake:full || inbound>=Math.floor(this.cap*0.75) || refused.some(r=>r.dir==='in')}
  }
  charge(dir, n) {
    const {day,inbound,outbound} = this.usage()
    need(positive(n) && ['in','out'].includes(dir),'Invalid traffic charge')
    if(n>this.cap-inbound-outbound || (dir==='in' && inbound+n>Math.floor(this.cap*0.75))) {
      this.db.prepare('INSERT OR REPLACE INTO denied VALUES(?,?,?)').run(dir,day,this.cap)
      throw Error('Traffic quota')
    }
    this.db.prepare('INSERT OR REPLACE INTO traffic VALUES(?,?,?)').run(day,
      inbound+(dir==='in'?n:0),outbound+(dir==='out'?n:0))
  }
  async take(fetch, key, limit) {
    // Reserve the maximum successful object before asking a peer. A process
    // interruption or failed request leaves the entire reservation in place.
    const day = this.usage().day
    this.charge('in',limit)
    const {bytes,path} = await fetch(key)
    need(['direct','relay','offline'].includes(path) && bytes.length <= limit && cid(bytes)===key,'Peer mismatch')
    this.db.prepare('UPDATE traffic SET inbound=inbound-? WHERE day=?').run(limit-bytes.length,day)
    return {bytes,path}
  }
}

class Native {
  async start(folder,pins,digest) {
    this.scratch=await mkdtemp(join(folder,'replay-'))
    this.p=spawn('python',['-P','-B','-u',fileURLToPath(new URL('./native.py',import.meta.url)),
      this.scratch,pins,digest],{stdio:['pipe','pipe','inherit']})
    this.done=once(this.p,'close')
    this.p.stdin.on('error',()=>{})
    this.input=createInterface({input:this.p.stdout,crlfDelay:Infinity})[Symbol.asyncIterator]()
  }
  async replay(t, read) {
    const send=data=>this.p.stdin.write(JSON.stringify(data)+'\n')
    send(t)
    for (;;) {
      const {done,value}=await this.input.next()
      need(!done && value.length<=4096,'Native verification stopped')
      const line=JSON.parse(value)
      if (line.verified) {
        need(same(line.verified,t) && positive(line.executed),'Unexpected native result')
        return line.executed
      }
      need(valid(line.read) && [4096,max].includes(line.limit),'Unknown proof request')
      const b=await read(line.read,line.limit)
      send({bytes:b.toString('base64')})
    }
  }
  async close() {
    if (this.p) {
      this.p.stdin.end()
      this.p.kill('SIGTERM')
      await this.done
    }
    if (this.scratch) await rm(this.scratch,{recursive:true,force:true})
  }
}

export class Mirror {
  static async open(opts) {
    const m=new Mirror()
    m.opts=opts
    m.paths={direct:0,relay:0,offline:0}
    m.repaired=0
    m.available=false
    m.store=await Archive.open(opts.dir,opts.disk)
    try {
      m.meter=new Meter(m.store.db,opts.traffic)
      m.contribution=new Contribution(m.store.db)
      m.blocks=new FsBlockstore(join(opts.dir,'blocks'))
      m.store.db.exec('CREATE TABLE IF NOT EXISTS policy(id INTEGER PRIMARY KEY, pin TEXT, selection INTEGER)')
      const row=m.store.db.prepare('SELECT pin,selection FROM policy WHERE id=1').get()
      need(!row || (row.pin===opts.digest && row.selection===opts.through),'Different chain or selection')
      if (!row) m.store.db.prepare('INSERT INTO policy VALUES(1,?,?)').run(opts.digest,opts.through)
      return m
    } catch (e) { await m.store.close(); throw e }
  }

  async pull(k,limit) {
    need(valid(k),'Invalid reference')
    const {bytes,path}=await this.meter.take(this.opts.fetch,k,limit)
    this.paths[path]++
    return bytes
  }

  async load(k,limit=max) {
    need(valid(k),'Invalid reference')
    const a=this.store
    const prior=a.db.prepare('SELECT size,visible FROM objects WHERE k=?').get(k)
    if (prior) {
      need(prior.size<=limit,'Oversize proof')
      try {
        const b=await a.pinned(k,limit)
        need(b.length===prior.size,'Retained size')
        return b
      } catch {
        if (prior.visible) this.available=false
      }
    }
    const space=await statfs(a.dir)
    need(space.bavail*space.bsize > 16777216+limit,'Disk reserve')
    this.opts.space?.reserve(prior?.size || limit)
    const b=await this.pull(k,prior?.size || limit)
    if (!prior) {
      need(a.bytes+b.length<=a.quota,'Payload quota')
      a.db.prepare('INSERT INTO objects(k,size) VALUES(?,?)').run(k,b.length)
      a.bytes+=b.length
    } else need(b.length===prior.size,'Recovery size')
    const id=CID.parse(k)
    // A damaged block may still have a pin. Replace only its checked CID bytes.
    await this.blocks.put(id,b)
    if (!await a.node.pins.isPinned(id)) for await (const _ of a.node.pins.add(id,{depth:0})) {}
    const checked=await a.pinned(k,limit)
    if (prior) this.repaired++
    return checked
  }

  async selection(floor) {
    target(floor)
    const n=this.opts.through
    need(Number.isSafeInteger(n) && n>=0 && n<=floor.height,'Selected height')
    if (!n || n===floor.height) return floor
    // Follow hashes backwards from the independent anchor. Do not retain unrelated suffixes.
    let k=floor.root
    for (let h=floor.height;h>n;--h) {
      const row=JSON.parse(await this.pull(k,4096))
      need(row.height===h && valid(row.previous),'Invalid selection')
      k=row.previous
    }
    const row=JSON.parse(await this.load(k,4096))
    const cp=JSON.parse(await this.load(row.checkpoints))
    return target({...floor,height:n,root:k,tip:cp.statement.block_id})
  }

  async boot(floor) {
    this.available=false
    this.floor=target(floor)
    const head=this.store.head
    need(!head || (head.first===floor.first && head.chain===floor.chain),'Wrong retained chain')
    let desired=floor
    if (this.opts.through) {
      // Persist a derived selection only after successful verification, tied to the exact approved floor.
      this.store.db.exec('CREATE TABLE IF NOT EXISTS selected(id INTEGER PRIMARY KEY, floor TEXT, edge TEXT)')
      const prior=this.store.db.prepare('SELECT * FROM selected WHERE id=1').get()
      if (prior) {
        need(same(JSON.parse(prior.floor),floor),'Different selection anchor')
        desired=target(JSON.parse(prior.edge))
      } else desired=await this.selection(floor)
      need(desired.height===this.opts.through && (!head || same(head,desired)), 'Different selected prefix')
    }
    this.child=new Native()
    await this.child.start(this.opts.temp,this.opts.pins,this.opts.digest)
    if (head) {
      await this.child.replay(head,(k,n)=>this.load(k,n))
      await this.store.audit(head)
      if (head.height>=desired.height) await floorCheck(this.store,desired)
    }
    if (!head || head.height<desired.height) await this.advance(desired)
    if (this.opts.through) this.store.db.prepare('INSERT OR REPLACE INTO selected VALUES(1,?,?)')
      .run(JSON.stringify(floor),JSON.stringify(desired))
    this.available=true
  }

  async advance(t) {
    target(t)
    const a=this.store
    need(!a.head || (!this.opts.through && t.height>a.head.height),'Stale or frozen')
    const count=await this.child.replay(t,(k,n)=>this.load(k,n))
    need(count===t.height-(a.head?.height || 0),'Native delta')
    // All inputs were reserved and pinned by load. The fallback directory is empty.
    await a.ingest(this.child.scratch,t)
    await floorCheck(a,t)
    if (!this.available) await a.audit(t)
    this.available=true
  }

  async scrub() {
    const a=this.store
    try { const v=await a.audit(a.head);this.available=true;return v }
    catch {
      this.available=false
      for (const {k} of a.db.prepare('SELECT k FROM objects WHERE visible=1').iterate()) await this.load(k)
      const checked=await a.audit(a.head)
      this.available=true
      return checked
    }
  }

  async serve(k,route) {
    need(this.available,'Mirror offline')
    let b
    try { b=await this.store.get(k) }
    catch (e) {
      if (e.message!=='Unknown proof') this.available=false
      throw e
    }
    need(this.available,'Mirror offline')
    this.opts.guard?.()
    this.meter.charge('out',b.length)
    return b
  }

  async close() {
    try { await this.child?.close() } finally { await this.store.close() }
  }
}
