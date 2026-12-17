// Isolated rehearsal only. Directory key and all transport identities are ephemeral.
import { generateKeyPairSync, sign } from 'node:crypto'
import { createServer } from 'node:http'
import { isAbsolute } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { lstat } from 'node:fs/promises'
import { commands } from './pipe.mjs'
import { Subscriber, check, encode, ensure, protocol, publish, share, start, valid } from './swarm.mjs'

const [dir, first, chain, initial] = process.argv.slice(2)
ensure(isAbsolute(dir) && (await lstat(dir)).isDirectory() && valid(first) && chain, 'Public proof directory and chain pins required')
const {privateKey,publicKey} = generateKeyPairSync('ed25519')
const t = {first,chain,key:publicKey,minimum:1,loopback:true,allowed:['127.0.0.1']}
const tcp = '/ip4/127.0.0.1/tcp/0'
const address = p => p.node.getMultiaddrs().find(a => !a.toString().includes('circuit')).toString()
let ticket, version=0, provider, relay, dead
async function endpoint() {
  const server = createServer((req,res) => {
    if (req.method !== 'GET' || req.url !== '/beacon.json' || !ticket) return res.writeHead(404).end()
    res.writeHead(200, {'content-type':'application/json','cache-control':'no-store'}).end(encode(ticket))
  })
  await new Promise((ok,fail) => server.once('error',fail).listen(0,'127.0.0.1',ok))
  return {url:'http://127.0.0.1:'+server.address().port,close:() => new Promise(ok => server.close(ok))}
}
const sub = new Subscriber(t)
async function replace(mode) {
  ensure(['direct','relay','auto'].includes(mode), 'Mode')
  if (provider) {
    dead = address(provider)
    await provider.node.stop()
    await relay.node.stop()
  }
  relay = await start({listen:[tcp],first,relay:true})
  const hop = address(relay)
  provider = await start({listen:[tcp,hop+'/p2p-circuit'],first})
  // The rehearsal directory is a dedicated export of public, hash-addressed proof bytes.
  // Field callers supply membership in their own verified public index, never a wallet path.
  await share(provider,dir,{objects:{has:valid}},()=>{})
  const direct = address(provider)
  const via = hop+'/p2p-circuit/p2p/'+provider.node.peerId
  const routes = [dead,...(mode==='direct' ? [direct] : mode==='relay' ? [via] : [direct,via])]
  const issued = Date.now()
  const body = {schema:'node-native-routes-1', protocol, first, chain, version:++version,
    issued, expires:issued+1800000, routes}
  ticket = {body,signature:sign(null,encode(body),privateKey).toString('base64')}
  await sub.refresh()
  await sub.maintain()
  return {mode,version}
}
async function announce(target) {
  check(t,target)
  const expected = encode(target), sender = provider.node.peerId.toString()
  const before = sub.stats.announcements
  for (let i=0; i<120; i++) {
    if (!(i%8)) {
      await sub.maintain()
      try { await publish(provider,target,t) }
      catch (e) { if (process.env.MESH_TRACE) console.error(e.message) }
    }
    await delay(75)
    const received = sub.pending.get(sender)
    if (sub.stats.announcements > before && received && encode(received).equals(expected)) return {target:received}
  }
  throw Error('No authenticated GossipSub delivery')
}
const original = await start({listen:[tcp],first})
dead = address(original)
const primary = await endpoint()
const alternate = await endpoint()
try {
  t.bootstrap = [primary.url,alternate.url]
  await primary.close()
  await original.node.stop()
  await replace(initial)
  await commands(sub, async req => {
    if (req.op === 'announce') return announce(req.target)
    if (req.op === 'replace') return replace(req.mode)
    throw Error('Unsupported command')
  })
} finally {
  await sub.close()
  if (provider) await provider.node.stop()
  if (relay) await relay.node.stop()
  await alternate.close()
}
