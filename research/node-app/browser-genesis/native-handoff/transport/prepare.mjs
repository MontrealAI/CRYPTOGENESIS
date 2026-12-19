// Import only the exact upstream GossipSub sources pinned by CRYPTOGENESIS #239.
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { stripTypeScriptTypes } from 'node:module'
import { dirname } from 'node:path'

const pins = JSON.parse(await readFile(new URL('./sources.json',import.meta.url)))
for (const [name,digest] of Object.entries(pins)) {
  const queue = name === 'denque.cjs'
  const upstream = 'https://raw.githubusercontent.com/' + (queue
    ? 'invertase/denque/539105bb57854e997dd469221cdc52a0ad80e0a2/index.js'
    : 'libp2p/js-libp2p/d2e5a23203c07dfc6e2b859e58a41d5bfe2ac02f/packages/gossipsub/src/' + name)
  let buf
  if (process.argv.includes('--retrieve-pinned')) {
    const response = await fetch(upstream, { redirect: 'error', signal: AbortSignal.timeout(15000) })
    if (!response.ok) throw Error('Unable to retrieve pinned source: ' + name)
    const reader = response.body.getReader()
    let size = 0
    const chunks = []
    for (;;) {
      const {done,value} = await reader.read()
      if (done) break
      size += value.length
      if (size > 524288) { await reader.cancel(); throw Error('Upstream source byte bound') }
      chunks.push(value)
    }
    buf = Buffer.concat(chunks,size)
  } else buf = await readFile(new URL('./upstream/' + name,import.meta.url))

  if (createHash('sha256').update(buf).digest('hex') !== digest) throw Error('Source mismatch: ' + name)
  const file = new URL('./.vendor/' + name.replace(/\.ts$/,'.js'),import.meta.url)
  await mkdir(dirname(file.pathname),{recursive:true})
  const contents = name === 'denque.cjs' ? buf : stripTypeScriptTypes(buf.toString(),{mode:'transform'})
    .replaceAll(".ts'",".js'").replaceAll("from 'denque'","from '../denque.cjs'")
  await writeFile(file,contents)
}
await import('./.vendor/index.js')
