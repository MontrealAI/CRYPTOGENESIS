// Private TEST transport. A signed announcement is a hint, never finality.
import { lpStream } from '@libp2p/utils'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'

const protocol = '/sovereign/test/native-chunk/1.0.0'
const limit = 1 << 20
const valid = k => typeof k === 'string' && /^bafkrei[a-z2-7]{52}$/.test(k)
const height = h => Number.isSafeInteger(h) && h > 0
const digest = async data => CID.createV1(0x55, await sha256.digest(data)).toString()
function check (ok) { if (!ok) throw Error('Native TEST transport refused') }

export function headTopic (first) {
  check(valid(first))
  return '/sovereign/test/native-head/1/' + first
}

// All archive callbacks are supplied by the trusted local operator.
// read() exposes only indexed public objects. charge() reserves a full
// response in the host ledger before either sending or requesting it.
export async function attachHeads (node, names, active, policy) {
  const { first, floor, read, charge, receive } = policy
  check(typeof floor === 'function' && typeof charge === 'function' &&
    (typeof read === 'function' || typeof receive === 'function'))
  const topic = headTopic(first)
  const pub = node.services.pubsub
  let closed = false, busy = false, serving = 0
  const live = () => !closed && active()
  const hints = new Map()
  function message ({ detail: m }) {
    try {
      if (!live() || m.topic !== topic || m.type !== 'signed' || m.data.length > 200) return
      const id = m.from.toString()
      if (!names.has(id)) return
      const { h, link, at } = JSON.parse(Buffer.from(m.data))
      if (height(h) && valid(link) && Number.isSafeInteger(at) &&
          Math.abs(Date.now() - at) <= 30000 && at > (hints.get(id)?.at ?? 0)) {
        hints.set(id, { h, link, at })
      }
    } catch {}
  }
  async function debit (direction, peer) {
    check(live() && names.has(peer) && await charge(direction, peer, limit) === true && live())
  }
  if (read) await node.handle(protocol, async (stream, connection) => {
    if (!live() || serving >= 2) return stream.abort(Error('Unavailable'))
    serving++
    try {
      const peer = connection.remotePeer.toString()
      const opts = { signal: AbortSignal.timeout(5000) }
      const io = lpStream(stream, { maxDataLength: 64, maxBufferSize: 128 })
      const key = Buffer.from((await io.read(opts)).subarray()).toString('utf8')
      check(valid(key) || /^h:[1-9][0-9]{0,15}$/.test(key))
      await debit('serve', peer)
      const data = Buffer.from(await read(key, opts.signal), 'base64')
      check(data instanceof Uint8Array && data.length > 0 && data.length <= limit && live())
      await io.write(data, opts)
      await stream.close(opts)
    } catch (err) { stream.abort(err) } finally { serving-- }
  }, { maxInboundStreams: 2, runOnLimitedConnection: true })
  pub.addEventListener('message', message)
  pub.subscribe(topic)
  async function announce () {
    if (!read || !live()) return
    const head = await floor()
    if (!head) return
    check(height(head.height) && valid(head.link) && live())
    await pub.publish(topic, Buffer.from(JSON.stringify({ h:head.height, link:head.link, at:Date.now() })))
  }
  async function pull (conn, key) {
    await debit('fetch', conn.remotePeer.toString())
    const opts = { signal:AbortSignal.timeout(5000), runOnLimitedConnection:true }
    const stream = await conn.newStream(protocol, opts)
    try {
      const io = lpStream(stream, { maxDataLength:limit, maxBufferSize:limit + 8 })
      await io.write(Buffer.from(key), opts)
      const buf = Buffer.from((await io.read(opts)).subarray())
      await stream.close(opts)
      check(live() && buf.length && (key.startsWith('h:') || await digest(buf) === key))
      return buf
    } catch (err) { stream.abort(err); throw err }
  }
  async function advance (conn, target, current) {
    const next = (current?.height ?? 0) + 1
    const data = await pull(conn, 'h:' + next)
    check(data.length <= 2048)
    const chunk = JSON.parse(data)
    const link = await digest(data)
    check(chunk.schema === 'node-native-chunk-1' && chunk.height === next &&
      chunk.previous === (current?.link ?? null) && (next !== target.h || link === target.link))
    const objects = new Map([[link, data]])
    for (const k of [chunk.seals, chunk.receipts, chunk.checkpoints]) {
      check(valid(k))
      objects.set(k, await pull(conn, k))
    }
    check(live())
    // Only the native Archive.receive callback may append and advance the floor.
    const result = await receive(link, [...objects].map(([k,v]) => [k,v.toString('base64')]))
    check(result?.height === next && result.link === link)
    return result
  }
  async function sync () {
    if (!receive || !live() || busy) return 0
    busy = true
    let count = 0
    try {
      for (const conn of node.getConnections()) {
        const id = conn.remotePeer.toString()
        const hint = hints.get(id)
        if (!hint || Math.abs(Date.now() - hint.at) > 30000) continue
        let current = await floor()
        try {
          while (live() && count < 4 && (current?.height ?? 0) < hint.h) {
            current = await advance(conn, hint, current)
            count++
          }
        } catch (err) {
          hints.delete(id)
          policy.onFailure?.(id, err)
        }
        if (count >= 4) break
      }
      return count
    } finally { busy = false }
  }
  return { announce, sync, close () {
    closed = true
    hints.clear()
    pub.removeEventListener('message', message)
  } }
}
