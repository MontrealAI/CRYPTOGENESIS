// Review-only C1 client routing policy. No sockets, I/O, trust retrieval or writes.
export const MAX_DIAL_MS = 1800
export const MAX_SESSION_MS = 600000
const peerPattern = /^[1-9A-HJ-NP-Za-km-z]{24,96}$/
const networkCodes = new Set(['ECONNREFUSED', 'ECONNRESET', 'ENETUNREACH', 'EHOSTUNREACH', 'ETIMEDOUT'])

function check (ok) { if (!ok) throw new Error('Unapproved C1 client route') }
function privateIP (ip) {
  if (typeof ip !== 'string') return false
  const numbers = ip.split('.').map(Number)
  if (numbers.length !== 4 || numbers.join('.') !== ip ||
    !numbers.every(n => Number.isInteger(n) && n >= 0 && n <= 255)) return false
  return numbers[0] === 10 || (numbers[0] === 172 && numbers[1] >= 16 && numbers[1] <= 31) ||
    (numbers[0] === 192 && numbers[1] === 168)
}
function tuple ({ ip, port, id }) {
  check(privateIP(ip) && port === 4401 && peerPattern.test(id))
  return '/ip4/' + ip + '/tcp/' + port + '/p2p/' + id
}
export function routes (plan) {
  check(plan && Array.isArray(plan.relays) && plan.relays.length >= 1 && plan.relays.length <= 2)
  const peers = [plan.target, ...plan.relays]
  check(new Set(peers.map(p => p.id)).size === peers.length &&
    new Set(peers.map(p => p.ip)).size === peers.length)
  check(peerPattern.test(plan.target.id))
  const direct = plan.circuitOnly===true ? [] : [Object.freeze({ id: plan.target.id, address: tuple(plan.target), via: null, transit: null })]
  return Object.freeze([...direct, ...plan.relays.map(relay => Object.freeze({
    id: plan.target.id, via: relay.id, transit: tuple(relay),
    address: tuple(relay) + '/p2p-circuit/p2p/' + plan.target.id
  }))])
}
export function confirm (conn, route) {
  check(conn?.remotePeer?.toString() === route.id &&
    conn?.remoteAddr?.toString() === route.address &&
    conn.status === 'open' && conn.direct === (route.via === null) &&
    (route.via === null || conn.limits != null))
}
export function mayRetry (error, depth = 0) {
  if (depth > 3 || !error) return false
  if (error instanceof AggregateError) {
    return error.errors.length > 0 && error.errors.every(e => mayRetry(e, depth + 1))
  }
  return networkCodes.has(error.code) || (error.cause != null && mayRetry(error.cause, depth + 1))
}
