// No socket. Exercise the actual Circuit Relay v2 HOP and STOP streams in memory.
import { buffer } from 'node:stream/consumers'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { createLibp2p } from 'libp2p'
import { streamPair, pbStream } from '@libp2p/utils'
import { multiaddr } from '@multiformats/multiaddr'
import { HopMessage, StopMessage, Status } from './node_modules/@libp2p/circuit-relay-v2/dist/src/pb/index.js'
import { createRelay, superviseRelay } from './relay.mjs'

const identity = async () => (await createLibp2p({ start: false })).peerId
const [src, dst, other] = await Promise.all([identity(), identity(), identity()])
const stop = new AbortController()
let active = false, available = 4194304
const policy = { reserve (bytes) {
  if (bytes > available) return false
  available -= bytes
  return true
}, address: '10.0.0.1', port: 8443, signal: stop.signal, allowed: () => active,
  peers: [src, dst].map((id, i) => ({ id: id.toString(), ip: '10.0.0.' + (i + 2) })) }
await assert.rejects(createRelay({ ...policy, address: '0.0.0.0' }))
await assert.rejects(superviseRelay(policy, () => assert.fail()), /not approved/)
const node = await createRelay(policy)
assert.equal(node.status, 'stopped')
assert.deepEqual(node.getMultiaddrs(), [])
const relay = node.services.relay
const gater = relay.components.connectionGater
const address = multiaddr('/ip4/10.0.0.2/tcp/8888')
assert(await gater.denyInboundRelayReservation(src))
active = true
assert(!await gater.denyInboundEncryptedConnection(src, { remoteAddr: address }))
assert(await gater.denyInboundEncryptedConnection(dst, { remoteAddr: address }))
assert(await gater.denyInboundRelayReservation(other))
assert(!await gater.denyInboundRelayReservation(dst))
const opts = { signal: AbortSignal.timeout(4000) }
async function hop (id) {
  const [a, b] = await streamPair()
  const sender = pbStream(a)
  const running = relay.onHop(b, { remoteAddr: address, remotePeer: id })
  await sender.pb(HopMessage).write({ type: HopMessage.Type.CONNECT,
    peer: { id: dst.toMultihash().bytes, addrs: [] } }, opts)
  const response = await sender.pb(HopMessage).read(opts)
  await running
  return [response, sender.unwrap()]
}
assert.equal((await hop(src))[0].status, Status.NO_RESERVATION)
relay.reservationStore.reserve(dst, multiaddr('/ip4/10.0.0.3/tcp/8889'))
assert.equal((await hop(other))[0].status, Status.PERMISSION_DENIED)
const [end, middle] = await streamPair()
relay.components.connectionManager.getConnections = peer => peer.equals(dst)
  ? [{ remotePeer: dst, newStream: async () => middle }] : []
async function accept () {
  const target = pbStream(end)
  const control = target.pb(StopMessage)
  const req = await control.read(opts)
  assert.equal(req.type, StopMessage.Type.CONNECT)
  assert.deepEqual([...req.peer.id], [...src.toMultihash().bytes])
  await control.write({ type: StopMessage.Type.STATUS, status: Status.OK }, opts)
  return target.unwrap()
}
const [[answer, a], b] = await Promise.all([hop(src), accept()])
assert.equal(answer.status, Status.OK)
assert.equal(answer.limit.data, 4194304n)
assert.equal(answer.limit.duration, 60000)
async function exchange (from, to, data) {
  const ready = new Promise((resolve, reject) => {
    to.addEventListener('message', e => resolve(Buffer.from(e.data.subarray())), { once: true })
    opts.signal.addEventListener('abort', () => reject(Error('Relay timeout')), { once: true })
  })
  from.send(data)
  assert.deepEqual(await ready, data)
}
const proof = process.argv[2] === '--proof'
const data = proof ? await buffer(process.stdin) : Buffer.alloc(16384, 42)
assert(data.length > 0 && data.length <= 1048576)
if (proof) assert.equal(createHash('sha256').update(data).digest('hex'), process.argv[3])
await exchange(a, b, Buffer.from(proof ? process.argv[3] : 'historical TEST request'))
for (let i = 0; i < data.length; i += 16384) await exchange(b, a, data.subarray(i, i + 16384))
console.log('Forwarded bytes', data.length)
assert.equal(available, 0)
assert.equal((await hop(src))[0].status, Status.PERMISSION_DENIED)
stop.abort()
assert(await gater.denyOutboundRelayedConnection(src, dst))
await relay.stop()
assert.equal(node.status, 'stopped')
console.log('PASS private circuit v2 HOP, STOP, both directions, admission, limits, shutdown. In-memory only.')
