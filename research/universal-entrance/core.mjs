// Research only. An authenticated caller supplies the current release pin.
// No wallet execution, network listeners, signing or implicit discovery.
import { createHash } from 'node:crypto'
const hash = data => new Uint8Array(createHash('sha256').update(data).digest())
const bytes = s => new TextEncoder().encode(s)
const string = b => new TextDecoder('utf-8',{fatal:true}).decode(b)

const SIZE = 262144, MAX = 128 * 1024 * 1024
export function check(ok, reason) {
  if (!ok) throw Error(reason)
}
export function cid(data) {
  let out='b', bits=0, acc=0
  const alphabet='abcdefghijklmnopqrstuvwxyz234567'
  for (const x of [1,85,18,32,...hash(data)]) {
    acc=(acc<<8)|x
    bits+=8
    while (bits>=5) out+=alphabet[(acc>>(bits-=5))&31]
  }
  if (bits) out+=alphabet[(acc<<(5-bits))&31]
  return out
}
const valid = x => typeof x==='string' && /^bafkrei[a-z2-7]{52}$/.test(x)
function pathOK(path) {
  return typeof path==='string' && path.length<=240 &&
    path.split('/').every(p=>/^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$/.test(p) && !p.endsWith('.'))
}
const schema='sovereign-test-assets-1'
export function pack(files) {
  const blocks=new Map(), rows=[]
  let total=0
  check(files instanceof Map && files.has('index.html') && files.size<=1024,'entry')
  for (const path of [...files.keys()].sort()) {
    const data=files.get(path), keys=[]
    check(pathOK(path) && data instanceof Uint8Array && (total+=data.length)<=MAX,'asset')
    for (let i=0;i<data.length;i+=SIZE) {
      const part=new Uint8Array(data.subarray(i,i+SIZE)), key=cid(part)
      blocks.set(key,part)
      keys.push(key)
    }
    rows.push([path,data.length,keys])
  }
  const manifest=bytes(JSON.stringify([schema,rows]))
  check(manifest.length<=SIZE,'manifest size')
  const root=cid(manifest)
  blocks.set(root,manifest)
  return {root,blocks}
}

// Ordered providers may include local storage, peers and interchangeable gateways.
// Only block requests are retried. Providers must enforce byte and time bounds.
export async function recover(root,providers,limit) {
  check(valid(root) && Number.isSafeInteger(limit) && limit>0 && limit<=MAX+SIZE,'policy')
  check(Array.isArray(providers) && providers.length && providers.length<=8,'providers')
  const blocks=new Map()
  async function get(key,length) {
    check(valid(key),'key')
    if (blocks.has(key)) return blocks.get(key)
    for (const read of providers) {
      try {
        const data=await read(key,length)
        if (data instanceof Uint8Array && data.length<=length && cid(data)===key) {
          const copy=new Uint8Array(data)
          blocks.set(key,copy)
          return copy
        }
      } catch { /* unavailable */ }
    }
    throw Error('unavailable or altered block')
  }
  const manifest=await get(root,Math.min(limit,SIZE))
  const doc=JSON.parse(string(manifest))
  check(Array.isArray(doc) && doc.length===2 && doc[0]===schema &&
    Array.isArray(doc[1]) && doc[1].length<=1024,'schema')
  let total=manifest.length, last=''
  const files=new Map()
  for (const row of doc[1]) {
    check(Array.isArray(row) && row.length===3,'row')
    const [path,n,keys]=row
    check(pathOK(path) && path>last && Number.isSafeInteger(n) && n>=0 &&
      (total+=n)<=limit && total-manifest.length<=MAX &&
      Array.isArray(keys) && keys.length===Math.ceil(n/SIZE),'inventory or quota')
    last=path
    const data=new Uint8Array(n)
    for (let i=0;i<keys.length;i++) {
      const length=Math.min(SIZE,n-i*SIZE)
      const b=await get(keys[i],length)
      check(b.length===length,'chunk')
      data.set(b,i*SIZE)
    }
    files.set(path,data)
  }
  check(files.has('index.html') && cid(bytes(JSON.stringify(doc)))===root,'closure')
  return {root,files,blocks}
}

