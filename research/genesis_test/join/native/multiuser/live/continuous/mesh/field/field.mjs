import { readFile,readdir,lstat } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import { ensure,valid,read,verify,save,replay,exchange } from '../peer.mjs'
import { bytes } from '../sync.mjs'
import { binding,hash,choose,authenticate,selectHead,prefixes,get,collect,network } from './routes.mjs'
import { connect,identity,edge,share } from './transport.mjs'

export async function archive(dir,t,target,anchors,prior,fetchObject) {
  let used=0
  for (const id of await readdir(dir)) if (valid(id)) used+=(await lstat(dir+'/'+id)).size
  const max=128<<20
  ensure(used<=max,'Archive full')
  async function take(k) {
    try { return await read(dir,k) } catch(e) { if (e.code!=='ENOENT') throw e }
    const data=await verify(k,await fetchObject(k))
    ensure((used+=data.length)<=max,'Archive full')
    await save(dir,k,data)
    return data
  }
  const manifest=JSON.parse(await take(target.root))
  const ids=await prefixes(manifest,target,[...anchors,prior].filter(Boolean))
  for (const id of ids) await take(id)
  const n=await replay(dir,t.pins,target.root,prior)
  ensure(n.height===target.height && n.first===t.pins.cid && n.objects.length===4*n.height+1,'Replay')
  return n
}

export function fetcher(peer,routes,b,live,log) {
  const dead=new Set()
  const plan=[...routes.filter(x=>!x.includes('circuit')),...routes.filter(x=>x.includes('circuit')),
    ...new Set([...b.proofs,...b.gateways])]
  return async key=>{
    for (const a of plan) {
      if (dead.has(a)) continue
      for (let i=0;i<2;i++) {
        live()
        try {
          const r=a.startsWith('https:') ? {path:'https',data:await verify(key,await get(a+'/ipfs/'+key))}
            : await exchange(peer,a,key)
          log({action:'received',cid:key,path:r.path,route:hash(a),bytes:r.data.length})
          return r.data
        } catch { log({action:'failed-read',cid:key,route:hash(a),attempt:i+1}) }
      }
      dead.add(a)
    }
    throw Error('Proof unavailable')
  }
}

