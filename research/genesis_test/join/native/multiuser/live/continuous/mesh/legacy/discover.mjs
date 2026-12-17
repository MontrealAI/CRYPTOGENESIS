// Two empty reader stores and an unchanged, signer-free #200 provider.
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import { multiaddr } from '@multiformats/multiaddr'
import { start, serve, protocol } from '../peer.mjs'
import { sync, bytes } from '../sync.mjs'

const { pins, height, root } = JSON.parse(await readFile('target.json'))
const { privateKey, publicKey: key } = generateKeyPairSync('ed25519')
const first = pins.cid
const tcp = '/ip4/127.0.0.1/tcp/0'
const peers = []
const create = async opts => {
  const p = await start({ first, ...opts })
  peers.push(p)
  return p
}
const address = p => p.node.getMultiaddrs().find(a => !a.toString().includes('circuit')).toString()
async function until (test) {
  for (let i = 0; i < 150; i++) {
    if (test()) return
    await delay(100)
  }
  throw Error('GossipSub unavailable')
}
try {
  const old = await create({ listen: [tcp] })
  const dead = address(old)
  await old.node.stop()
  const relay = await create({ listen: [tcp], relay: true })
  const hop = address(relay)
  const source = await create({ listen: [tcp, hop + '/p2p-circuit'] })
  const direct = address(source)
  const circuit = hop + '/p2p-circuit/p2p/' + source.node.peerId
  const { report, announce } = await serve(source, 'survivor', pins, root)
  const results = {}
  const final = process.argv.includes('--final')
  for (const mode of final ? ['relay'] : ['direct', 'relay']) {
    const issued = Date.now()
    const body = { schema: 'sovereign-test-routes-1', protocol, chain: pins.chain, first,
      serial: 1, height, root, issued, expires: issued + 300000, https: [],
      routes: [dead, mode === 'direct' ? direct : circuit] }
    const ticket = { body, signature: sign(null, bytes(body), privateKey).toString('base64') }
    const onPeer = async p => {
      await p.node.dial(multiaddr(mode === 'direct' ? direct : hop), { signal: AbortSignal.timeout(3500) })
      await until(() => source.node.services.pubsub.getSubscribers(source.topic).length &&
        p.node.services.pubsub.getSubscribers(p.topic).length)
      await delay(1500)
      await announce()
      await until(() => p.hints.get(root) === height)
    }
    const { native, metrics, marker } = await sync(final ? 'final-reader' : mode, { pins, key, minimum: 1 }, [ticket], { onPeer })
    assert.deepEqual(native, report)
    assert.equal(metrics[mode], 3 * height + 2)
    assert.equal(metrics[mode === 'direct' ? 'relay' : 'direct'] + metrics.https + metrics.reused, 0)
    assert.ok(metrics.failures >= 2)
    results[mode] = { ...metrics, ...marker, gossip: true, ms: Date.now() - issued }
  }
  console.log(JSON.stringify(results))
} finally {
  for (const p of peers.reverse()) await p.node.stop()
}
