// Private TEST operator utility. No imports from packages, downloads or websites.
import { createHash, createPublicKey, verify } from 'node:crypto'
import { constants, lstatSync, readdirSync, openSync, fstatSync, readSync, closeSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { isIPv4 } from 'node:net'

export const profiles = Object.freeze({
  pages1: Object.freeze({
    source: 'a7c7bbc07073243f6267ef4918412de6300d5b77',
    candidate: '909760b719e0769e8f5a7554bd244c4dcbea5a0204c54a582f1f716415aacff4',
    node: '0a1a94e87a202f1e58d28c5db43caf97fa43ba2f28b0f2b108c6543d72743830',
    bytes: 56522645,
    inventory: '50aab49844d9512df60a463416ddf3598a7e2b3bee1e96246076a9617f0027ca'
  }),
  beacon1: Object.freeze({
    source: '409fe81008e34e6927212f0b738785fe28d1936b',
    candidate: 'bf72b693172dce678be00a98602378cd0144e34d980d15c79f35dc6f80f05007',
    node: '8e862ea67804f44df086e7b6ad62d0e9d4843a29c77bf5e430b696fe0456d539',
    bytes: 56512142,
    inventory: '7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1'
  })
})
function need(ok, reason) { if (!ok) throw Error(reason) }
function profile(id) {
  need(Object.hasOwn(profiles,id), 'Unknown source')
  return profiles[id]
}
const sha = b => createHash('sha256').update(b).digest('hex')
const json = b => JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b))
function read(file, max=16384, onlyHash=false) {
  const fd=openSync(file, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const {size}=fstatSync(fd)
    need(fstatSync(fd).isFile() && size>0 && size<=max, 'Unexpected input size or type')
    const buf=Buffer.alloc(onlyHash ? Math.min(262144,size) : size)
    const h=createHash('sha256')
    let total=0
    while (total<size) {
      const n=readSync(fd,buf,onlyHash?0:total,Math.min(buf.length,size-total),null)
      need(n>0,'Incomplete file')
      if (onlyHash) h.update(buf.subarray(0,n))
      total+=n
    }
    need(readSync(fd,Buffer.alloc(1),0,1,null)===0,'Input changed')
    return onlyHash ? {size,hash:h.digest('hex')} : buf
  } finally { closeSync(fd) }
}

export function statement(id) {
  const p=profile(id)
  return Buffer.from(JSON.stringify({
    scope:'MontrealAI/CRYPTOGENESIS/TEST-distribution-v1', source:p.source,
    candidate_sha256:p.candidate, package:'SOVEREIGN-NODE-TEST-'+id+'.zip',
    bytes:p.bytes, package_sha256:p.node, participant_inventory_sha256:p.inventory
  },null,2)+'\n')
}
export function inspect(id, candidate, archive) {
  const p=profile(id)
  need(sha(read(candidate,65536))===p.candidate,'Candidate mismatch')
  const actual=read(archive,p.bytes,true)
  need(actual.size===p.bytes && actual.hash===p.node,'Package mismatch')
  return statement(id)
}
export function signature(id, rawSignature, independentlyPinnedKey) {
  need(rawSignature.length===64 && /^[\w-]{43}$/.test(independentlyPinnedKey),'Signature format')
  const key=createPublicKey({format:'jwk',key:{kty:'OKP',crv:'Ed25519',x:independentlyPinnedKey}})
  need(key.export({format:'jwk'}).x===independentlyPinnedKey &&
    verify(null,statement(id),key,rawSignature),'Unauthenticated TEST release')
}

function inventoryFiles(id, inventory) {
  const b=read(inventory,65536)
  need(sha(b)===profile(id).inventory,'Browser inventory mismatch')
  const doc=json(b)
  const files=id==='pages1' ? doc : Object.fromEntries(
    Object.entries(doc.files).filter(([name])=>name.startsWith('web/')).map(([name,h])=>[name.slice(4),h]))
  return files
}
export function participant(id, inventory, app) {
  const files=inventoryFiles(id,inventory)
  const missing=new Set(Object.keys(files))
  need(missing.size>0,'Empty inventory')
  function walk(dir,prefix) {
    need(lstatSync(dir).isDirectory(),'Unexpected directory')
    for (const item of readdirSync(dir,{withFileTypes:true})) {
      const path=join(dir,item.name), name=prefix+item.name
      if (item.isDirectory()) {
        need([...missing].some(x=>x.startsWith(name+'/')),'Extra directory')
        walk(path,name+'/')
      } else {
        need(item.isFile() && missing.delete(name) &&
          read(path,32*1024*1024,true).hash===files[name],'Browser bytes mismatch')
      }
    }
  }
  walk(app,'')
  need(!missing.size,'Missing browser asset')
  return Object.keys(files).length
}

