// Closed TEST history. The only proof source is a pipe from the verified local ZIP.
import {createInterface} from 'node:readline'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {isDeepStrictEqual} from 'node:util'

const [app, state, operation] = process.argv.slice(2)
const load = name => import(pathToFileURL(join(app, name)))
const {Mirror} = await load('storage.mjs')
const {anchor, need, valid} = await load('archive.mjs')
const digest = '43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c'
const target = await anchor(join(state,'target-516.json'),
  'dcd46f1189f26c785b153aa0d5ca70e70883863e1653da80ea6b10e292e92d89')
const link = 'bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu'
const receipt = 'bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri'
need(['load','replay'].includes(operation), 'Offline operation required')
const input = createInterface({input:process.stdin})
const replies = input[Symbol.asyncIterator]()
const fetch = async key => {
  need(operation === 'load' && valid(key), 'Retained object missing or damaged')
  console.log(key)
  const line = await replies.next()
  need(!line.done && line.value.length <= 1400000, 'Invalid local input')
  return {bytes:Buffer.from(line.value,'base64'), path:'offline'}
}
const mirror = await Mirror.open({
  dir:join(state,'ipfs'), temp:join(state,'work'), pins:join(state,'pins.json'),
  disk:512*2**20, traffic:1024*2**20, through:0, digest, fetch
})
try {
  await mirror.boot(target)
  need(isDeepStrictEqual(mirror.store.head, target), 'Expected the closed h516 history')
  const {height,objects,bytes} = await mirror.store.audit(target)
  need(height===516 && objects===2066 && bytes===285468728, 'Incomplete history')
  const prefix = JSON.parse(await mirror.store.get(link))
  need(prefix.receipts.length===2 && prefix.receipts[1]===receipt, 'Unexpected grant receipt')
  await mirror.store.get(receipt)
  const seal = JSON.parse(await mirror.store.get(prefix.seals[1]))
  const tx = seal.native_block.body.transactions
  need(tx.length===1 && tx[0].body.kind==='sponsor_account' && tx[0].body.payload.amount===100,
    'Historical grant mismatch')
  const {offline,direct,relay} = mirror.paths
  need(!direct && !relay && (operation==='load' || !offline), 'Unexpected source')
  console.log(JSON.stringify({height,objects,bytes,offline,receipt,grant_TEST:100,
    current_balance:null,sharing:false,writes:false}))
} finally {
  input.close()
  await mirror.close()
}
