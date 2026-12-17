// Private subscriber only. The Python caller owns the exclusive directory lock.
import { createPublicKey } from 'node:crypto'
import { constants as flags } from 'node:fs'
import { lstat, open } from 'node:fs/promises'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { Subscriber, bases, encode, ensure, hash, network, protocol, save, valid, validate } from './swarm.mjs'
import { commands } from './pipe.mjs'

export async function bounded(path, limit=16384) {
  const f = await open(path, flags.O_RDONLY|flags.O_NOFOLLOW|flags.O_NONBLOCK)
  try {
    const s = await f.stat()
    ensure(s.isFile() && s.size > 0 && s.size <= limit, 'Metadata bound')
    const buf = Buffer.alloc(s.size+1)
    ensure((await f.read(buf)).bytesRead === s.size, 'Metadata changed')
    return buf.subarray(0,s.size)
  } finally { await f.close() }
}

export function trust(buf,digest,first,chain) {
  ensure(buf.length <= 16384 && hash(buf) === digest, 'Independent trust digest required')
  const t = JSON.parse(buf)
  ensure(t.schema === 'node-native-trust-1' && valid(first) && t.first === first &&
    typeof chain === 'string' && chain.length > 0 && chain.length <= 512 && t.chain === chain &&
    Number.isSafeInteger(t.minimum) && t.minimum > 0 &&
    typeof t.key === 'string' && /^[A-Za-z0-9_-]{43}$/.test(t.key), 'Invalid trust')
  bases(t.bootstrap,2)
  const allowed = t.allowed
  network({ binding:digest, allowed, routes:[], protocol }, {digest})
  const key = createPublicKey({key:{kty:'OKP',crv:'Ed25519',x:t.key},format:'jwk'})
  ensure(key.export({format:'jwk'}).x === t.key, 'Noncanonical key')
  return { first, chain, key, allowed, digest, bootstrap:t.bootstrap, minimum:t.minimum }
}

export async function openSubscriber(t,dir) {
  const s = await lstat(dir)
  ensure(s.isDirectory() && s.uid === process.getuid() && !(s.mode & 0o077), 'Private route state')
  const name = 'beacon-routes.json'
  let prior
  try {
    const saved = JSON.parse(await bounded(dir+'/'+name,32768))
    ensure(saved.binding === t.digest, 'Different route trust')
    validate(t,saved.record,true)
    prior = saved.record
  } catch (e) { if (e.code !== 'ENOENT') throw e }
  return new Subscriber(t,prior,record => save(dir,name,encode({binding:t.digest,record})))
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  process.umask(0o077)
  const [path,digest,dir,first,chain,...extra] = process.argv.slice(2)
  ensure(!extra.length, 'Unexpected arguments')
  const t = trust(await bounded(path),digest,first,chain)
  await commands(await openSubscriber(t,dir))
}
