// Local Linux telemetry. Separate conservative proof reservations from observed
// host traffic. Neither counter can authorize exposure or guarantee a billing cap.
import { lstatSync, readdirSync, readFileSync, statfsSync } from 'node:fs'
import { join } from 'node:path'

const MiB=1048576
const valid=n=>Number.isSafeInteger(n) && n>=0
const requireValue=ok=>{if (!ok) throw Error('Resource accounting unavailable')}

export function allocation(root) {
  const start=lstatSync(root)
  requireValue(start.isDirectory())
  // Count directories, incomplete files, IPFS pins, SQLite, local backups,
  // scratch and settings. Never traverse a symlink or an unrelated mount.
  let bytes=0,backup=0
  function visit(path,isBackup) {
    let st
    try { st=lstatSync(path) } catch(e) { if (e.code==='ENOENT' && path!==root) return; throw e }
    requireValue(st.dev===start.dev && !st.isSymbolicLink())
    bytes+=st.blocks*512
    if(isBackup) backup+=st.blocks*512
    if(st.isDirectory()) {
      let names
      try { names=readdirSync(path) } catch(e) { if(e.code==='ENOENT' && path!==root)return; throw e }
      for(const name of names) visit(join(path,name),isBackup || (path===root && name==='backups'))
    }
  }
  visit(root,false)
  requireValue(valid(bytes) && valid(backup))
  return {bytes,backup}
}

export class Space {
  constructor(root,cap) {
    this.root=root
    this.cap=cap
    this.refresh()
  }
  refresh() {
    this.measured=allocation(this.root)
    this.pending=0
    this.at=Date.now()
    return this.measured
  }
  // Avoid walking the entire archive for every object. The filesystem quota
  // remains mandatory for concurrent backups, metadata and native scratch.
  reserve(n) {
    requireValue(valid(n) && n<=MiB)
    const charge=n+32768
    if(this.pending>=8*MiB || Date.now()-this.at>30000 ||
       this.measured.bytes+this.pending+charge>this.cap) this.refresh()
    const fs=statfsSync(this.root)
    if(this.measured.bytes+this.pending+charge>this.cap ||
       fs.bsize*fs.bavail<16*MiB+charge) throw Error('Disk reserve')
    this.pending+=charge
  }
}

export function counters(text) {
  const rows=[]
  for(const line of text.trimEnd().split('\n').slice(2)) {
    const [name,fields]=line.trim().split(':')
    if(name==='lo') continue
    requireValue(name && fields)
    const values=fields.trim().split(/\s+/).map(Number)
    requireValue(values.length===16 && values.every(valid))
    rows.push([name,values[0],values[8]])
  }
  return rows
}

export function trafficDelta(previous,current) {
  let bytes=0,reset=false
  const prior=new Map(previous.map(([key,rx,tx])=>[key,[rx,tx]]))
  for(const [key,rx,tx] of current) {
    const last=prior.get(key)
    if(!last || rx<last[0] || tx<last[1]) {
      reset=true
      bytes+=rx+tx
    } else bytes+=rx-last[0]+tx-last[1]
    prior.delete(key)
  }
  requireValue(valid(bytes))
  return {bytes,reset:reset || prior.size!==0}
}

function linux() {
  return {boot:readFileSync('/proc/sys/kernel/random/boot_id','utf8').trim(),
    rows:counters(readFileSync('/proc/net/dev','utf8'))}
}

export class HostTraffic {
  constructor(db,read=linux) {
    this.db=db
    this.read=read
    db.exec('CREATE TABLE IF NOT EXISTS host_meter(id INTEGER PRIMARY KEY, day INTEGER, sample TEXT, bytes INTEGER, gap INTEGER)')
    this.last=db.prepare('SELECT * FROM host_meter WHERE id=1').get()
  }
  sample(day) {
    const old=this.last, data=this.read(), sample=JSON.stringify(data)
    requireValue(valid(day) && (!old || old.day<=day))
    if(old && old.day===day && old.sample===sample) return old
    const prior=old && JSON.parse(old.sample)
    // On a reboot count all currently visible bytes, even when the new
    // counters are higher. Preserve the last daily total across process exits.
    const sameBoot=prior && prior.boot===data.boot
    const delta=trafficDelta(sameBoot?prior.rows:[],data.rows)
    const bytes=(old?.day===day?old.bytes:0)+(old?delta.bytes:0)
    const gap=Number(!old || !sameBoot || delta.reset || !data.rows.length ||
      (old.day===day && old.gap===1))
    requireValue(valid(bytes))
    this.db.prepare('INSERT OR REPLACE INTO host_meter VALUES(1,?,?,?,?)').run(day,sample,bytes,gap)
    return this.last={day,sample,bytes,gap}
  }
}
