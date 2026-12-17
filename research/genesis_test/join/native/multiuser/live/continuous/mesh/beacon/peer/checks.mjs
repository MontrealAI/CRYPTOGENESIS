// These are TEST transport and public-index checks only. Native execution is checked separately.
import test from 'node:test'
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { once } from 'node:events'
import { choose, connect, encode, hash, protocol, validate, check } from './swarm.mjs'
import { trust, openSubscriber } from './observer.mjs'
import { ExportIndex, placement } from './provider.mjs'

const {privateKey,publicKey} = generateKeyPairSync('ed25519')
const first = 'bafkreidx6ipwxg4zjqf7txey2izfmu5khnq3lqve2x4znwntymfsljiuuq'
const chain = 'transport-test'
const allowed = ['10.99.0.2','10.99.0.3']
const id = '12D3KooWJQQdDYLVbMaYSvvy6xAmVFuMyy9yTCHzXE4UGdUtBRgS'
const route = '/ip4/'+allowed[0]+'/tcp/4010/p2p/'+id
const cfg = {schema:'node-native-trust-1', first,chain,minimum:3,
  bootstrap:['https://primary.invalid','https://secondary.invalid'],
  key:publicKey.export({format:'jwk'}).x,allowed}
const buf = encode(cfg)
const t = trust(buf,hash(buf),first,chain)
const now = Date.now()
function ticket(changes={}) {
  const body = {schema:'node-native-routes-1',protocol,first,chain,version:3,
    issued:now-10000,expires:now+300000,routes:[route],...changes}
  return {body,signature:sign(null,encode(body),privateKey).toString('base64')}
}

test('trust, scope, expiry and operator-private IP policy',() => {
  assert.throws(() => trust(buf,'0'.repeat(64),first,chain))
  assert.throws(() => trust(buf,hash(buf),first,'another'))
  assert.equal(validate(t,ticket()).version,3)
  const altered = ticket()
  altered.body.version++
  assert.throws(() => validate(t,altered),/Signature/)
  for (const change of [{version:2},{expires:now},{issued:now+200000},{chain:'other'},
    {routes:[route,route]},{routes:[route.replace(allowed[0],'127.0.0.1')]},
    {routes:[route.replace(allowed[0],'10.99.0.7')]},{routes:[route.replace(allowed[0],'8.8.8.8')]},
    {height:1},{expires:now+21600001}]) assert.throws(() => validate(t,ticket(change)))
})

test('persisted route floor, directory conflicts and unavailable peer data', async ctx => {
  const dir = await mkdtemp(join(process.cwd(),'.check-'))
  ctx.after(() => rm(dir,{recursive:true,force:true}))
  const subscriber = await openSubscriber(t,dir)
  const current = ticket({version:4})
  await subscriber.persist(current)
  const restored = await openSubscriber(t,dir)
  assert.deepEqual(choose(t,[],restored.record),current)
  assert.throws(() => choose(t,[ticket()],restored.record),/rollback/)
  assert.throws(() => choose(t,[current,ticket({version:4,expires:now+100000})]),/conflict/)
  assert.equal(choose(t,[ticket({version:5}),null],current).body.version,5)
  await assert.rejects(openSubscriber({...t,digest:'a'.repeat(64)},dir),/Different/)
  await writeFile(join(dir,'beacon-routes.json'),'bad')
  await assert.rejects(openSubscriber(t,dir))
})

test('independent role, placement and transport identity pins',() => {
  const p = {schema:'node-native-placement-1',role:'provider',first,chain,peer:id,
    allowed,listen:'/ip4/'+allowed[0]+'/tcp/4010'}
  const place = x => placement(encode(x),hash(encode(x)),'provider',id)
  assert.equal(place(p).config.listen,p.listen)
  assert.throws(() => place({...p,peer:'wrong'}))
  assert.throws(() => place({...p,role:'relay'}))
  assert.throws(() => place({...p,listen:'/ip4/0.0.0.0/tcp/4010'}))
  assert.throws(() => placement(encode(p),'a'.repeat(64),'provider',id))
})

test('field proxy requests a real reservation on a separate loopback relay', async () => {
  const local = {allowed:['127.0.0.1'],listen:'/ip4/127.0.0.1/tcp/0',routes:[]}
  const mk = (config,relay) => connect({pins:{cid:first}},config,undefined,relay,()=>{})
  const relay = await mk(local,true)
  let provider
  try {
    const via = relay.node.getMultiaddrs()[0].toString()
    provider = await mk({...local,via},false)
    assert.ok(provider.node.getMultiaddrs().some(a => a.toString().startsWith(via+'/p2p-circuit/')))
  } finally {
    await provider?.node.stop()
    await relay.node.stop()
  }
})

const source = process.env.BEACON_FIXTURE
const fixture = h => readFile(join(source,'target-'+h+'.json')).then(JSON.parse)
test('h515 export of historical public CIDs excludes uncommitted objects', {skip:!source}, async () => {
  const start = await fixture(1)
  const view = new ExportIndex(source,start)
  const event = target => ({state:'verified_history',writes:false,current_balance:null,target})
  try {
    const last = await fixture(515)
    await assert.rejects(view.advance({target:start}))
    await view.advance(event(start))
    assert.ok(view.has(first))
    assert.equal(view.has(last.root),false)
    await assert.rejects(view.advance(event({...last,tip:'wrong'})))
    assert.equal(view.has(last.root),false)
    await view.advance(event(last))
    assert.equal(view.has(last.root),true)
    assert.equal(view.db.prepare('SELECT COUNT(*) AS n FROM proof').get().n,2062)
    await assert.rejects(view.advance(event(start)))
    assert.throws(() => check(last,{...last,chain:'other'}))
  } finally { view.close() }
})

test('GossipSub coalescing, forced relay fallback and direct replacement', {skip:!source}, async () => {
  const start = await fixture(1)
  const proc = spawn(process.execPath,[fileURLToPath(new URL('loop.mjs',import.meta.url)),
      source,first,start.chain,'relay'],{stdio:['pipe','pipe','inherit']})
  const lines = createInterface({input:proc.stdout})[Symbol.asyncIterator]()
  async function ask(op,fields={}) {
    proc.stdin.write(JSON.stringify({op,...fields})+'\n')
    const msg = JSON.parse((await lines.next()).value)
    assert.ok(msg.ok,msg.error)
    return msg
  }
  try {
    for (const h of [1,2,32]) {
      const target = await fixture(h)
      assert.deepEqual((await ask('announce',{target})).target,target)
    }
    assert.deepEqual((await ask('next',{after:0})).target,await fixture(32))
    assert.equal((await ask('next',{after:32,wait:100})).target,null)
    const relay = await ask('get',{cid:first})
    assert.equal(relay.path,'relay')
    assert.deepEqual(Buffer.from(relay.data,'base64'),await readFile(join(source,first)))
    await ask('replace',{mode:'direct'})
    const target = await fixture(515)
    assert.deepEqual((await ask('announce',{target})).target,target)
    const direct = await ask('get',{cid:first})
    assert.equal(direct.path,'direct')
    assert.equal(relay.data,direct.data)
    const {stats} = await ask('stop')
    assert.ok(stats.coalesced >= 2 && stats.failedReads >= 2 && stats.bootstrapUnavailable >= 2)
    assert.equal(stats.directories,2)
    assert.equal(stats.version,2)
  } finally {
    proc.stdin.end()
    if (proc.exitCode === null) await once(proc,'exit')
  }
})
