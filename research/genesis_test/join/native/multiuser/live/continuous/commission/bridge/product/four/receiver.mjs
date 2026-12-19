// Review-only signer-free C1 receiver. No direct TCP listener or WebSocket listener.
import { createLibp2p } from 'libp2p'
import { sourceBoundTcp } from './source-tcp.mjs'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { identify } from '@libp2p/identify'
import { peerIdFromString } from '@libp2p/peer-id'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { circuitRelayTransport } from '@libp2p/circuit-relay-v2'
import { discoveryService } from './route-availability.mjs'

const stopAfter = 600000
function requireThat (ok) { if (!ok) throw Error('Unapproved C1 circuit receiver') }
function approvedIP (ip, lab) {
  if (lab) return ip === '127.0.0.1'
  const octets = String(ip).split('.').map(Number)
  if (octets.length !== 4 || octets.join('.') !== ip ||
    !octets.every(n => Number.isInteger(n) && n >= 0 && n <= 255)) return false
  return octets[0] === 10 || (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31) ||
    (octets[0] === 192 && octets[1] === 168)
}
function approvedPeer (id) {
  requireThat(typeof id === 'string' && peerIdFromString(id).toString() === id)
  return id
}

export async function openC1Receiver ({ plan, privateKey, authorized, signal, attach, discoveryDigest, approvedSource }) {
  const now = Date.now()
  requireThat(privateKey && typeof authorized === 'function' && typeof attach === 'function' &&
    signal instanceof AbortSignal && Number.isSafeInteger(plan?.end) && plan.end > now &&
    plan.end - now <= stopAfter && ['private-overlay', 'loopback-review'].includes(plan.profile))
  const end = plan.end
  const self = peerIdFromPrivateKey(privateKey).toString()
  const lab = plan.profile === 'loopback-review'
  const native=sourceBoundTcp({profile:plan.profile,source:plan.sourceAddress,approvedSource})
  requireThat(Array.isArray(plan.relays) && plan.relays.length >= 1 && plan.relays.length <= 2 &&
    Array.isArray(plan.readers) && plan.readers.length >= 1 && plan.readers.length <= 2)
  const readers = [...new Set(plan.readers.map(approvedPeer))]
  const relays = plan.relays.map(({ ip, port, id }) => {
    requireThat(approvedIP(ip, lab) && Number.isInteger(port) &&
      (lab ? port >= 1024 && port <= 65535 : port === 4401))
    return { id: approvedPeer(id), address: '/ip4/' + ip + '/tcp/' + port + '/p2p/' + id }
  })
  const identities = [self, ...readers, ...relays.map(r => r.id)]
  requireThat(readers.length === plan.readers.length && new Set(identities).size === identities.length)
  const listen = relays.map(r => r.address + '/p2p-circuit')
  const inbound = new Map(readers.map(id => [id, new Set(listen.map(m => m+'/p2p/'+id))]))
  const inboundAddrs = new Set([...inbound.values()].flatMap(values => [...values]))
  const relayDials = new Map(relays.map(r => [r.id, r.address]))
  const deadline = AbortSignal.timeout(Math.max(1, end - Date.now()))
  const control = AbortSignal.any([signal, deadline])
  let closed
  const live = () => {
    try { return !closed && !control.aborted && Date.now() < end && authorized() === true }
    catch { return false }
  }
  requireThat(live())
  const checkIn = (id, conn) => !live() ||
    inbound.get(id.toString())?.has(conn.remoteAddr.toString()) !== true
  const checkOut = (id, conn) => !live() ||
    relayDials.get(id.toString()) !== conn.remoteAddr.toString()
  const node = await createLibp2p({
    start: false, privateKey,
    addresses: { listen },
    transports: [native, circuitRelayTransport({ discoverRelays: 0 })],
    connectionEncrypters: [noise()], streamMuxers: [yamux()],
    services: { identify: identify({ runOnLimitedConnection: true }),
      ...(discoveryDigest ? { pubsub:discoveryService(discoveryDigest) } : {}) },
    connectionManager: { maxConnections: 6, maxParallelDials: 1 },
    connectionGater: {
      denyDialPeer: id => !live() || !relayDials.has(id.toString()),
      denyDialMultiaddr: ma => !live() || ![...relayDials.values()].includes(ma.toString()),
      denyOutboundConnection: checkOut, denyOutboundEncryptedConnection: checkOut,
      denyOutboundUpgradedConnection: checkOut,
      denyInboundConnection: maConn => !live() || !inboundAddrs.has(maConn.remoteAddr.toString()),
      denyInboundEncryptedConnection: checkIn, denyInboundUpgradedConnection: checkIn
    }
  })
  const guard = setInterval(() => { if (!live()) automaticStop() }, 100)
  function stop () {
    clearInterval(guard)
    closed ??= Promise.resolve().then(()=>node.stop())
    return closed
  }
  function automaticStop () { void stop().catch(() => { process.exitCode = 1 }) }
  control.addEventListener('abort', automaticStop, { once:true })
  function admitted (conn) {
    return !closed && live() && conn.status === 'open' && conn.direct === false &&
      conn.limits != null && !checkIn(conn.remotePeer, conn)
  }
  try {
    // Host attaches only a pinned, read-only handler before reservations start.
    await attach(node, admitted, new Set(readers))
    requireThat(live())
    await node.start()
    requireThat(live())
    // libp2p may otherwise report start despite a failed reservation.
    const actual = node.getMultiaddrs().map(String)
    requireThat(listen.every(route => actual.includes(route+'/p2p/'+self)))
    return { stop, peerId: self, routes: actual }
  } catch (error) {
    await stop()
    throw error
  }
}
