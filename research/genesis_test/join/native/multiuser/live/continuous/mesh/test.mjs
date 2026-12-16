import test from 'node:test'
import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { mkdtemp, rm, readFile, writeFile, symlink } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { createServer } from 'node:https'
import { execFileSync } from 'node:child_process'
import { getCACertificates, setDefaultCACertificates } from 'node:tls'
import { start, protocol, limit, read, verify } from './peer.mjs'
import { authenticate, select, sync, bytes, reader } from './sync.mjs'

const { publicKey: key, privateKey } = generateKeyPairSync('ed25519')
const { pins, events } = JSON.parse(await readFile(new URL('../evidence/earnings.json', import.meta.url)))
const trust = { pins, minimum: 3, key }
const dead = await start({ listen: ['/ip4/127.0.0.1/tcp/0'] })
const routes = dead.node.getMultiaddrs().map(String)
await dead.node.stop()
const issued = Date.now()
const base = { schema: 'sovereign-test-routes-1', protocol, chain: pins.chain, first: pins.cid, serial: 3,
  height: events.length, root: events.at(-1).root, issued, expires: issued + 300000, https: [], routes }
function ticket(update = {}) {
  const body = { ...base, ...update }
  return { body, signature: sign(null, bytes(body), privateKey).toString('base64') }
}
async function scratch(t) {
  const dir = await mkdtemp(tmpdir()+'/mesh-test-')
  t.after(() => rm(dir, { recursive: true, force: true }))
  return dir
}

test('only a pinned independent key is accepted', () => {
  assert.deepEqual(authenticate(ticket(), trust), base)
  const changed = ticket()
  changed.body.serial++
  assert.throws(() => authenticate(changed, trust), /Signature/)
  assert.throws(() => authenticate(ticket(), { ...trust, key: generateKeyPairSync('ed25519').publicKey }), /Signature/)
})

test('wrong network, version, bounds, public endpoints and expiry fail closed', () => {
  for (const delta of [{ first:base.root }, { chain:'other' }, { protocol:'2' }, { height:0 },
    { serial:2 }, { routes:[] }, { routes:[routes[0].replace('127.0.0.1','192.0.2.1')] },
    { https:['http://localhost:1234'] }, { expires:issued+21600001 }, { root:'unknown' }]) {
    assert.throws(() => authenticate(ticket(delta),trust))
  }
  for (const now of [issued-1, base.expires]) assert.throws(() => authenticate(ticket(),trust,now), /Expiry/)
})

test('replacement persists across restart and refuses rollback, conflict or shorter target', async t => {
  const dir = await scratch(t)
  const next = ticket({serial:4})
  assert.deepEqual(await select(dir,trust,[ticket(),next]), next.body)
  assert.deepEqual(await select(dir,trust,[]), next.body)
  await assert.rejects(select(dir,trust,[ticket()]), /Rollback/)
  await assert.rejects(select(dir,trust,[ticket({serial:4,expires:base.expires+1})]), /conflict/)
  await assert.rejects(select(dir,trust,[ticket({serial:5,height:1,root:pins.cid})]), /regression/)
  assert.deepEqual(await select(dir,trust,[]),next.body)
})

test('wrong CID, oversize object and symlink are refused', async t => {
  const dir = await scratch(t)
  await assert.rejects(verify(pins.cid, Buffer.alloc(limit+1)), /bound/)
  await writeFile(dir+'/'+pins.cid, 'damaged')
  await assert.rejects(read(dir,pins.cid), /CID/)
  await symlink(pins.cid,dir+'/'+base.root)
  await assert.rejects(read(dir,base.root), {code:'ELOOP'})
})

test('reader will not expose staging, metadata or accept writes', async t => {
  const dir = await scratch(t)
  const server = await reader(dir, { objects:[] })
  t.after(() => server.close())
  for (const [path,method] of [['/head','GET'],['/ipfs/'+pins.cid,'GET'],['/ipfs/'+base.root,'POST']]) {
    assert.equal((await fetch('http://127.0.0.1:'+server.address().port+path,{method})).status,503)
  }
})

test('offline peer falls back to TLS, resumes and refuses wrong trusted prefix', {
  skip: !process.env.MESH_INPUT
}, async t => {
  const dir = await scratch(t)
  const cert = dir+'/tls.pem'
  const keyFile = dir+'/tls.key'
  execFileSync('openssl', ['req','-x509','-newkey','rsa:2048','-nodes','-subj','/CN=localhost',
    '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',keyFile,'-out',cert],{stdio:'ignore'})
  const ca = getCACertificates()
  const pem = await readFile(cert,'utf8')
  setDefaultCACertificates([...ca,pem])
  t.after(() => setDefaultCACertificates(ca))
  const server = createServer({ cert:pem, key:await readFile(keyFile) }, async (req,res) => {
    try { res.end(await read(process.env.MESH_INPUT,req.url.slice(6))) }
    catch { res.writeHead(404).end() }
  })
  await new Promise(ok => server.listen(0,'127.0.0.1',ok))
  t.after(() => server.close())
  const record = ticket({ https:['https://localhost:'+server.address().port] })
  const path = dir + '/store'
  await assert.rejects(sync(path, trust, [record], { anchorRoot:events[0].receipt }), /trusted prefix/)
  await assert.rejects(readFile(path+'/head'), { code:'ENOENT' })
  const result = await sync(path, trust, [])
  assert.equal(result.metrics.reused,41)
  assert.equal(result.marker.objects,53)
  assert.equal(result.marker.root,base.root)
})
