import assert from 'node:assert/strict'
import { generateKeyPairSync, sign, createHash } from 'node:crypto'
import { readFile, stat } from 'node:fs/promises'
import { start, serve, protocol, replay, read } from './peer.mjs'
import { sync, bytes, select } from './sync.mjs'
const [source, work] = process.argv.slice(2)
const { pins, root } = JSON.parse(await readFile(source+'.json'))
const { events } = JSON.parse(await readFile('../evidence/earnings.json'))
const { privateKey, publicKey:key } = generateKeyPairSync('ed25519')
const first = pins.cid
const trust = { pins, key, minimum:1 }
const tcp = '/ip4/127.0.0.1/tcp/0'
const address = p => p.node.getMultiaddrs().find(a => !a.toString().includes('circuit')).toString()
const envelope = body => ({body, signature:sign(null,bytes(body),privateKey).toString('base64')})
const original = await start({listen:[tcp],first})
const dead = address(original)
await original.node.stop()
const relay = await start({listen:[tcp],relay:true,first})
const hop = address(relay)
const provider = await start({listen:[tcp,hop+'/p2p-circuit'],first})
try {
  const { report:verified } = await serve(provider,source,pins,root)
  const issued=Date.now()
  for(const mode of ['direct','relay']){
    const routes=[dead,mode==='direct'?address(provider):hop+'/p2p-circuit/p2p/'+provider.node.peerId]
    const body={schema:'sovereign-test-routes-1',protocol,chain:pins.chain,first,serial:2,
      height:13,root,issued,expires:issued+900000,https:[],routes}
    const dir=work+'/'+mode
    const ticket=envelope(body)
    if(mode==='direct'){
      await assert.rejects(sync(dir,trust,[ticket],{interruptAfter:7}),/Planned interruption/)
      await assert.rejects(stat(dir+'/head'),{code:'ENOENT'})
      await assert.rejects(select(dir,trust,[envelope({...body,serial:1})]),/Rollback/)
      await assert.rejects(select(dir,trust,[envelope({...body,routes:[dead]})]),/conflict/)
    }
    const {native,metrics}=await sync(dir,trust,mode==='direct'?[]:[ticket])
    assert.deepEqual(native,verified)
    assert.equal(metrics.reused,mode==='direct'?7:0)
    assert.equal(metrics[mode]+metrics.reused,41)
    assert.ok(metrics.failures>0)
    console.log(JSON.stringify({mode,metrics,root,tip:native.tip,fees:native.fees}))
  }
} finally { await provider.node.stop(); await relay.node.stop() }
for(const mode of ['direct','relay']){
  const dir=work+'/'+mode
  const cold=await replay(dir,pins,root)
  assert.equal(cold.objects.length,53)
  for(const h of [1,11,12,13]){
    const e=events[h-1]
    const receipt=JSON.parse(await read(dir,e.receipt))
    assert.equal(createHash('sha256').update(bytes(receipt[0])).digest('hex'),e.settlement)
    console.log('cold',mode,h,e.tx,e.receipt,e.settlement)
  }
}
