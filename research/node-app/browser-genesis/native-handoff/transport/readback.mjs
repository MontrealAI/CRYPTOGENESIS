import { openMirror, require } from './mirror.mjs'
process.umask(0o077)
const [dir, cid, ...extra] = process.argv.slice(2)
require(dir && cid && !extra.length, 'Usage: node readback.mjs MIRROR_DIRECTORY EXPECTED_CID')
const mirror = await openMirror(dir)
try {
  const data = await mirror.read(cid)
  console.log(JSON.stringify({ cid, bytes: data.length, nativeSettlementVerified: false, peersStarted: 0 }))
} finally { await mirror.stop() }
