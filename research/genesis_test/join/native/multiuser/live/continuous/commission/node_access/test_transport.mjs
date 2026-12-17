// No sockets. Use the exact derived client and fresh, throwaway directory fixtures.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash, generateKeyPairSync, sign } from 'node:crypto'
import { join } from 'node:path'
import vm from 'node:vm'

const hash = b => createHash('sha256').update(b).digest('hex')
const build = process.argv[2]
const inventory = await readFile(join(build, 'STATIC.json'))
assert.equal(hash(inventory), 'f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470')
const context = vm.createContext({
  URL, URLSearchParams, TextEncoder, TextDecoder, Response, crypto, atob, AbortSignal,
  document: {getElementById: () => ({}), addEventListener() {}},
  window: {addEventListener() {}}, setInterval() {},
  navigator: {locks: {request: (_, action) => action()}},
  directPeer: null, turnBase: null, turnVersion: null
})
for (const file of ['network.js', 'mesh.js', 'room.js']) {
  const js = await readFile(join(build, 'site', file))
  assert.equal(hash(js), JSON.parse(inventory).files[file])
  vm.runInContext(js.toString(), context)
}
const {canon, rawCID} = vm.runInContext('({canon, rawCID})', context)
const raw = x => Buffer.from(canon(x))
const cid = await rawCID(raw({test: true}))
const manifest = raw({schema:'join-native-history-1', profile:cid,
  seals:[cid], receipts:[cid], checkpoints:[cid]})
const root = await rawCID(manifest)
const a = 'https://node.invalid', b = 'https://relay.invalid', site = 'https://ui.invalid'
const session = {purpose:'continuous-test', pins:{chain:'test',cid:root}, providers:[a], relays:[a]}
const room = hash(raw(session))
const {publicKey, privateKey} = generateKeyPairSync('ed25519')
const trust = raw({schema:'join-trust-1', minimum:1, session, bootstrap:[a,b],
  key:Buffer.from(publicKey.export({format:'jwk'}).x, 'base64url').toString('base64')})
const issued = Date.now()
const body = {schema:'join-routes-1', chain:'test', room, issued, expires:issued+60000,
  version:1, height:1, root, proofs:[a,b], gateways:[a,b], signals:[]}
const signed = data => ({body:data, signature:sign(null,raw(data),privateKey).toString('base64')})
let directory = signed(body), second = directory, sends = [], badTip = false, proofReads = 0
const storage = new Map()
const url = new URL(site+'/project/?net='+hash(trust))
Object.assign(context, {
  location:url,
  localStorage:{getItem:k=>storage.get(k) ?? null, setItem:(k,v)=>storage.set(k,v)},
  async fetch(dest, opts) {
    assert.equal(opts.credentials, 'omit')
    assert.equal(opts.redirect, 'error')
    const {origin,pathname} = new URL(dest)
    if (dest === site+'/project/trust.json') return new Response(trust)
    assert([a,b].includes(origin))
    if (pathname === '/routes.json') return Response.json(origin === a ? directory : second)
    if (pathname === '/ipfs/'+root) {
      proofReads++
      return new Response(origin === a ? 'damaged copy' : manifest)
    }
    if (pathname === '/feed/'+room) {
      const tip = badTip && origin === b ? cid : root
      return Response.json({schema:'node-native-feed-2',online:3,closed:false,beat:Date.now(),until:body.expires,
        entries:[{height:2,cid:tip,chain:'test',tip:'hint',ids:[],requests:[]}]})
    }
    assert.equal(pathname, '/submit/'+room)
    sends.push(origin)
    throw Error('Lost acknowledgement')
  }
})
const script = await readFile(join(build,'site','discovery.js'))
assert.equal(hash(script), JSON.parse(inventory).files['discovery.js'])
const routes = vm.runInContext(script.toString()+'\nroutes', context)
directory = {...signed(body), body:{...body,version:2}}
second = directory
await assert.rejects(routes.init(), /No current signed routes/)
directory = second = signed({...body,issued:issued-3000,expires:issued-1000})
await assert.rejects(routes.init(), /No current signed routes/)
directory = second = signed(body)
await routes.init()
assert.equal(proofReads,2)
await routes.authorizeFront(session)
await routes.routeFetch('/feed/'+room)
assert.equal(routes.status().gateway,a)
const submit = () => routes.routeFetch('/submit/'+room,{method:'POST',body:'fixture'})
context.turnBase = b
context.turnVersion = 1
await assert.rejects(submit)
assert.equal(sends.length,0)
context.turnBase = a
await assert.rejects(submit, /Lost acknowledgement/)
assert.deepEqual(sends,[a])
directory = second = signed({...body,version:2})
await routes.refresh()
await assert.rejects(submit)
assert.deepEqual(sends,[a])
directory = second = signed(body)
await assert.rejects(routes.refresh(), /Version conflict/)
directory = signed({...body,version:2})
second = signed({...body,version:2,proofs:[b,a]})
await assert.rejects(routes.refresh(), /Version conflict/)
second = directory
await routes.refresh()
badTip = true
await assert.rejects(routes.routeFetch('/feed/'+room), /Conflicting tips/)
assert.equal(routes.status().gateway,null)
console.log('PASS · signature, expiry, CID fallback, turn binding, lost reply, rotation, rollback and conflicts')
