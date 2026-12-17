// Offline Helia child. Accept only CIDs or audit requests on a private pipe.
// The verified observer's publication marker is the only source of new targets.
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { createInterface } from 'node:readline'
import { once } from 'node:events'
const [app, dir, source, first, retained] = process.argv.slice(2)
const { Archive, file, valid, need, cid } = await import(pathToFileURL(join(app, 'archive.mjs')))
const archive = await Archive.open(dir, 64 << 20)
try {
  const cold = source === '-' ? JSON.parse(retained) : null
  if (cold) await archive.audit(cold)
  for await (const key of createInterface({ input: process.stdin })) {
    need(key === 'audit' || valid(key), 'Expected CID')
    const target = cold ?? JSON.parse(await file(join(source, 'beacon.json'), 8192)).target
    need(target.first === first, 'Unexpected anchor')
    if (!cold) await archive.ingest(source, target)
    let data
    if (key === 'audit') {
      await archive.audit(target)
      data = Buffer.from(JSON.stringify(target))
    } else {
      try { data = await archive.get(key) } catch { data = Buffer.alloc(0) }
      need(!data.length || (data.length <= 1048576 && cid(data) === key), 'Wrong object')
    }
    const header = Buffer.alloc(4)
    header.writeUInt32BE(data.length)
    if (!process.stdout.write(Buffer.concat([header, data]))) await once(process.stdout, 'drain')
  }
} finally { await archive.close() }
