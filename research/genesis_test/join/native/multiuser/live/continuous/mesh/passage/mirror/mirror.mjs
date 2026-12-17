// Private operator process. Neither the admin panel nor the proof socket grants signing authority.
import { createRequire } from 'node:module'
import { join } from 'node:path'
import { lstat, unlink } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import { pathToFileURL } from 'node:url'
import { anchor, file, need, valid } from './archive.mjs'
import { local } from './operator.mjs'
import { Space, HostTraffic } from './resources.mjs'
import { Mirror, sha } from './storage.mjs'
import { trust, openSubscriber } from './beacon/peer/observer.mjs'
import { placement } from './beacon/peer/provider.mjs'
import { connect, identity, protocol, publish } from './beacon/peer/swarm.mjs'

const mesh=pathToFileURL(join(process.env.BEACON_MESH,'peer.mjs'))
const {lpStream}=await import(createRequire(mesh).resolve('@libp2p/utils'))

export async function offer(peer,m) {
  let active=0
  await peer.node.handle(protocol,async (stream,connection)=>{
    if (active>=6) return stream.abort(Error('Busy'))
    active++
    try {
      const opts={signal:AbortSignal.timeout(12000)}
      const io=lpStream(stream,{maxDataLength:59,maxBufferSize:256})
      const key=Buffer.from((await io.read(opts)).subarray()).toString()
      need(valid(key),'CID required')
      const route=connection.remoteAddr.toString().includes('/p2p-circuit')?'relay':'direct'
      const body=await m.serve(key,route)
      await io.write(body,opts)
      await stream.close(opts)
      m.contribution?.record(route,body.length)
      m.delivery={at:Date.now(),route}
    } catch (e) { stream.abort(e) } finally { active-- }
  },{maxInboundStreams:6,runOnLimitedConnection:true})
}

export async function serve(m,run) {
  const socket=join(run,'proof.sock')
  const old=await lstat(socket).catch(e=>{if(e.code!=='ENOENT')throw e})
  if(old) {
    need(old.isSocket() && old.uid===process.getuid(),'Private socket required')
    await unlink(socket)
  }
  return local({dir:m.store.dir,get:k=>m.serve(k,'socket')},run)
}

