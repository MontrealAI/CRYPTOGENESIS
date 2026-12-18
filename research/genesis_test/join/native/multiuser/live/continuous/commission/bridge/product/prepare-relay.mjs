import { createRelay } from './relay.mjs'
import { buffer } from 'node:stream/consumers'
import assert from 'node:assert/strict'
const config = JSON.parse(await buffer(process.stdin))
const relay = await createRelay({ ...config, signal: new AbortController().signal,
  allowed: () => false, reserve: () => false })
assert.equal(relay.status, 'stopped')
assert.deepEqual(relay.getMultiaddrs(), [])
assert.equal(relay.services.relay.isStarted(), false)
