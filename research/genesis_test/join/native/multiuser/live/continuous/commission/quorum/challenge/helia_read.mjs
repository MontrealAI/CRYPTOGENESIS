// Only the local native reader supplies requests. No peer, resolver or listener.
import { pathToFileURL } from 'node:url'
import { join } from 'node:path'
import { createInterface } from 'node:readline'

const [app, dir, quota, root] = process.argv.slice(2)
const { Archive, need, valid } = await import(pathToFileURL(join(app,'archive.mjs')))
const archive = await Archive.open(dir, Number(quota))
try {
  need(archive.head?.root === root, 'Different retained head')
  for await (const key of createInterface({input:process.stdin})) {
    need(valid(key), 'Raw proof CID required')
    const bytes = await archive.get(key)
    process.stdout.write(bytes.toString('base64')+'\n')
  }
} finally { await archive.close() }