async function run(home,approval) {
  process.umask(0o077)
  const p=name=>join(home,name)
  if (approval==='identity') {
    const id=await identity(p('transport.key'),true)
    console.log(id.id)
    return
  }
  const b=await file(p('policy.json'),4096)
  need(sha(b)===approval,'Authenticate policy independently')
  const cfg=JSON.parse(b)
  need(Object.keys(cfg).sort().join() === 'pins,placement,target,trust' &&
    Object.values(cfg).every(d=>typeof d==='string' && /^[a-f0-9]{64}$/.test(d)), 'Policy format')
  const prefs=JSON.parse(await file(p('settings.json'),4096))
  need(prefs.enabled===true,'Off')
  const floor=await anchor(p('target.json'),cfg.target)
  const pinBytes=await file(p('pins.json'),16384)
  const pins=JSON.parse(pinBytes)
  need(pins.cid===floor.first && pins.chain===floor.chain &&
    sha(pinBytes)===cfg.pins,'Unbound chain')
  const t=trust(await file(p('trust.json'),16384),cfg.trust,floor.first,floor.chain)
  const own=await identity(p('transport.key'))
  const {config,policy}=placement(await file(p('placement.json'),16384),cfg.placement,'provider',own.id)
  need(policy.first===floor.first && policy.chain===floor.chain,'Placement chain')
  const space=new Space(home,prefs.disk)
  const sub=await openSubscriber(t,p('routes'))
  let blocked
  const fetch=async k=>{
    if(blocked) throw blocked
    const r=await sub.get(k)
    return {bytes:Buffer.from(r.data,'base64'),path:r.path}
  }
  const m=await Mirror.open({dir:p('ipfs'),temp:p('work'),pins:p('pins.json'),digest:cfg.pins,
    disk:prefs.disk,through:prefs.through,traffic:prefs.traffic,fetch,space,guard:()=>{if(blocked) throw blocked}})
  const host=new HostTraffic(m.store.db)
  let peer,server,timer,announce,phase='replay',synced=null,stopping=false
  m.store.db.exec('CREATE TABLE IF NOT EXISTS sync(id INTEGER PRIMARY KEY, at INTEGER, height INTEGER)')
  const last=m.store.db.prepare('SELECT at,height FROM sync WHERE id=1').get()
  if(last && last.height===m.store.head?.height && last.at<=Date.now()) synced=last.at
  const remember=()=>{
    synced=Date.now()
    m.store.db.prepare('INSERT OR REPLACE INTO sync VALUES(1,?,?)').run(synced,m.store.head.height)
  }
  const stop=()=>{stopping=true}
  process.on('SIGINT',stop)
  process.on('SIGTERM',stop)
  const report=()=>{
    const use=m.meter.usage()
    const head=m.available?m.store.head:null
    const contribution=m.contribution.summary()
    const recent=contribution.last && Date.now()>=contribution.last.at && Date.now()-contribution.last.at<120000
    const budget=m.meter.limits()
    const network=host.sample(use.day)
    if(network.bytes>=prefs.traffic) throw Error('Traffic quota')
    if(Date.now()-space.at>30000) space.refresh()
    process.stdout.write(JSON.stringify({phase:m.available?phase:phase==='replay'?'replay':'repair',
      through:prefs.through,verified:head?.height??null,retained:m.store.head?.height??null,
      synced,disk:m.store.bytes,...use,paths:m.paths,repaired:m.repaired,
      contribution,allocated:space.measured.bytes,backup:space.measured.backup,
      hostBytes:network.bytes,hostGap:!!network.gap,
      reachable:head && recent && !budget.full ? contribution.last.route : null,
      serving:!!(server && head && !budget.full),trafficLimited:budget.full,
      partial:budget.partial,intakeLimited:budget.intake,signer:false,writes:false})+'\n')
  }
  const announceHead=async()=>{
    if (m.available && !prefs.through && !stopping) await publish(peer,m.store.head,t).catch(()=>{})
  }
  try {
    report()
    // Stop networking on the observed host ceiling or unreadable counters.
    // A fresh process rechecks the durable meter before starting any sockets.
    timer=setInterval(()=>{
      try { report() } catch(e) {
        blocked=e
        m.available=false
        clearInterval(timer)
        stopping=true
        // Abort further transport while the native child unwinds.
        sub.close().catch(()=>{})
        peer?.node.stop().catch(()=>{})
      }
    },3000)
    await m.boot(floor)
    if (stopping) return
    space.refresh()
    report()
    peer=await connect({pins:{cid:t.first}},config,own.key,false,()=>{})
    await offer(peer,m)
    server=await serve(m,p('run'))
    phase=prefs.through?'selected':'waiting'
    if(m.paths.direct+m.paths.relay) remember()
    announce=setInterval(announceHead,15000)
    let nextAudit=Date.now()+300000
    let retry=0
    while(!stopping) {
      report()
      if (!m.available || Date.now()>=nextAudit) {
        phase='repair'
        try {
          await m.scrub()
          phase=prefs.through?'selected':'waiting'
          nextAudit=Date.now()+300000
        } catch { await delay(5000);continue }
      }
      if (prefs.through || Date.now()<retry) { await delay(1500);continue }
      try {
        const hint=await sub.next(m.store.head.height,5000)
        if(!hint) {phase='waiting';continue}
        phase='sync'
        report()
        try {
          await m.advance(hint)
          remember()
          phase='waiting'
          await announceHead()
        } catch(e) {
          // Native replay cannot be reused after any aborted request. Keep
          // the prior committed prefix online during quota pauses and retries.
          const disk=['Payload quota','Disk reserve'].includes(e.message)||e.code==='ENOSPC'
          const traffic=e.message==='Traffic quota'
          phase=disk?'disk':traffic?'traffic':'paused'
          await m.child.close()
          retry=disk?Infinity:traffic?(m.meter.usage().day+1)*86400000:Date.now()+30000
          while(!stopping && Date.now()<retry && m.available) {
            if(Date.now()>=nextAudit) {
              try {await m.scrub()} catch {break}
              nextAudit=Date.now()+300000
            }
            await delay(1500)
          }
          if(!stopping) {
            phase='replay'
            await m.boot(floor)
            phase='waiting'
          }
        }
      } catch {
        if(!m.available) throw Error('Verified history unavailable')
        phase='paused'
        await delay(3000)
      }
    }
  } finally {
    clearInterval(timer);clearInterval(announce)
    try {
      if(server) await new Promise(resolve=>server.close(resolve))
      if(peer) await peer.node.stop()
      await sub.close()
    } finally {
      await m.close()
      if(blocked) throw blocked
    }
  }
}
if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  run(...process.argv.slice(2)).catch(e=>{
    const phase=['Payload quota','Disk reserve'].includes(e.message)||e.code==='ENOSPC'?'disk':
      e.message==='Traffic quota'?'traffic':'paused'
    process.stdout.write(JSON.stringify({phase,serving:false,writes:false})+'\n')
    console.error('Mirror paused / Miroir en pause',e.code||e.name)
    process.exitCode=1
  })
}
