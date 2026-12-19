// C1 private TEST. No listener, network start, signer, wallet or authority.
import { lpStream } from '@libp2p/utils'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import { createHeliaLight } from 'helia/light'
import { FsBlockstore } from 'blockstore-fs'
import { FsDatastore } from 'datastore-fs'
import { join } from 'node:path'
const protocol = '/sovereign/test/four-disposable/1.0.0'
const unit = 1048576
function check (ok) { if (!ok) throw Error('Private reader unavailable') }
async function verified (key, bytes) {
  check(bytes.length && bytes.length <= unit &&
    CID.createV1(0x55, await sha256.digest(bytes)).toString() === key)
  return bytes
}

export async function openStore (dir) {
  const h = createHeliaLight({ blockstore: new FsBlockstore(join(dir,'blocks')),
    datastore: new FsDatastore(join(dir,'pins')) })
  await h.start()
  return {
    async get (key) {
      const parts = []
      for await (const part of h.blockstore.get(CID.parse(key), { offline:true })) parts.push(part)
      return verified(key, Buffer.concat(parts))
    },
    async put (key, bytes) { await h.blockstore.put(CID.parse(key), await verified(key, bytes)) },
    stop: () => h.stop()
  }
}

// Only the fixed manifest can expand the allowlist. Partial copies never serve.
export function replica (store, live, charge, root) {
  let routes, keys, busy = false, serving = 0
  check(/^bafkrei[a-z2-7]{52}$/.test(root))
  const ready = () => Boolean(routes) && live() === true
  async function recover (source) {
    check(!busy && live() && !routes)
    busy = true
    try {
      async function load (key) {
        check(live())
        try { return await store.get(key) } catch {
          check(source && live())
          const bytes = await verified(key, await source(key))
          check(live())
          await store.put(key, bytes)
          return store.get(key)
        }
      }
      const manifest = JSON.parse(await verified(root, await load(root)))
      check(manifest.v === 'private-four-test-1' && Object.keys(manifest).sort().join() === 'proofs,v')
      check(Array.isArray(manifest.proofs) && manifest.proofs.every(k => /^bafkrei[a-z2-7]{52}$/.test(k)))
      const all = new Set([root, ...manifest.proofs])
      check(all.size === 10 && manifest.proofs.length === 9)
      for (const key of all) if (key !== root) await verified(key, await load(key))
      check(live())
      keys = all
      routes = new Map()
      for (const k of manifest.proofs) routes.set('/ipfs/' + k + '?format=raw', [k])
    } finally { busy = false }
  }
  async function debit (direction, id) {
    check(live() && await charge(direction, id, unit) === true && live())
  }
  async function attach (node, approved, routeAdmitted = () => true) {
    check(typeof routeAdmitted === 'function')
    await node.handle(protocol, async (stream, conn) => {
      if (!ready() || serving >= 2) return stream.abort(Error('Unavailable'))
      serving++
      try {
        const id = conn.remotePeer.toString()
        check(approved.has(id) && routeAdmitted(conn) === true)
        const opts = { signal: AbortSignal.timeout(5000) }
        const io = lpStream(stream, { maxDataLength:64, maxBufferSize:128 })
        const key = Buffer.from((await io.read(opts)).subarray()).toString()
        check(keys.has(key) && routeAdmitted(conn) === true)
        await debit('serve', id)
        const data = await store.get(key)
        check(ready() && routeAdmitted(conn) === true)
        await io.write(data, opts)
        await stream.close(opts)
      } catch (e) { stream.abort(e) } finally { serving-- }
    }, { maxInboundStreams:2, runOnLimitedConnection:true })
  }
  async function sync (mesh) {
    const failed = new Set()
    await recover(async key => {
      for (const conn of mesh.node.getConnections()) {
        const id = conn.remotePeer.toString()
        if (failed.has(id) || !mesh.candidates().includes(id)) continue
        await debit('fetch', id)
        let stream
        try {
          const opts = { signal:AbortSignal.timeout(5000), runOnLimitedConnection:true }
          stream = await conn.newStream(protocol, opts)
          const io = lpStream(stream, { maxDataLength:unit, maxBufferSize:unit+8 })
          await io.write(Buffer.from(key), opts)
          const data = Buffer.from((await io.read(opts)).subarray())
          await stream.close(opts)
          return await verified(key, data)
        } catch (e) { stream?.abort(e); failed.add(id) }
      }
      throw Error('No verified reader source')
    })
  }
  return { ready, recover, attach, sync }
}
