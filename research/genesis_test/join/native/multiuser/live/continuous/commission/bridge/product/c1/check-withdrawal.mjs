// Private loopback only. Never run during the no-listener staging installer.
import assert from 'node:assert/strict'
import { createServer } from 'node:https'
import { createConnection } from 'node:net'
import { once } from 'node:events'
import { setImmediate } from 'node:timers/promises'
import { closeGateway } from './listener-lifecycle.mjs'

const pending = createServer()
try {
  let bound = false
  pending.on('listening', () => { bound = true })
  pending.listen(0, '127.0.0.1')
  assert.equal(pending.listening, false)
  await closeGateway(pending, new Set())
  await setImmediate()
  assert.equal(bound, false, 'withdrawal must cancel an in-progress bind')
  assert.equal(pending.address(), null)
} finally { await closeGateway(pending, new Set()) }

const active = createServer({ handshakeTimeout: 10000 })
const sockets = new Set()
active.on('connection', socket => {
  sockets.add(socket)
  socket.once('close', () => sockets.delete(socket))
})
active.listen(0, '127.0.0.1')
await once(active, 'listening')
const port = active.address().port
const client = createConnection(port, '127.0.0.1')
try {
  await once(client, 'connect')
  const closed = once(client, 'close', { signal: AbortSignal.timeout(1500) })
  await Promise.all([closeGateway(active, sockets), closed])
  await assert.rejects(once(createConnection(port, '127.0.0.1'), 'connect'),
    error => error.code === 'ECONNREFUSED')
  assert.equal(active.listening, false)
} finally { client.destroy(); await closeGateway(active, sockets) }

await assert.rejects(closeGateway({
  close(callback) { callback(Error('withdrawal unconfirmed')) },
  closeAllConnections () {}
}, new Set()), /withdrawal unconfirmed/)
console.log('PASS: canceled pending listener, closed active listener and pre-TLS socket, and propagated unexpected closure error')