const positive=n=>Number.isSafeInteger(n)&&n>0
function origins(a) {
  return Array.isArray(a) && a.length>=2 && a.length<=6 && new Set(a).size===a.length &&
    a.every(x=>typeof x==='string' && /^https:\/\/[a-z0-9.-]+\.[a-z]+(:[0-9]{1,5})?$/.test(x)
      && new URL(x).origin===x)
}
function pinned(buffer, digest) {
  need(sha(buffer)===digest,'Independent policy pin mismatch')
  return json(buffer)
}
export function binding(pins, browser, peer=null) {
  // The independent digests cover all bytes, including issuer keys, rule pins and route floors.
  const p=pinned(...pins), t=pinned(...browser), s=t.session
  const keys=['chain','cid','head','height','pin','tip']
  need(Object.keys(p).sort().join()===keys.join() && p.height===1 &&
    /^bafkrei[a-z2-7]{52}$/.test(p.cid) && /^[a-f0-9]{64}$/.test(p.head) &&
    [p.chain,p.pin,p.tip].every(v=>typeof v==='string' && /^[a-f0-9]{96}:[a-f0-9]{96}$/.test(v)),
    'Native policy shape')
  need(t.schema==='join-trust-1' && positive(t.minimum) && origins(t.bootstrap) &&
    typeof t.key==='string' && Buffer.from(t.key,'base64').length===32 &&
    Buffer.from(t.key,'base64').toString('base64')===t.key &&
    s.purpose==='continuous-test' && s.launch==='pq-only-valueless-v1' &&
    s.rounds==='standard-dual-pq-rounds-v2' && s.source==='e555d866a85fbebf918fcf0761ec62bbf0dba388' &&
    Object.keys(s.pins).sort().join()===keys.join() && keys.every(k=>p[k]===s.pins[k]),
    'Different browser policy')
  if (peer) {
    const n=pinned(...peer)
    need(n.schema==='node-native-trust-1' && n.first===p.cid && n.chain===p.chain &&
      positive(n.minimum) && origins(n.bootstrap) && typeof n.key==='string' &&
      Buffer.from(n.key,'base64url').length===32 && Buffer.from(n.key,'base64url').toString('base64url')===n.key &&
      Array.isArray(n.allowed) && n.allowed.length>=1 && n.allowed.length<=32 &&
      n.allowed.every(ip=>isIPv4(ip)&&/^(10\.|172\.(1[6-9]|2[0-9]|3[01])\.|192\.168\.)/.test(ip)),
      'Different peer policy')
  }
}

// Explicit approved origin only. No HTML execution, redirects, wallet data or submissions.
export async function readback(id, inventory, url, trust, request=fetch) {
  const files=inventoryFiles(id,inventory)
  const {origin}=new URL(url)
  need(/^[a-f0-9]{64}$/.test(trust) && /^https:\/\/[a-z0-9.-]+\.[a-z]+(:[0-9]{1,5})?$/.test(origin) &&
    url===origin+'/?net='+trust,'Use exact approved HTTPS URL')
  const entries=[['/trust.json',trust],['/?net='+trust,files['index.html']]]
  for (const language of ['en','fr']) {
    const query='?'+language+'&net='+trust
    entries.push(['/'+query,files['index.html']],['/wallet.html'+query,files['wallet.html']])
  }
  for (const [name,digest] of Object.entries(files)) entries.push(['/'+name,digest])
  let received=0
  for (const [path,expected] of entries) {
    const reply=await request(origin+path,{method:'GET',redirect:'error',credentials:'omit',
      cache:'no-store',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)})
    need(reply.status===200 && !reply.redirected && reply.body,'Entry unavailable')
    const h=createHash('sha256')
    let size=0
    for await(const b of reply.body) {
      size+=b.length
      received+=b.length
      need(size<=(path==='/trust.json'?16384:32*1024*1024) && received<=64*1024*1024,'Read budget')
      h.update(b)
    }
    need(h.digest('hex')===expected,'Serving different bytes')
  }
  return {responses:entries.length,decoded_bytes:received}
}

async function run([action,id,...args]) {
  const record={source:profile(id).source, public_writes:false, status:'HOLD'}
  if(action==='inspect' && args.length===2) return process.stdout.write(inspect(id,...args))
  const url=action==='readback' ? args.pop() : undefined
  if(action==='readback') { need(url,'URL required'); action='site' }
  need(['release','site'].includes(action) &&
    args.length===(action==='release'?4:id==='pages1'?10:12),'Arguments')
  const [candidate,archive,sig,key,inventory,app,p,pin,t,trust,n,peer]=args
  inspect(id,candidate,archive)
  signature(id,read(sig,64),key)
  if(action==='site') {
    record.assets=participant(id,inventory,app)
    binding([read(p),pin],[read(t),trust],id==='pages1'?null:[read(n),peer])
    record.policy_match=true
    if(url) record.https=await readback(id,inventory,url,trust)
  }
  console.log(JSON.stringify({...record,distribution_signature:true}))
}
if (process.argv[1] && import.meta.url===pathToFileURL(resolve(process.argv[1])).href) {
  try { await run(process.argv.slice(2)) }
  catch { console.error('HOLD · TEST verification incomplete / Vérification TEST incomplète'); process.exitCode=1 }
}
