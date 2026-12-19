// Review-only native C1 Internet-overlay dialer. Imports exact inherited B2 dependencies.
// Connection only: no transactions, protocol calls, listener or use of unapproved seed data.
import { createLibp2p } from 'libp2p'
import { sourceBoundTcp } from './source-tcp.mjs'
import { noise } from '@libp2p/noise'
import { yamux } from '@libp2p/yamux'
import { identify } from '@libp2p/identify'
import { peerIdFromString } from '@libp2p/peer-id'
import { circuitRelayTransport } from '@libp2p/circuit-relay-v2'
import { multiaddr } from '@multiformats/multiaddr'
import { routes, confirm, mayRetry, MAX_DIAL_MS, MAX_SESSION_MS } from './client-policy.mjs'

export async function openC1Dialer ({ plan, identity, approvedSource, authorized, chargeAttempt, signal }) {
  const at = Date.now()
  if (!identity || typeof authorized !== 'function' || typeof chargeAttempt !== 'function' ||
    !(signal instanceof AbortSignal) || !Number.isSafeInteger(plan.end) ||
    plan.end <= at || plan.end - at > MAX_SESSION_MS) throw Error('No approved C1 client trial')
  const native=sourceBoundTcp({profile:'private-overlay',source:plan.sourceAddress,approvedSource})
  const deadline = plan.end
  const order = routes(plan)
  const pinned = new Set(order.flatMap(r => r.via ? [r.id, r.via] : [r.id]))
  for (const id of pinned) {
    if (peerIdFromString(id).toString() !== id) throw Error('Noncanonical configured peer')
  }
  const addresses = new Set(order.flatMap(r => r.transit ? [r.transit, r.address] : [r.address]))
  const expire = new AbortController()
  const control = AbortSignal.any([signal, expire.signal])
  const live = () => {
    try { return !control.aborted && Date.now() < deadline && authorized() === true }
    catch { return false }
  }
  if (!live()) throw Error('No approved C1 client trial')
  const node = await createLibp2p({
    start: false, privateKey: identity,
    addresses: { listen: [] },
    transports: [native, circuitRelayTransport({ discoverRelays: 0 })],
    connectionEncrypters: [noise()], streamMuxers: [yamux()],
    services: { identify: identify({ runOnLimitedConnection: true }) },
    connectionManager: { maxConnections: 4, maxParallelDials: 1 },
    connectionGater: {
      denyDialPeer: id => !live() || !pinned.has(id.toString()),
      denyDialMultiaddr: addr => !live() || !addresses.has(addr.toString()),
      denyInboundConnection: () => true
    }
  })
  const timer = setTimeout(() => expire.abort(), Math.max(0, deadline - Date.now()))
  let closed, attempted = false
  function shutdown () {
    clearTimeout(timer)
    clearInterval(guard)
    if (!closed) {
      closed = Promise.resolve().then(() => node.stop())
      expire.abort()
    }
    return closed
  }
  function onWithdrawal () { void shutdown().catch(() => { process.exitCode = 1 }) }
  const guard = setInterval(() => { if (!live()) onWithdrawal() }, 100)
  control.addEventListener('abort', onWithdrawal, { once: true })
  try {
    if (!live()) throw Error('C1 approval withdrawn')
    await node.start()
    if (!live()) throw Error('C1 approval withdrawn')
  } catch (error) { await shutdown(); throw error }
  return {
    stop: shutdown,
    // Use a fresh instance for deliberate forced-route trials. No transaction replay.
    async connect ({ forceRelay } = {}) {
      if (!live() || attempted) throw Error('C1 trial is not available')
      const choices = forceRelay === undefined ? order : order.filter(r => r.via === forceRelay)
      if (!choices.length) throw Error('Unapproved forced C1 route')
      attempted = true
      for (const route of choices) {
        if (!live() || chargeAttempt() !== true || !live()) {
          await shutdown()
          throw Error('C1 allowance withdrawn')
        }
        const cap = Math.min(MAX_DIAL_MS, deadline - Date.now())
        if (cap < 1) break
        const timeout = AbortSignal.timeout(cap)
        const bounded = AbortSignal.any([control, timeout])
        let conn, hop
        try {
          if (route.transit) {
            hop = await node.dial(multiaddr(route.transit), { force: true, signal: bounded })
            confirm(hop, { id: route.via, address: route.transit, via: null })
          }
          conn = await node.dial(multiaddr(route.address), { force: true, signal: bounded })
          confirm(conn, route)
          if (!live() || bounded.aborted) throw Error('C1 approval withdrawn')
          // Only the caller knows the chain/proof trust pins. No writes or retries here.
          return { connection: conn, path: route.via ? 'circuit' : 'direct', relay: route.via }
        } catch (error) {
          conn?.abort(error)
          hop?.abort(error)
          if (!live() || !(mayRetry(error) || (!conn && timeout.aborted && error.name === 'AbortError'))) {
            await shutdown()
            throw error
          }
        }
      }
      await shutdown()
      throw Error('Approved C1 routes unavailable')
    }
  }
}
