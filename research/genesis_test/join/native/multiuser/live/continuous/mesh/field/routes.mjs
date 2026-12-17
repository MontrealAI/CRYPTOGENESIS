import { createHash,createPublicKey,verify as signed } from 'node:crypto'
import { isIPv4 } from 'node:net'
import { multiaddr } from '@multiformats/multiaddr'
import { ensure,valid,verify,limit,protocol } from '../peer.mjs'
import { bytes } from '../sync.mjs'

export const hash = x => createHash('sha256').update(x).digest('hex')
export function canon(x) {
  if (Array.isArray(x)) return x.map(canon)
  if (x && typeof x === 'object') return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])]))
  return x
}
const raw = x => bytes(canon(x))
const pos = n => Number.isSafeInteger(n) && n >= 1
export function bases(list, min = 1) {
  ensure(Array.isArray(list) && list.length >= min && list.length <= 6 &&
    new Set(list).size === list.length && list.every(u => typeof u === 'string' &&
    /^https:\/\/[a-z0-9.-]+\.[a-z]+(:[0-9]{1,5})?$/.test(u) && new URL(u).origin === u), 'HTTPS origins')
}
export function binding(buf, expected) {
  ensure(buf.length <= 16384 && hash(buf) === expected, 'Independent browser trust digest required')
  const t = JSON.parse(buf)
  const s = t.session
  ensure(t.schema === 'join-trust-1' && pos(t.minimum) && s.purpose === 'continuous-test' &&
    s.launch === 'pq-only-valueless-v1' && s.rounds === 'standard-dual-pq-rounds-v2' &&
    valid(s.pins.cid) && s.pins.height === 1 && s.providers.length === 1 &&
    s.relays.length === 1 && s.providers[0] === s.relays[0], 'TEST profile')
  bases(s.providers)
  bases(t.bootstrap,2)
  const key = createPublicKey({ key:{ kty:'OKP', crv:'Ed25519',
    x:Buffer.from(t.key,'base64').toString('base64url') },format:'jwk' })
  return { key, room:hash(raw(s)), origin:s.providers[0], pins:s.pins, bootstrap:t.bootstrap,
    floor:t.minimum, digest:expected }
}

export function authenticate(t,e,now=Date.now(),old=false) {
  const b=e.body
  ensure(raw(e).length <= 16384 && signed(null,raw(b),t.key,Buffer.from(e.signature,'base64')), 'Signature')
  ensure(b.schema === 'join-routes-1' && b.chain === t.pins.chain && b.room === t.room, 'Wrong room')
  ensure(pos(b.version) && (old || b.version >= t.floor) && pos(b.issued) && pos(b.expires) &&
    b.issued < b.expires && b.expires-b.issued <= 21600000 &&
    (old || (b.issued <= now && now < b.expires)), 'Expired or stale')
  ensure(pos(b.height) && b.height <= 512 && valid(b.root), 'Checkpoint')
  bases(b.gateways); bases(b.proofs); bases(b.signals,0)
  return b
}

export function choose(t, candidates, previous, now=Date.now()) {
  const good=[]
  for (const e of candidates) {
    try { authenticate(t,e,now); good.push(e) } catch {}
  }
  if (previous) authenticate(t,previous,now,true)
  if (!good.length && previous) { authenticate(t,previous,now); good.push(previous) }
  ensure(good.length, 'No signed directory')
  const best=good.sort((x,y)=>y.body.version-x.body.version)[0]
  const b=best.body
  for (const {body:p} of [...good,previous].filter(Boolean)) {
    ensure(p.version<=b.version && (p.version!==b.version || raw(p).equals(raw(b))), 'Directory rollback or conflict')
    ensure(p.height<=b.height && (p.height!==b.height || p.root===b.root), 'Checkpoint conflict')
  }
  return best
}

export function privateIP(ip) {
  return isIPv4(ip) && /^(10\.|172\.(1[6-9]|2[0-9]|3[01])\.|192\.168\.)/.test(ip)
}
export function network(config,trust) {
  ensure(config.binding === trust.digest && config.protocol === protocol, 'Network binding')
  const {routes,allowed,listen,via}=config
  ensure(Array.isArray(allowed) && allowed.length && allowed.length<=32 && allowed.every(privateIP),'Private addresses')
  const address = (a,tail) => {
    ensure(typeof a==='string' && a.length<300 && multiaddr(a).toString()===a,'Multiaddr')
    const parts=a.split('/')
    ensure(parts[1]==='ip4' && allowed.includes(parts[2]) && parts[3]==='tcp' &&
      pos(Number(parts[4])) && Number(parts[4])<=65535 && tail.test(parts.slice(5).join('/')), 'Unapproved endpoint')
  }
  if (listen) address(listen,/^$/)
  if (via) address(via,/^p2p\/[A-Za-z0-9]{32,64}$/)
  ensure(Array.isArray(routes) && routes.length<=8,'Peer bound')
  for (const a of routes) address(a,/^p2p\/[A-Za-z0-9]{32,64}(\/p2p-circuit\/p2p\/[A-Za-z0-9]{32,64})?$/)
  ensure(!via || listen, 'Listener required')
  return config
}

export async function get(url,max=limit) {
  const r=await fetch(url,{redirect:'error',credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(5000)})
  if (r.status!==200) { await r.body?.cancel(); throw Error('Unavailable') }
  let n=0
  const chunks=[]
  for await (const chunk of r.body) {
    n+=chunk.length
    ensure(n<=max,'Size bound')
    chunks.push(chunk)
  }
  return Buffer.concat(chunks)
}
export async function collect(bases,path,max) {
  const all=await Promise.allSettled(bases.map(async base=>JSON.parse(await get(base+path,max))))
  return all.filter(r=>r.status==='fulfilled').map(r=>r.value)
}

// A feed is a proposal. Every prefix must agree with replay before publication.
export function selectHead(t,b,feeds,prior) {
  const histories=[]
  for (const f of feeds) {
    const rows=f.entries
    if (!Array.isArray(rows) || !rows.length || rows.length>512 || rows[0]?.chain!==t.pins.chain) continue
    ensure(rows.every((r,i)=>r?.chain===t.pins.chain && r.height===i+1 && valid(r.cid)) &&
      rows[0].cid===t.pins.cid, 'Wrong feed')
    if (rows.length>=b.height) ensure(rows[b.height-1].cid===b.root,'Feed conflict')
    if (prior && rows.length>=prior.height) ensure(rows[prior.height-1].cid===prior.root,'Prior conflict')
    histories.push(rows)
  }
  histories.sort((x,y)=>y.length-x.length)
  const best=histories[0] ?? []
  for (const rows of histories) ensure(rows.every((r,i)=>r.cid===best[i].cid),'Conflicting feeds')
  const target=best.length>=b.height ? {height:best.length,root:best.at(-1).cid} : {height:b.height,root:b.root}
  ensure(!prior || target.height>=prior.height,'Stale tip')
  return {...target, entries:best}
}
export async function prefixes(m,target,anchors) {
  const parts=['checkpoints','seals','receipts']
  ensure(m.schema==='join-native-history-1' && valid(m.profile) && parts.every(k=>
    Array.isArray(m[k]) && m[k].length===target.height && m[k].every(valid)), 'Manifest')
  for(const {height:h,root,cid} of [...anchors,...target.entries,target]) {
    ensure(pos(h) && h<=target.height,'Bad prefix')
    const fields=Object.fromEntries(parts.map(k=>[k,m[k].slice(0,h)]))
    await verify(root??cid,raw({...m,...fields}))
  }
  return new Set([m.profile,...parts.flatMap(k=>m[k])])
}
