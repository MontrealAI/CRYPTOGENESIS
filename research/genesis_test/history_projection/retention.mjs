// No listener or network. Requires replica.mjs openStore(), whose get and put
// both verify raw CIDv1 + SHA-256 and enforce the 1 MiB per-block limit.
import { constants as flags } from 'node:fs'
import { open, lstat } from 'node:fs/promises'
import { join } from 'node:path'

const unit = 1048576
const check = ok => { if (!ok) throw Error('Historical TEST content unavailable') }
const valid = id => typeof id === 'string' && /^bafkrei[a-z2-7]{52}$/.test(id)
const parse = bytes => JSON.parse(new TextDecoder('utf8', { fatal: true }).decode(bytes))

async function bounded (path, limit) {
  const f = await open(path, flags.O_RDONLY | flags.O_NOFOLLOW | flags.O_NONBLOCK)
  try {
    const meta = await f.stat()
    check(meta.isFile() && meta.size > 0 && meta.size <= limit)
    const data = Buffer.alloc(meta.size + 1)
    const { bytesRead } = await f.read(data)
    check(bytesRead === meta.size)
    return data.subarray(0, bytesRead)
  } finally { await f.close() }
}

function decode (data, anchor) {
  check(data.length <= 65536 && valid(anchor))
  const index = parse(data)
  check(index.schema === 'test-history-retention-1' && index.anchor === anchor &&
    Object.keys(index).sort().join() === 'anchor,feed,objects,schema' && valid(index.feed))
  const ids = index.objects
  check(Array.isArray(ids) && ids.length > 0 && ids.length <= 2 + 7 * 128 &&
    ids.every((key, i) => valid(key) && (!i || ids[i - 1] < key)) &&
    ids.includes(anchor) && !ids.includes(index.feed))
  return index
}

// Both pins must be authenticated out of band. Use an isolated private account,
// a fresh store with its own quota, and a read-only projection directory.
export async function retain (store, directory, root, anchor) {
  check(valid(root) && (await lstat(directory)).isDirectory() &&
    (await lstat(join(directory, 'ipfs'))).isDirectory())
  const index = await bounded(join(directory, 'index.json'), 65536)
  // Verify the external CID before using paths from the index. No reader is
  // returned before a complete, verified readback, even after interruption.
  await store.put(root, index)
  const { feed, objects } = decode(await store.get(root), anchor)
  const header = await bounded(join(directory, 'feed.json'), 16384)
  await store.put(feed, header)
  let remaining = 32 * unit + 4096 - header.length // include the first manifest
  for (const key of objects) {
    const b = await bounded(join(directory, 'ipfs', key), unit)
    remaining -= b.length
    check(remaining >= 0)
    await store.put(key, b)
  }
  await restore(store, root, anchor)
}

export async function restore (store, root, anchor) {
  check(valid(root))
  const { feed, objects } = decode(await store.get(root), anchor)
  const header = await store.get(feed)
  check(header.length <= 16384)
  const value = parse(header)
  const keys = new Set(objects)
  check(value.schema === 'node-native-feed-2' && Array.isArray(value.entries) &&
    value.entries.length === 1 && keys.has(value.entries[0].cid))
  let remaining = 32 * unit + 4096 - header.length
  for (const key of keys) {
    remaining -= (await store.get(key)).length
    check(remaining >= 0)
  }
  // Keep shutdown and accounting under host control, including after async I/O.
  // No directory listing, private files, arbitrary store reads or cache fallback.
  let busy = false
  return async function read (key, live, charge) {
    check(!busy && live() === true && (key === 'feed' || keys.has(key)))
    busy = true
    try {
      const bytes = await store.get(key === 'feed' ? feed : key)
      check(live() === true && await charge(bytes.length) === true && live() === true)
      return bytes
    } finally { busy = false }
  }
}
