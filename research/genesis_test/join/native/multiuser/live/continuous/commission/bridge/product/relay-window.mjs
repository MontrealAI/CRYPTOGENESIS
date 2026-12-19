// Linux TEST only. The operator supplies the independently approved profile
// digest, absolute UTC millisecond interval and circuit payload allowance.
// Never create state when resuming. This does not meter TCP or discovery.
import { DatabaseSync } from 'node:sqlite'
import { closeSync, lstatSync, openSync, realpathSync } from 'node:fs'
import { dirname } from 'node:path'

const circuit = 4194304
function requirePrivate (path, directory) {
  const s = lstatSync(path)
  if (realpathSync(path) !== path || s.uid !== process.getuid() || (s.mode & 0o077) ||
      !(directory ? s.isDirectory() : s.isFile() && s.nlink === 1)) throw Error('Private state required')
}

export function relayWindow (file, limits, options) {
  return quota(file, circuit, '', limits, options)
}

export function transferWindow (file, limits, options) {
  const meter = quota(file, 1 << 20, 'native-v1:', limits, options)
  return {
    allowed: meter.allowed, close: meter.close, stop: meter.stop,
    charge: (direction, peer, bytes) =>
      (direction === 'fetch' || direction === 'serve') &&
      typeof peer === 'string' && peer.length > 0 && meter.reserve(bytes)
  }
}

function quota (file, unit, domain, { digest, start, end, bytes }, { initialize = false } = {}) {
  if (!process.getuid() || typeof digest !== 'string' || !/^[a-f0-9]{64}$/.test(digest) ||
      ![start, end, bytes].every(Number.isSafeInteger) || start < 0 || start >= end ||
      end - start > 1800000 || bytes < unit || bytes % unit) throw Error('Invalid window')
  requirePrivate(dirname(file), true)
  if (initialize === true) closeSync(openSync(file, 'wx', 0o600))
  requirePrivate(file, false)
  const inode = lstatSync(file)
  const db = new DatabaseSync(file, { allowExtension: false, timeout: 250 })
  const binding = domain + JSON.stringify([digest, start, end, bytes])
  const cutoff = performance.now() + (end - Date.now())
  let failed = false
  try {
    db.exec('PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL')
    if (initialize === true) {
      db.exec('CREATE TABLE budget(id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT NOT NULL, leftBytes INTEGER NOT NULL CHECK(leftBytes>=0), stopped INTEGER NOT NULL, lastMs INTEGER NOT NULL) STRICT')
      db.prepare('INSERT INTO budget VALUES(1,?,?,0,?)').run(binding, bytes, Date.now())
    }
    const read = db.prepare('SELECT * FROM budget WHERE id=1')
    if (read.get()?.binding !== binding) throw Error('Approval mismatch')
    const charge = db.prepare('UPDATE budget SET leftBytes=leftBytes-?,lastMs=? WHERE id=1 AND binding=? AND stopped=0 AND lastMs<=? AND leftBytes>=?')
    const halt = db.prepare('UPDATE budget SET stopped=1 WHERE id=1 AND binding=?')
    function allowed () {
      if (failed) return false
      try {
        const stat = lstatSync(file)
        const row = read.get()
        const now = Date.now()
        if (stat.ino !== inode.ino || stat.dev !== inode.dev || stat.nlink !== 1 ||
            (stat.mode & 0o077) || row.binding !== binding || row.stopped ||
            row.leftBytes > bytes || row.leftBytes < 0 || row.leftBytes % unit ||
            now < row.lastMs || now >= end || performance.now() >= cutoff) failed = true
        return !failed && now >= start
      } catch { failed = true; return false }
    }
    return {
      allowed,
      reserve (amount) {
        if (amount !== unit || !allowed()) return false
        try {
          const now = Date.now()
          return now >= start && now < end &&
            charge.run(amount, now, binding, now, amount).changes === 1 && allowed()
        } catch { failed = true; return false }
      },
      stop () {
        failed = true
        if (halt.run(binding).changes !== 1) throw Error('Stop unconfirmed')
      },
      close () { failed = true; db.close() }
    }
  } catch (err) { db.close(); throw err }
}

// The trusted host must also enforce ingress withdrawal, traffic limits
// and the original deadline independently of this process.
export async function startMeteredRelay (file, limits, approval) {
  if (limits.digest !== approval.digest) throw Error('Wrong profile')
  const meter = relayWindow(file, limits)
  try {
    const { startRelayProfile } = await import('./mesh.mjs')
    const relay = await startRelayProfile({
      ...approval, reserve: meter.reserve,
      allowed: () => meter.allowed() && approval.allowed() === true
    })
    return {
      peerId: relay.peerId,
      candidates: relay.candidates,
      async stop () {
        try { meter.stop() } finally {
          try { await relay.stop() } finally { meter.close() }
        }
      }
    }
  } catch (err) { meter.close(); throw err }
}
