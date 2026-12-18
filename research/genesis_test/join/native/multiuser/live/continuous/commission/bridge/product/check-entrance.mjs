import assert from 'node:assert/strict'
import { chmodSync, mkdtempSync, rmSync, symlinkSync, unlinkSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { enroll, resume, startEntrance } from './entrance.mjs'
import { transferWindow, relayWindow } from './relay-window.mjs'

const dir = mkdtempSync(join(tmpdir(), 'entrance-'))
try {
  const id = await enroll(dir)
  await assert.rejects(enroll(dir))
  assert.equal(peerIdFromPrivateKey(resume(dir, id)).toString(), id)
  assert.throws(() => resume(dir, 'other'))
  const key = join(dir, 'transport.pb')
  chmodSync(key, 0o644)
  assert.throws(() => resume(dir, id))
  chmodSync(key, 0o600)
  const file = join(dir, 'transfers.db')
  const unit = 1 << 20
  const cfg = { digest:'a'.repeat(64), start:Date.now()-1, end:Date.now()+60000, bytes:4*unit }
  assert.throws(() => transferWindow(file, cfg))
  const a = transferWindow(file, cfg, {initialize:true})
  assert.throws(() => relayWindow(file, cfg))
  assert.throws(() => transferWindow(file, {...cfg,bytes:8*unit}))
  assert.equal(a.charge('fetch', id, 1), false)
  assert.equal(a.charge('other', id, unit), false)
  const b = transferWindow(file, cfg)
  for (let i=0;i<2;i++) {
    assert.equal(a.charge('serve', id, unit), true)
    assert.equal(b.charge('fetch', id, unit), true)
  }
  a.close()
  const c = transferWindow(file, cfg)
  assert.equal(c.charge('fetch', id, unit), false)
  b.stop()
  assert.equal(c.allowed(), false)
  b.close()
  c.close()
  await assert.rejects(startEntrance(dir,id,cfg,cfg,{}), /Wrong transfer/)
  unlinkSync(key)
  assert.throws(() => resume(dir, id))
  symlinkSync(file, key)
  assert.throws(() => resume(dir, id))
  console.log('PASS transport identity, private state, separate durable transfer charges and stop')
} finally { rmSync(dir,{recursive:true,force:true}) }

// Disposable profile beside copied modules. Never touch an installed roles.json.
import { copyFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { pathToFileURL } from 'node:url'
const tmp = mkdtempSync(join(tmpdir(), 'offline-node-'))
try {
  for (const name of ['entrance','mesh','heads','relay-window','relay']) {
    copyFileSync(join(import.meta.dirname,name+'.mjs'),join(tmp,name+'.mjs'))
  }
  for (const name of ['node_modules','gossip']) symlinkSync(join(import.meta.dirname,name),join(tmp,name))
  const peers = []
  for (const i of [2,3]) {
    const sub = join(tmp,String(i))
    mkdirSync(sub,{mode:0o700})
    peers.push({id:await enroll(sub),ip:'10.0.0.'+i})
  }
  const id = await enroll(tmp)
  const profile = JSON.stringify({schema:'private-node-1',gateway:null,
    relay:{peers,address:'10.0.0.1',port:8443}})
  writeFileSync(join(tmp,'roles.json'),profile)
  const digest = createHash('sha256').update(profile).digest('hex')
  const relay = {digest,start:Date.now()-1,end:Date.now()+60000,bytes:4<<20}
  const transfer = {...relay,digest:'b'.repeat(64)}
  relayWindow(join(tmp,'relay.db'),relay,{initialize:true}).close()
  transferWindow(join(tmp,'transfers.db'),transfer,{initialize:true}).close()
  const approval = {digest,transferDigest:transfer.digest,seeds:[],outboundOnly:true,
    allowed:()=>true,signal:new AbortController().signal,
    native:{first:'bafkrei'+'a'.repeat(52),floor:()=>null,receive:()=>{throw Error('offline')}}}
  const api = await import(pathToFileURL(join(tmp,'entrance.mjs')))
  const handle = await api.startEntrance(tmp,id,relay,transfer,approval)
  try { assert.equal(handle.peerId,id) } finally { await handle.stop() }
  await assert.rejects(api.startEntrance(tmp,id,relay,transfer,approval),/No active approval/)
  console.log('PASS isolated outbound-only start, no seeds, persistent shutdown')
} finally { rmSync(tmp,{recursive:true,force:true}) }
