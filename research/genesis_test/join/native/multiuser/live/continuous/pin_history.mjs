// Pin or cold-check a natively verified raw history. No peer connections.
import {createHeliaLight} from 'helia/light'
import {FsBlockstore} from 'blockstore-fs'
import {FsDatastore} from 'datastore-fs'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {readFile, mkdir} from 'node:fs/promises'
import {join} from 'node:path'

const [action, store, input] = process.argv.slice(2)
if (!input || !['pin','check'].includes(action)) throw Error('pin STORE ARCHIVE | check STORE ROOT')
const pin = action === 'pin'
const root = pin ? JSON.parse(await readFile(join(input,'head'),'utf8')).root : input
const rawCID = async buf => CID.createV1(0x55, await sha256.digest(buf)).toString()
await mkdir(store,{recursive:true,mode:0o700})
const node = createHeliaLight({
  blockstore:new FsBlockstore(join(store,'data')), datastore:new FsDatastore(join(store,'index'))
})
await node.start()
try {
  const seen = new Set()
  let bytes = 0
  async function retain(key) {
    if (typeof key !== 'string' || !/^bafkrei[a-z2-7]{52}$/.test(key)) throw Error('Invalid CID')
    const id = CID.parse(key)
    if (pin && !await node.pins.isPinned(id)) {
      const buf = await readFile(join(input,key))
      if (buf.length > 1048576 || await rawCID(buf) !== key) throw Error('Incorrect source')
      await node.blockstore.put(id,buf)
      for await (const _ of node.pins.add(id,{depth:0})) {}
    }
    if (!await node.pins.isPinned(id)) throw Error('Not pinned')
    const buf = Buffer.concat(await Array.fromAsync(node.blockstore.get(id,{offline:true})))
    if (buf.length > 1048576 || await rawCID(buf) !== key) throw Error('Incorrect pin')
    if (!seen.has(key)) bytes += buf.length
    seen.add(key)
    return buf
  }
  const m = JSON.parse(await retain(root))
  const parts = ['checkpoints','receipts','seals']
  if (m.schema !== 'join-native-history-1' || !m.seals?.length ||
      !parts.every(k=>Array.isArray(m[k]) && m[k].length===m.seals.length)) throw Error('History')
  await retain(m.profile)
  for (let i=0;i<m.seals.length;i++) {
    const prefix = {...m}
    for (const k of parts) {
      await retain(m[k][i])
      prefix[k] = m[k].slice(0,i+1)
    }
    // Native raw() sorts keys. Parsing and replacing array values preserves that order.
    const key = await rawCID(Buffer.from(JSON.stringify(prefix)))
    if (i+1 === m.seals.length && key !== root) throw Error('Root mismatch')
    if (key !== root) await retain(key)
  }
  console.log(JSON.stringify({root, height:m.seals.length, objects:seen.size, bytes}))
} finally {
  await node.stop()
}
