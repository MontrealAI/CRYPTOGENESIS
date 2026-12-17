import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, writeFileSync, rmSync, symlinkSync, unlinkSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { DatabaseSync } from 'node:sqlite'
import { Space, HostTraffic, allocation, counters, trafficDelta } from './resources.mjs'
import { Contribution, Meter } from './storage.mjs'

const base=mkdtempSync(join(tmpdir(),'test-local-'))
let db
try {
  const volume=new Space(base,4*1048576)
  volume.reserve(1024)
  mkdirSync(join(base,'backups'))
  writeFileSync(join(base,'backups','copy'),Buffer.alloc(32768,1))
  const current=allocation(base)
  assert(current.bytes>=current.backup && current.backup>=32768)
  const tiny=new Space(base,current.bytes)
  assert.throws(()=>tiny.reserve(1),/Disk reserve/)
  assert.equal(allocation(base).backup,current.backup)
  const other=join(base,'outside')
  symlinkSync(tmpdir(),other)
  assert.throws(()=>allocation(base))
  unlinkSync(other)

  const bench=join(base,'meter.db')
  db=new DatabaseSync(bench)
  const contribution=new Contribution(db)
  contribution.record('direct',100)
  contribution.record('relay',200)
  assert.throws(()=>contribution.record('socket',100))
  let meter=new Meter(db,1000)
  meter.charge('in',600)
  assert.throws(()=>meter.charge('in',151),/Traffic quota/)
  meter.charge('out',399)
  assert.throws(()=>meter.charge('out',2),/Traffic quota/)
  assert.deepEqual(meter.limits(),{full:false,partial:true,intake:true})
  const rows=counters('head\nhead\n  lo: 15 0 0 0 0 0 0 0 15 0 0 0 0 0 0 0\n  en0: 1 0 0 0 0 0 0 0 2 0 0 0 0 0 0 0\n')
  assert.deepEqual(rows,[['en0',1,2]])
  assert.deepEqual(trafficDelta(rows,[['en0',5,7]]),{bytes:9,reset:false})
  let data={boot:'one',rows}
  let host=new HostTraffic(db,()=>data)
  assert.equal(host.sample(1).gap,1)
  data={boot:'one',rows:[['en0',5,7]]}
  assert.equal(host.sample(1).bytes,9)
  db.close()
  db=new DatabaseSync(bench)
  host=new HostTraffic(db,()=>data)
  assert.equal(host.sample(1).bytes,9)
  data={boot:'two',rows:[['en0',10,20]]}
  assert.equal(host.sample(1).bytes,39)
  assert.throws(()=>host.sample(0))
  assert.equal(host.sample(2).bytes,0)
  assert.equal(new HostTraffic(db).sample(3).gap,1)
  const saved=new Contribution(db).summary()
  assert.equal(saved.direct,1)
  assert.equal(saved.relay,1)
  assert.equal(saved.bytes,300)
  meter=new Meter(db,1000)
  assert(meter.limits().partial)
  meter.charge('out',1)
  assert(meter.limits().full)
  assert.throws(()=>meter.charge('out',1),/Traffic quota/)
  assert.equal(new Meter(db,2000).limits().partial,false)
  console.log('Local allocation, backup, quota refusal, host counters, restart and delivery counters passed')
} finally {
  if(db?.isOpen) db.close()
  rmSync(base,{force:true,recursive:true})
}
