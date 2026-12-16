// Build only reviewed, hash-pinned upstream sources. No package lifecycle scripts.
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { stripTypeScriptTypes } from 'node:module'
import { dirname } from 'node:path'

const pins = JSON.parse(await readFile(new URL('./sources.json', import.meta.url)))
for (const [name, digest] of Object.entries(pins)) {
  const queue = name === 'denque.cjs'
  const url = 'https://raw.githubusercontent.com/' + (queue
    ? 'invertase/denque/539105bb57854e997dd469221cdc52a0ad80e0a2/index.js'
    : 'libp2p/js-libp2p/d2e5a23203c07dfc6e2b859e58a41d5bfe2ac02f/packages/gossipsub/src/' + name)
  const buf = process.argv[2] ? await readFile(process.argv[2] + '/' + name)
    : Buffer.from(await (await fetch(url, { redirect: 'error', signal: AbortSignal.timeout(20000) })).arrayBuffer())
  if (createHash('sha256').update(buf).digest('hex') !== digest) throw Error('Source mismatch ' + name)
  const dest = new URL('./.vendor/' + name.replace(/\.ts$/, '.js'), import.meta.url)
  await mkdir(dirname(dest.pathname), { recursive: true })
  const body = queue ? buf : stripTypeScriptTypes(buf.toString(), { mode: 'transform' })
    .replaceAll(".ts'", ".js'").replaceAll("from 'denque'", "from '../denque.cjs'")
  await writeFile(dest, body)
}
await import('./.vendor/index.js')
for (const [name, source, digest] of [
  ['engine.py', 'bc0dbcb95898b107495d0f165afa2c1790826a26/research/genesis_test/node/engine.py', '8bbf69ccd704ee8524231eb5054d40b434f86d3012652c56dbdaf34a09c23a18'],
  ['worker.py', 'c4c04e7f29b856bb6523f3211d76f7a6c00610c6/research/genesis_test/community/worker.py', '71e52b8c3462cc2a8f94821ab69e4d6476682c83f3faf64ec5256d1b4d728d7c']
]) {
  const buf = process.argv[2] ? await readFile(process.argv[2] + '/' + name)
    : Buffer.from(await (await fetch('https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/' + source,
      { redirect: 'error', signal: AbortSignal.timeout(20000) })).arrayBuffer())
  if (createHash('sha256').update(buf).digest('hex') !== digest) throw Error('Source mismatch ' + name)
  await writeFile(new URL('./.vendor/' + name, import.meta.url), buf)
}
