// Offline #197 historical fixture only. No signer, external listener or network.
import { strict as assert } from 'node:assert'
import { createHash } from 'node:crypto'
import { cp, mkdtemp, readFile, rm, unlink } from 'node:fs/promises'
import { spawnSync } from 'node:child_process'
import { join, resolve } from 'node:path'
import { tmpdir } from 'node:os'
import { pathToFileURL } from 'node:url'
import { retain, restore } from './retention.mjs'

const root = 'bafkreiesjufm7dd44etljqyep7xqxq7t73bqe5b6w7ts27bw7q2xtdzqeu'
const anchor = 'bafkreic62e5lbuhyq5vzijfyifi3xafjjjrjxnepu5m4olyeszpxb4ayl4'
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const [moduleFile, projected] = process.argv.slice(2)
const path = resolve(moduleFile)
assert.equal(sha(await readFile(path)), 'ec00624ffd43d0ed3d4e3f334e44a8984b0d4a92aa07dc35c50239bdf2cd858b')
const { openStore } = await import(pathToFileURL(path))
const work = await mkdtemp(join(tmpdir(), 'test-retained-'))
const source = join(work, 'disposable')
const dest = join(work, 'store')
let store
try {
  await cp(projected, source, { recursive: true })
  store = await openStore(dest)
  await assert.rejects(retain(store, source, anchor, root))
  await assert.rejects(retain(store, source, root, root))
  const original = JSON.parse(await readFile(join(source, 'index.json')))
  assert.equal(original.objects.length, 14)
  await unlink(join(source, 'ipfs', original.objects.at(-1)))
  await assert.rejects(retain(store, source, root, anchor))
  await assert.rejects(restore(store, root, anchor))
  await rm(source, { recursive: true })
  await retain(store, projected, root, anchor)
  await store.stop()
  store = null
  // New process knows only the two CIDs, the code and the retained store.
  const child = spawnSync(process.execPath, ['--input-type=module', '-e', `
    import { strict as assert } from 'node:assert'
    import { createHash } from 'node:crypto'
    import { openStore } from ${JSON.stringify(pathToFileURL(path).href)}
    import { restore } from ${JSON.stringify(new URL('./retention.mjs', import.meta.url).href)}
    const store = await openStore('store')
    try {
      const [root, anchor] = process.argv.slice(1)
      const ready = await restore(store, root, anchor)
      const yes = () => true
      const no = () => false
      await assert.rejects(ready(root, yes, yes))
      await assert.rejects(ready('feed', no, yes))
      await assert.rejects(ready(anchor, yes, no))
      let active = true
      await assert.rejects(ready(anchor, () => active, () => { active = false; return true }))
      const header = await ready('feed', yes, yes)
      assert.equal(createHash('sha256').update(header).digest('hex'),
        '4232ad9cb09a7bce39cce4348db145f52cfc5f5cd9629c55a32167b6c18da92e')
      for (const key of JSON.parse(await store.get(root)).objects) await ready(key, yes, yes)
    } finally { await store.stop() }
  `, root, anchor], { cwd: work, timeout: 60000, stdio: 'inherit' })
  assert.equal(child.status, 0)
  console.log('PASS cold retained #197 feed and 14 objects, partial copy, pins, STOP and accounting')
} finally {
  if (store) await store.stop()
  await rm(work, { recursive: true, force: true })
}