const absent=e=>{ if (e.code!=='ENOENT') throw e }
// Retain a signed route floor before the first object write. On restart, only
// a successful native replay may promote partial bytes into the served index.
export async function reopen(dir,t,record) {
  const partial=await readFile(dir+'/route.json').then(JSON.parse).catch(absent)
  if (!partial) {
    ensure(record || !(await readdir(dir)).length,'Use a new field store')
    return record
  }
  ensure(partial.binding===t.digest,'Partial store binding')
  const b=authenticate(t,partial.record,Date.now(),true)
  if (record) {
    const prior=authenticate(t,record,Date.now(),true)
    ensure(b.version>=prior.version && b.height>=prior.height &&
      (b.height!==prior.height || b.root===prior.root) &&
      (b.version!==prior.version || hash(bytes(b))===hash(bytes(prior))), 'Invalid route floor')
  }
  return partial.record
}
export async function remember(dir,t,record) {
  authenticate(t,record)
  await save(dir,'route.json',bytes({binding:t.digest,record}))
  return record
}
export async function run([role,dir,source,digest,peers,identityPath,edgePort]) {
  if (role==='identity') return console.log((await identity(dir,true)).id)
  ensure(['sync','mirror','relay','check'].includes(role),'Role')
  const t=binding(await readFile(source),digest)
  const config=network(JSON.parse(await readFile(peers)),t)
  const info=await lstat(dir)
  ensure(info.isDirectory() && info.uid===process.getuid() && !(info.mode&0o077),'Private state directory')
  const state=dir+'/field.json'
  const saved=await readFile(state).then(JSON.parse).catch(absent)
  let prior=saved?.head, record=saved?.record
  if (saved) {
    ensure(saved.binding===digest && prior && record,'Archive binding')
    authenticate(t,record,Date.now(),true)
    ensure(Array.isArray(saved.objects) && saved.objects.length===4*prior.height+1 &&
      saved.objects.every(valid) && prior.height<=512 && prior.height>=record.body.height, 'Invalid archive index')
  }
  let floor=await reopen(dir,t,record)
  const log=o=>console.log(JSON.stringify({time:Date.now(),room:t.room,...o}))
  if (role==='check') {
    ensure(prior,'No archive')
    const b=authenticate(t,record,Date.now(),true)
    const m=JSON.parse(await read(dir,prior.root))
    await prefixes(m,{...prior,entries:[]},[b])
    for(const id of saved.objects) await read(dir,id)
    const n=await replay(dir,t.pins,prior.root,prior)
    ensure(JSON.stringify(n.objects)===JSON.stringify(saved.objects) && n.height===prior.height,'Incomplete archive')
    return log({action:'historical',height:n.height,root:n.root,objects:n.objects.length,tip:n.tip,last:n.last,fees:n.fees})
  }
  ensure(role==='sync' ? !config.listen : !!config.listen,'Explicit listener required for server roles')
  ensure(role!=='relay' || (!config.via && !config.routes.length),'Relay must be independent')
  const {key,id}=await identity(identityPath)
  let stop=false,wake=false
  for (const sig of ['SIGTERM','SIGINT']) process.on(sig,()=>{ stop=true })
  ensure(role!=='mirror' || Number.isInteger(Number(edgePort)) && Number(edgePort)>1023 && Number(edgePort)<=65535, 'Mirror port')
  const peer=await connect(t,config,key,role==='relay',()=>{ wake=true })
  const view={objects:new Set()}
  let server
  try {
    log({action:'transport',role,peer:hash(id),signer:false,writes:false})
    if (role==='relay') {
      while (!stop) await delay(500)
      return
    }
    if (role==='mirror') {
      await share(peer,dir,view,log)
      server=await edge(t,dir,view,Number(edgePort),log)
      if (prior) {
        const n=await replay(dir,t.pins,prior.root,prior)
        const m=JSON.parse(await read(dir,prior.root))
        await prefixes(m,{...prior,entries:[]},[record.body])
        view.objects=new Set(n.objects)
        log({action:'reopened',...prior})
      }
    }
    do {
      wake=false
      try {
        const candidates=await collect(t.bootstrap,'/routes.json',16384)
        const selected=choose(t,candidates,floor)
        if (selected.body.version!==floor?.body.version) floor=await remember(dir,t,selected)
        const live=()=>{ ensure(!stop,'Stopping'); return authenticate(t,selected) }
        const b=live()
        const validRecords=[]
        for (const e of candidates) {
          try { validRecords.push(authenticate(t,e)) } catch {}
        }
        const target=selectHead(t,b,await collect(b.gateways,'/feed/'+t.room,1<<20),prior)
        if (prior?.root===target.root && view.objects.size && b.version===record.body.version) {
          await prefixes(JSON.parse(await read(dir,prior.root)),target,validRecords)
          log({action:'unchanged',...prior})
        } else {
          const n=await archive(dir,t,target,[b,record?.body,...validRecords],prior,
            fetcher(peer,config.routes,b,live,log))
          live()
          const head={height:n.height,root:n.root}
          await save(dir,'field.json',bytes({binding:digest,record:selected,head,objects:n.objects}))
          prior=head; record=selected; view.objects=new Set(n.objects)
          log({action:'retained',...head,objects:n.objects.length,version:b.version,tip:n.tip,last:n.last})
          if(role==='mirror') await peer.node.services.pubsub.publish(peer.topic,bytes(head)).catch(()=>{})
        }
      } catch(e) {
        if (role==='sync') throw e
        log({action:'paused',reason:e.message,archive:prior?.root??null})
      }
      if (role==='sync') break
      for(let i=0;i<30 && !stop && !(wake && i>=3);i++) await delay(1000)
    } while (!stop)
  } finally { server?.close(); await peer.node.stop() }
}
