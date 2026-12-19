// Private TEST only. No wallet, validator, public bootstrap or automatic start.
import { isIPv4 } from 'node:net'
import { createLibp2p } from 'libp2p'
import { tcp } from '@libp2p/tcp'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { identify } from '@libp2p/identify'
import { peerIdFromString } from '@libp2p/peer-id'
import { circuitRelayServer } from '@libp2p/circuit-relay-v2'

function local (ip) {
  if (!isIPv4(ip)) return false
  const [a, b] = ip.split('.').map(Number)
  return a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168)
}

// The trusted host owns independent admission, durable stop, deadline and traffic limits.
export async function createRelay ({ address, port, peers, allowed, reserve, signal, mesh }) {
  // A single pinned peer over a host-local tunnel. Never route circuits here.
  const tunnel = mesh?.tunnel === true
  if ((tunnel ? address !== '127.0.0.1' : !local(address)) || !Number.isInteger(port) || port < 1024 || port > 65535 ||
      !Array.isArray(peers) || (tunnel ? peers.length !== 1 : peers.length < 2 || peers.length > 8) ||
      typeof allowed !== 'function' || typeof reserve !== 'function' || !(signal instanceof AbortSignal)) throw Error('Private relay policy required')
  const roster = new Map()
  for (const { id, ip } of peers) {
    if ((tunnel ? ip !== address : !local(ip) || ip === address) || peerIdFromString(id).toString() !== id ||
        roster.has(id)) throw Error('Invalid relay peer')
    roster.set(id, ip)
  }
  const ips = new Set(roster.values())
  const live = () => {
    try { return !signal.aborted && allowed() === true } catch { return false }
  }
  const ipOf = conn => conn.remoteAddr.toString().match(/^\/ip4\/([0-9.]+)\/tcp\/\d+(?:\/p2p\/[^/]+)?$/)?.[1]
  const deny = (id, conn) => !live() || !roster.has(id.toString()) || roster.get(id.toString()) !== ipOf(conn)
  const node = await createLibp2p({
    start: false, privateKey: mesh?.identity,
    peerDiscovery: mesh?.discovery ?? [],
    addresses: { listen: mesh?.outboundOnly ? [] : ['/ip4/' + address + '/tcp/' + port] },
    connectionManager: { maxConnections: 8, maxParallelDials: 1 },
    connectionGater: {
      denyDialMultiaddr: ma => !live() || !mesh?.routes.has(ma.toString()),
      denyOutboundConnection: (id, c) => !mesh || deny(id, c),
      denyOutboundEncryptedConnection: (id, c) => !mesh || deny(id, c),
      denyOutboundUpgradedConnection: (id, c) => !mesh || deny(id, c),
      denyInboundConnection: c => !live() || !ips.has(ipOf(c)),
      denyInboundEncryptedConnection: deny,
      denyInboundUpgradedConnection: deny,
      denyInboundRelayReservation: id => !live() || !roster.has(id.toString()),
      denyOutboundRelayedConnection: async (a, b) => {
        if (!live() || a.equals(b) || !roster.has(a.toString()) || !roster.has(b.toString())) return true
        try {
          // Charge the full per-circuit allowance before a STOP stream can open.
          return await reserve(4194304, a.toString(), b.toString()) !== true || !live()
        } catch { return true }
      }
    },
    transports: [tcp()], connectionEncrypters: [noise()], streamMuxers: [yamux()],
    services: {
      identify: identify(),
      ...(mesh ? { pubsub: mesh.pubsub } : {}),
      ...(tunnel ? {} : { relay: circuitRelayServer({
        hopTimeout: 5000, maxInboundHopStreams: 4, maxOutboundStopStreams: 4,
        reservations: { maxReservations: 8, reservationTtl: 120000,
          applyDefaultLimit: true, defaultDurationLimit: 60000, defaultDataLimit: 4n * 1048576n }
      }) })
    }
  })
  return node
}

export async function superviseRelay (policy, ready) {
  const node = await createRelay(policy)
  const live = () => !policy.signal.aborted && policy.allowed() === true
  if (!live()) throw Error('Relay not approved')
  try {
    await node.start()
    if (!live()) throw Error('Relay authorization ended')
    ready(node.peerId.toString())
    while (live()) await new Promise(resolve => setTimeout(resolve, 100))
  } finally {
    await node.stop()
  }
}
