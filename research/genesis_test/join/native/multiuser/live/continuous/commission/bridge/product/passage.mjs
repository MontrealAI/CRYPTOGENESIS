// Private TEST only. One outbound source and one observing peer via loopback.
import { readFileSync, writeFileSync, existsSync, lstatSync, renameSync, realpathSync } from 'node:fs'
import { spawn } from 'node:child_process'
import { createHash } from 'node:crypto'
import { createInterface } from 'node:readline'
import { enroll, resume } from './entrance.mjs'
import { transferWindow } from './relay-window.mjs'
import { prepareMesh } from './mesh.mjs'
import { peerIdFromString } from '@libp2p/peer-id'

process.umask(0o077)
const [command, ...args] = process.argv.slice(2)
const dir = process.cwd()
const local = '127.0.0.1'
const digest = data => createHash('sha256').update(data).digest('hex')
function check (ok) { if (!ok) throw Error('Private TEST approval refused / Autorisation refusée') }
const info = lstatSync(dir)
check(process.getuid() && info.uid === process.getuid() && !(info.mode & 0o077) && realpathSync(dir) === dir)
const create = (path, data) => writeFileSync(path, data, { flag:'wx', mode:0o600 })
const binding = () => {
  const s = lstatSync('binding.json')
  check(s.isFile() && s.size < 4194304)
  return digest(readFileSync('binding.json'))
}
const limits = (cfg, hash) => ({digest:hash,start:cfg.start,end:cfg.end,bytes:cfg.units*1048576})
if (command === 'enroll') {
  const peer = await enroll(dir)
  create('peer.id', peer)
  console.log(peer)
} else if (command === 'stop') {
  if (!existsSync('STOP')) create('STOP', 'revoked')
  console.log('STOP requested / Arrêt demandé')
} else if (command === 'plan') {
  const [role, remote, pin, until, units] = args
  const self = readFileSync('peer.id','utf8')
  resume(dir,self)
  check(['source','observer'].includes(role) && remote !== self && peerIdFromString(remote).toString() === remote)
  const start = Date.now(), end = Date.parse(until)
  check(pin === binding() && start < end && end-start <= 1800000 && !existsSync('STOP'))
  check(Number.isSafeInteger(+units) && +units >= 4 && +units <= 8192)
  const cfg = {role,self,remote,start,end,binding:pin,units:+units}
  const data = JSON.stringify(cfg)
  create('plan.json', data)
  transferWindow(''+dir+'/transfer.db',limits(cfg,digest(data)),{initialize:true}).close()
  console.log(data)
  console.log('OFF / INACTIF', digest(data))
} else if (command === 'run') {
  const data = readFileSync('plan.json')
  check(args[0] === digest(data))
  const cfg = JSON.parse(data)
  const source = cfg.role === 'source'
  const identity = resume(dir,cfg.self)
  check(binding() === cfg.binding)
  const meter = transferWindow(dir+'/transfer.db',limits(cfg,args[0]))
  let ended = false, mesh, child, timer, clock, last, target
  const active = () => !ended && !existsSync('STOP') && meter.allowed()
  const finish = async (failed=false) => {
    if (ended) return
    ended = true
    clearInterval(timer)
    clearTimeout(clock)
    if (failed) process.exitCode = 1
    child?.stdin.end()
    child?.kill()
    try { await mesh?.stop() } finally { meter.close() }
    console.log('OFF / INACTIF')
  }
  const fail = () => { if (!ended) { console.error('HOLD / Vérification requise'); void finish(true) } }
  try {
    check(active())
    const floor = existsSync('floor.json') ? readFileSync('floor.json') : null
    check(args[1] === (floor ? digest(floor) : 'empty'))
    const record = value => {
      check(active())
      if (value) {
        const buf = JSON.stringify(value)
        create('floor.tmp',buf)
        renameSync('floor.tmp','floor.json')
        console.log('Verified / Vérifié',value.height,digest(buf))
        if (value.height === target.height && value.link === target.link) console.log('TARGET VERIFIED / CIBLE VÉRIFIÉE')
      }
      last = value
      return last
    }
    child = spawn(process.env.NODE_PYTHON, ['-IB',process.env.NODE_OBSERVER],{stdio:['pipe','pipe','inherit']})
    child.on('error',fail)
    child.on('exit',fail)
    child.stdin.on('error',fail)
    const lines = createInterface({input:child.stdout})[Symbol.asyncIterator]()
    let queue = Promise.resolve()
    function rpc (value, ms=15000) {
      const next = queue.then(async () => {
        check(active())
        clock = setTimeout(fail,ms)
        const input = JSON.stringify(value)
        check(input.length < 6291456)
        child.stdin.write(input+'\n')
        const result = (await lines.next()).value
        clearTimeout(clock)
        check(active() && result && result.length < 2097152)
        return JSON.parse(result)
      })
      queue = next.catch(fail)
      return next
    }
    timer = setInterval(()=>{ if (!active()) void finish() },100)
    for (const sig of ['SIGINT','SIGTERM']) process.once(sig,()=>{ void finish() })
    const [first,current,expected] = await rpc({...cfg,parent:process.pid,floor:floor?JSON.parse(floor):null},300000)
    target = expected
    record(current)
    const native = {first,charge:meter.charge,floor:()=>last,onFailure:()=>console.error('Sync interrupted / Synchronisation interrompue')}
    if (source) native.read = key => rpc(['read',key])
    else native.receive = async (key,pairs) => record(await rpc(['receive',[key,pairs]]))
    mesh = await prepareMesh({identity,native,tunnel:true,address:local,port:39101,
      peers:[{id:cfg.remote,ip:local}],outboundOnly:source,
      seeds:source?[{id:cfg.remote,port:39102}]:[],signal:new AbortController().signal,
      allowed:active,reserve:()=>false})
    mesh.node.addEventListener('peer:connect',()=>console.log('Peer connected / Pair connecté'))
    mesh.node.addEventListener('peer:disconnect',()=>console.log('Peer disconnected / Pair déconnecté'))
    await mesh.start()
    console.log(source?'OUTBOUND ONLY / SORTANT UNIQUEMENT':'LOOPBACK ONLY / BOUCLE LOCALE')
  } catch (err) { await finish(true); throw err }
} else throw Error('enroll | plan | run | stop')
