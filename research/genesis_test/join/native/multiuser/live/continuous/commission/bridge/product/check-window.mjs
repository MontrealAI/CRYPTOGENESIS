import assert from 'node:assert/strict'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { relayWindow, startMeteredRelay } from './relay-window.mjs'
import { createRelay } from './relay.mjs'
import { createLibp2p } from 'libp2p'

const dir = mkdtempSync(join(tmpdir(), 'private-window-'))
try {
  const path = join(dir, 'quota')
  const size = 4194304
  const config = { digest: 'a'.repeat(64), start: Date.now()-1, end: Date.now()+60000, bytes: 2*size }
  const init = { initialize: true }
  assert.throws(() => relayWindow(path, config))
  const a = relayWindow(path, config, init)
  assert.throws(() => relayWindow(path, config, init))
  for (const change of [{digest:'b'.repeat(64)}, {end:config.end+1}, {bytes:3*size}]) {
    assert.throws(() => relayWindow(path, {...config, ...change}))
  }
  const b = relayWindow(path, config)
  assert.equal(a.reserve(1), false)
  const ids = await Promise.all([0,1].map(async () => (await createLibp2p({start:false})).peerId))
  const policy = { ...a, address:'10.0.0.1', port:8443, signal:new AbortController().signal,
    peers: ids.map((id,i) => ({id:id.toString(),ip:'10.0.0.'+(i+2)})) }
  const node = await createRelay(policy)
  const gate = node.components.connectionGater
  assert.equal(await gate.denyOutboundRelayedConnection(...ids), false)
  assert.equal(b.reserve(size), true)
  assert.equal(await gate.denyOutboundRelayedConnection(...ids), true)
  a.close()
  const c = relayWindow(path, config)
  assert.equal(c.reserve(size), false)
  b.stop()
  assert.equal(c.allowed(), false)
  b.close()
  c.close()
  const d = relayWindow(path, config)
  assert.equal(d.allowed(), false)
  d.close()
  await assert.rejects(startMeteredRelay(path, config, { digest:'wrong' }), /Wrong profile/)
  const race = join(dir, 'race')
  const one = { ...config, bytes:size }
  relayWindow(race, one, init).close()
  const child = `
    import { relayWindow } from './relay-window.mjs'
    const w = relayWindow(process.argv[1], JSON.parse(process.argv[2]))
    console.log(w.reserve(4194304))
    w.close()
  `
  const results = await Promise.all(Array.from({length:6}, async () => {
    const args = ['--input-type=module','-e',child,race,JSON.stringify(one)]
    const result = await promisify(execFile)(process.execPath,args,{cwd:import.meta.dirname})
    return result.stdout.trim()
  }))
  assert.deepEqual(results.sort(), ['false','false','false','false','false','true'])
  const expired = relayWindow(join(dir,'past'), {...config,start:1,end:2}, init)
  assert.equal(expired.reserve(size), false)
  expired.close()
  console.log('PASS relay gate, shared charges, restart, binding, stop and expiry')
} finally { rmSync(dir, {recursive:true,force:true}) }
