// Private TEST only. A single operator owns this separate local store. No peer or gateway.
import { createHash } from 'node:crypto'
import { constants } from 'node:fs'
import { mkdir, open, stat, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { createHeliaLight } from 'helia/light'
import { FsBlockstore } from 'blockstore-fs'
import { FsDatastore } from 'datastore-fs'
import { CID } from 'multiformats/cid'
import { create } from 'multiformats/hashes/digest'

const root = 'bafkreielvyr2gi6hqhlrfkrokhxkkfbkbih4v4fkybz7zzci4izlpgrzri'
const [mode, store, directory] = process.argv.slice(2)
const max = 1 << 20
function requireOK (ok) {
  if (!ok) throw new Error('Private TEST reader inventory check failed')
}
function verify (key, bytes) {
  const hash = createHash('sha256').update(bytes).digest()
  requireOK(bytes.length > 0 && bytes.length <= max &&
    CID.createV1(0x55, create(0x12, hash)).toString() === key)
  return bytes
}
async function source (key) {
  const file = await open(join(directory, key), constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const info = await file.stat()
    requireOK(info.isFile() && info.size <= max)
    const bytes = Buffer.alloc(info.size)
    const { bytesRead } = await file.read(bytes)
    requireOK(bytesRead === info.size)
    return verify(key, bytes)
  } finally { await file.close() }
}
async function local (id) {
  requireOK(await node.pins.isPinned(id))
  const parts = []
  let size = 0
  for await (const part of node.blockstore.get(id, { offline: true })) {
    size += part.byteLength
    requireOK(size <= max)
    parts.push(part)
  }
  return verify(id.toString(), Buffer.concat(parts))
}
async function keep (key, data) {
  const id = CID.parse(key)
  if (await node.pins.isPinned(id)) {
    await local(id)
    return
  }
  await node.blockstore.put(id, data)
  for await (const _ of node.pins.add(id, { depth: 0 })) {}
  await local(id)
  added++
}
requireOK(['keep', 'recover'].includes(mode) && directory && process.getuid() !== 0)
process.umask(0o077)
if (mode === 'keep') await mkdir(store, { recursive: true, mode: 0o700 })
const info = await stat(store)
requireOK(info.isDirectory() && info.uid === process.getuid() && !(info.mode & 0o077))
const node = createHeliaLight({ blockstore: new FsBlockstore(join(store, 'blocks')),
  datastore: new FsDatastore(join(store, 'pins')) })
let added = 0
await node.start()
try {
  const saving = mode === 'keep'
  const manifest = saving ? await source(root) : await local(CID.parse(root))
  const index = JSON.parse(manifest)
  const keys = [...Object.values(index.app).flat(), ...index.proofs]
  requireOK(index.version === 1 && index.proofs.length === 9 && keys.length === 20 &&
    new Set(keys).size === 20)
  if (!saving) await mkdir(directory, { mode: 0o700 })
  let bytes = manifest.length
  for (const key of keys) {
    const data = saving ? await source(key) : await local(CID.parse(key))
    bytes += data.length
    if (saving) await keep(key, data)
    else await writeFile(join(directory, key), data, { flag: 'wx' })
  }
  requireOK(bytes === 11334052)
  // Publish the local index last, after every referenced block verifies.
  if (saving) await keep(root, manifest)
  else await writeFile(join(directory, root), manifest, { flag: 'wx' })
  console.log(JSON.stringify({ mode, root, verified: 21, added, bytes }))
} finally { await node.stop() }
