// TEST ONLY. Externally authenticated digest and isolated service account required.
import { createHash } from 'node:crypto'
import { readFileSync, lstatSync, realpathSync, existsSync } from 'node:fs'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { peerIdFromString } from '@libp2p/peer-id'
import { multiaddr } from '@multiformats/multiaddr'
import { enroll, resume } from './entrance.mjs'
import { relayWindow, transferWindow } from './relay-window.mjs'
import { prepareFourRelay, prepareFourFollower } from './four-node-links.mjs'
import { prepareC1Role } from './commission-roles.mjs'
import { requireSourceAddress } from './source-tcp.mjs'
import { generate } from './fixture.mjs'
import { mark, step, preserve, publicFailure } from './startup-diagnostics.mjs'

const check = ok => { if(!ok) throw Error('TEST plan or authority refused') }
const hash = b => createHash('sha256').update(b).digest('hex')
const MiB = 1 << 20
function fields(obj,names){
  check(obj && Object.keys(obj).sort().join()===names.split(' ').sort().join())
}
function peer(e){
  fields(e,'id ip port')
  check(e.port===4401 && peerIdFromString(e.id).toString()===e.id)
  const q=String(e.ip).split('.').map(Number)
  check(q.length===4 && q.join('.')===e.ip && q.every(n=>Number.isInteger(n)&&n>=0&&n<=255) &&
    (q[0]===10 || (q[0]===172 && q[1]>=16 && q[1]<=31) || (q[0]===192 && q[1]===168)))
}
function validate(p){
  fields(p,'v room start end root role me peers')
  check(p.v==='four-test-1' && /^[a-f0-9]{64}$/.test(p.room) && /^bafkrei[a-z2-7]{52}$/.test(p.root))
  check(Number.isSafeInteger(p.start)&&Number.isSafeInteger(p.end)&&p.end>p.start&&
    p.end-p.start<=600000 && Date.now()<p.end)
  const graph=new Map([['a','source b mirror client'],['b','a mirror client'],['source','a mirror'],
    ['mirror','a source b client'],['client','a replacement']])
  check(graph.has(p.role))
  fields(p.peers,graph.get(p.role))
  const ids=new Set(),ips=new Set()
  for(const [name,e] of Object.entries({me:p.me,...p.peers})){
    if(name==='replacement'){
      fields(e,'target relay circuitDigest')
      check(/^[a-f0-9]{64}$/.test(e.circuitDigest))
      for(const id of [e.target,e.relay]){
        check(peerIdFromString(id).toString()===id&&!ids.has(id))
        ids.add(id)
      }
    }else{
      peer(e)
      check(!ids.has(e.id)&&!ips.has(e.ip))
      ids.add(e.id);ips.add(e.ip)
    }
  }
}
function route(r,t){return '/ip4/'+r.ip+'/tcp/4401/p2p/'+r.id+'/p2p-circuit/p2p/'+t.id}
async function run(dir,p,digest,init) {
  validate(p)
  const {start,end,me,role,peers:q,root}=p
  const identity=await step('identity',()=>resume(dir,me.id))
  const isRelay=role==='a'||role==='b'
  const meterFn=isRelay?relayWindow:transferWindow
  const profile='private-overlay'
  const sourceAddress=await step('source-address',()=>requireSourceAddress({profile,source:me.ip,approvedSource:me.ip}))
  const plan={start,end,profile,root,sourceAddress,bind:me.ip,digest:p.room}
  const controller=new AbortController()
  const {signal}=controller
  const fresh=role==='mirror'||role==='client'
  if(fresh) check(!existsSync(join(dir,'blocks'))&&!existsSync(join(dir,'pins')))
  const ledger=await step('window-open',()=>meterFn(join(dir,'window.db'),{digest,start,end,bytes:(isRelay?8:32)*MiB},{initialize:init}))
  if(init){ledger.close();return}
  let closing=false,handles=[],circuits=0,fetch=0,serve=0
  const emit=(event,values={})=>console.log(JSON.stringify({event,role,at:Date.now(),...values}))
  const authorized=()=>!closing&&ledger.allowed()&&!existsSync(join(dir,'STOP'))
  const withdraw=()=>{closing=true;controller.abort()}
  const deadline=setTimeout(withdraw,Math.max(1,end-Date.now()))
  const watch=setInterval(()=>{if(!authorized())withdraw()},50)
  for(const s of ['SIGINT','SIGTERM'])process.once(s,withdraw)
  const common={identity,authorized,signal,plan}
  const add=handle=>{handles.push(handle);return handle}
  const wait=async fn=>{while(authorized()&&!fn())await delay(80);check(authorized())}
  async function follow(seed,entry){
    const follower=add(await prepareFourFollower({...common,plan:{...plan,seed},pinned:[entry]}))
    const receipt=await follower.start()
    await wait(()=>receipt.read(entry.target))
    return {follower,receipt}
  }
  let first
  try{
    check(authorized())
    if(isRelay){
      const pair=role==='a'?[q.mirror.id,q.source.id]:[q.client.id,q.mirror.id]
      const h=add(await step('role-prepare',()=>prepareFourRelay({...common,plan:{...plan,peers:Object.values(q),forwardTo:role==='b'?[q.a.id]:[]},
        chargeCircuit:(n,a,b)=>{
          if(!authorized()||!pair.includes(a)||!pair.includes(b)||a===b||!ledger.reserve(n))return false
          emit('circuit-precharge',{circuits:++circuits})
          return true
        }})))
      await h.start()
      emit('listening')
    }else{
      const h=add(await prepareC1Role({...common,role:role==='client'?'borrower':role,dir,
        charge:(direction,id,n)=>{
          if(!authorized()||!ledger.charge(direction,id,n))return false
          if(direction==='fetch')fetch++
          else serve++
          return true
        }}))
      if(role==='source'){
        await h.restore(k=>readFileSync(join(dir,'fixture',k)))
      }else{
        check(!h.ready())
        emit('empty')
        let relay=q.a,target=q.source
        if(role==='client'){
          const r=q.replacement
          const intro=await follow(q.a,{target:r.target,circuitDigest:r.circuitDigest})
          const learned=intro.receipt.read(r.target)
          check(learned&&hash(learned)===r.circuitDigest)
          const addr=multiaddr(learned)
          relay={ip:addr.getComponents()[0].value,port:4401,id:r.relay}
          peer(relay)
          target={id:r.target}
          check(route(relay,target)===learned)
          await intro.follower.stop()
          check(!existsSync(join(dir,'WITHDRAWN')))
          emit('learned-survivor')
          await wait(()=>existsSync(join(dir,'WITHDRAWN')))
          check(readFileSync(join(dir,'WITHDRAWN'),'utf8').trim()===digest)
        }
        const {follower,receipt}=await follow(relay,{target:target.id,circuits:[route(relay,target)]})
        emit('fresh-signed-route')
        const result=await h.pull({...plan,target:{id:target.id},relays:[relay],circuitOnly:true},()=>authorized(),receipt)
        await follower.stop()
        check(result.path==='circuit'&&result.relay===relay.id&&h.ready()&&fetch===10)
        emit('verified',{root,fetch,via:role==='client'?'b':'a'})
      }
      if(role!=='client'){
        const relay=role==='source'?q.a:q.b,reader=role==='source'?q.mirror:q.client
        await h.serve({...plan,readers:[reader.id],relays:[relay]},[{target:me.id,circuits:[route(relay,me)]}])
        emit('serving',{root})
      }
    }
    if(role!=='client')while(authorized())await delay(80)
  } catch (e) {
    first=mark('role-operation',e)
  } finally {
    withdraw()
    clearTimeout(deadline);clearInterval(watch)
    const done=await Promise.allSettled(handles.reverse().map(h=>Promise.resolve().then(()=>h.stop())))
    const cleanup=done.filter(x=>x.status==='rejected').map(x=>x.reason)
    try { ledger.stop() } catch(e) { cleanup.push(e) }
    try { ledger.close() } catch(e) { cleanup.push(e) }
    if(cleanup.length) first=preserve(first, new AggregateError(cleanup))
    else emit('stopped',{circuits,fetch,serve})
  }
  if(first)throw first
}
async function main(){
  process.umask(0o077)
  const [action,dir,digest,...args]=process.argv.slice(2)
  check(process.getuid()>0&&realpathSync(dir)===dir&&args.length===0)
  const info=lstatSync(dir)
  check(info.isDirectory()&&info.uid===process.getuid()&&!(info.mode&0o077))
  if(action==='enroll'&&!digest)return console.log(await enroll(dir))
  if(action==='fixture'&&!digest)return console.log(await generate(join(dir,'fixture')))
  check(['initialize','start'].includes(action)&&/^[a-f0-9]{64}$/.test(digest))
  const path=join(dir,'plan.json')
  check(lstatSync(path).isFile()&&lstatSync(path).size<8192)
  const data=readFileSync(path)
  check(hash(data)===digest&&!existsSync(join(dir,'STOP')))
  const plan=JSON.parse(data)
  check(JSON.stringify(plan)===data.toString())
  await run(dir,plan,digest,action==='initialize')
}
main().catch(error=>{console.error(JSON.stringify(publicFailure(error)));process.exitCode=1})
