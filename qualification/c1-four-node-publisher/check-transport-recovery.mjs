// Exercise the shipped ten-CID profile in a temporary, isolated store. No listener.
import assert from 'node:assert/strict'
import {mkdtemp, readFile, rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {generate} from './fixture.mjs'
import {openStore, replica} from './replica.mjs'
import {routes} from './client-policy.mjs'
import {transferWindow} from './relay-window.mjs'

process.umask(0o077)
const home = await mkdtemp(join(tmpdir(), 'four-transport-'))
const unit = 1 << 20
let store, ledger
try {
  const fixture = join(home, 'fixture')
  const root = await generate(fixture)
  const manifest = JSON.parse(await readFile(join(fixture, root)))
  const keys = new Set([root, ...manifest.proofs])
  assert.equal(keys.size, 10)
  const dir = join(home, 'copy')
  store = await openStore(dir)
  const copy = () => replica(store, () => true, () => false, root)
  const reader = copy()
  const damaged = manifest.proofs[5]
  await assert.rejects(reader.recover(k => k === damaged ? Buffer.of(0) : readFile(join(fixture, k))))
  assert.equal(reader.ready(), false)
  await assert.rejects(store.get(damaged))
  await reader.recover(k => readFile(join(fixture, k)))
  assert.equal(reader.ready(), true)
  await store.stop()
  await rm(fixture, {recursive: true})
  store = await openStore(dir)
  const restored = copy()
  await restored.recover()
  assert.equal(restored.ready(), true)
  for (const key of keys) assert((await store.get(key)).length > 0)
  const route = {target: {id: 'A'.repeat(46)}, relays: [{ip:'10.1.1.1', id:'B'.repeat(46), port:4401}]}
  assert.throws(() => routes(route))
  const [only, extra] = routes({...route, circuitOnly:true})
  assert.equal(extra, undefined)
  assert.equal(only.via, route.relays[0].id)
  const now = Date.now()
  const limits = {start: now, end: now + 120000, bytes: 2 * unit, digest: 'ab'.repeat(32)}
  const file = join(home, 'quota.db')
  ledger = transferWindow(file, limits, {initialize: true})
  assert(ledger.charge('fetch', 'mirror', unit))
  ledger.close()
  ledger = transferWindow(file, limits)
  assert(ledger.charge('serve', 'client', unit))
  assert.equal(ledger.charge('serve', 'client', unit), false)
  ledger.stop()
  ledger.close()
  ledger = transferWindow(file, limits)
  assert.equal(ledger.allowed(), false)
  console.log('PASS transport only: corrupt object refused, 10 CIDs reopened offline, circuit-only routing, persisted debit and STOP')
} finally {
  ledger?.close()
  await store?.stop()
  await rm(home, {recursive:true, force:true})
}
