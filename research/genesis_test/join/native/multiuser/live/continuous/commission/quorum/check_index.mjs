// Installed Beacon index only. Never bind a provider, relay or transport.
import assert from 'node:assert/strict'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

const [app,store,receipt] = process.argv.slice(2)
const load = name => import(pathToFileURL(join(app,'beacon/peer',name)))
const {ExportIndex} = await load('provider.mjs')
const {lines} = await load('pipe.mjs')
let index, count=0
try {
  for await (const line of lines()) {
    const event = JSON.parse(line)
    index ??= new ExportIndex(store,event.target)
    await index.advance(event)
    assert.equal(index.has(receipt),event.target.height>=2)
    assert.equal(index.head.height,++count)
  }
  assert.equal(count,19)
  assert.equal(Number(index.db.prepare('SELECT count(*) AS n FROM proof').get().n),78)
  console.log('PASS installed Beacon export index, 19 heads and 78 proof objects')
} finally { index?.close() }