// Authority, trusted time and retained floor are external. Inputs are validated
// AFTER detached authentication by the caller. Never read policy from the mirror.
export function admit(record,policy,previous,now) {
  const {network,compatibility,current}=policy
  check(valid(policy.release) && cid(bytes(JSON.stringify(record)))===policy.release,'release pin')
  check(valid(network) && valid(current) &&
    ['reader-test-1','wallet-test-1'].includes(compatibility),'policy')
  check(record.network===network && record.compatibility===compatibility &&
    record.root===current && valid(record.directory) && Number.isSafeInteger(now) &&
    Number.isSafeInteger(record.from) && Number.isSafeInteger(record.until) &&
    record.from<=now && now<record.until && Number.isSafeInteger(record.version) &&
    record.version>0,'release')
  if (previous) {
    check(previous.network===network && previous.compatibility===compatibility &&
      valid(previous.root) && record.parent===previous.root &&
      record.version===previous.version+1,'succession')
  } else check(record.parent===null || valid(record.parent),'parent')
  return current
}

export async function preserve(root,providers,store,policy) {
  check(policy.retain===true,'retention disabled')
  const verified=await recover(root,[store.read,...providers],policy.limit)
  for (const [key,data] of verified.blocks) {
    if (key!==root) await store.put(key,data)
  }
  await store.put(root,verified.blocks.get(root))
  return recover(root,[store.read],policy.limit)
}

// Provision a persistent atomic debit function before enabling sharing.
export function serve(verified,policy,debit) {
  return async key=>{
    check(policy.share===true && valid(key) && verified.blocks.has(key),'not shared')
    const b=new Uint8Array(verified.blocks.get(key))
    check(cid(b)===key && await debit(b.length)===true && policy.share===true,'quota or integrity')
    return b
  }
}

// A verified release names this separate immutable directory. It carries delivery
// hints only. Never accept history or payment authority from these origins.
export function directory(data,record) {
  check(data instanceof Uint8Array && data.length<=8192 && cid(data)===record.directory,'directory pin')
  const [network,origins]=JSON.parse(string(data))
  check(network===record.network && Array.isArray(origins) && origins.length>0 && origins.length<=7,'routes')
  const names=new Set()
  for (const origin of origins) {
    check(typeof origin==='string' && /^https:\/\/[a-z0-9.-]+$/.test(origin) &&
      origin.includes('.') && !names.has(origin),'entrance')
    names.add(origin)
  }
  return [...names]
}

export function gateway(origin) {
  const url=new URL(origin)
  check(url.origin===origin && url.protocol==='https:','HTTPS origin')
  return async (key,max)=>{
    check(valid(key) && Number.isInteger(max) && max>0 && max<=SIZE,'request')
    const response=await fetch(origin+'/ipfs/'+key+'?format=raw',{
      signal:AbortSignal.timeout(6000),credentials:'omit',redirect:'error',
      referrerPolicy:'no-referrer',cache:'no-store',headers:{Accept:'application/vnd.ipld.raw'}
    })
    if (response.status!==200 || response.headers.get('content-type')?.split(';')[0]!=='application/vnd.ipld.raw') {
      await response.body?.cancel()
      throw Error('raw block required')
    }
    const reader=response.body.getReader(), data=new Uint8Array(max)
    let n=0
    try {
      while (true) {
        const {done,value}=await reader.read()
        if (done) break
        data.set(value,n)
        n+=value.length
      }
    } finally { await reader.cancel() }
    check(cid(data.subarray(0,n))===key,'gateway integrity')
    return data.slice(0,n)
  }
}

// Run inside a separately authenticated launcher. Return data, never executable HTML.
// seed reads are independently supplied, including offline copies. The current
// directory can be fetched from any seed, without trusting that seed as authority.
export async function discover(record,policy,previous,now,seeds,connect=gateway) {
  const root=admit(record,policy,previous,now())
  check(Array.isArray(seeds) && seeds.length>0 && seeds.length<=8,'seeds')
  let routes
  for (const seed of seeds) {
    try {
      routes=directory(await seed(record.directory,8192),record)
      break
    } catch { /* try the next independently provisioned entrance */ }
  }
  check(routes,'no verified directory')
  const result=await recover(root,routes.map(connect),policy.limit)
  check(admit(record,policy,previous,now())===root,'expired during retrieval')
  return result
}
