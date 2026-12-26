// Run with the generated review entrance. Only synthetic state and mocked capabilities.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'

if (process.argv.length !== 3) throw Error('usage: node check_entrance.mjs review-entrance.mjs')
const source = readFileSync(process.argv[2], 'utf8')
assert.equal(source.match(/^import /gm)?.length, 2)
const moduleBody = source.replace(/^import .*$/gm, '').replace('export function mount', 'function mount')
const cases = [
  'held', 'storage', 'blank', 'wrong', 'lost', 'funded', 'hiddenOpen', 'hiddenRead',
  'hiddenLock', 'hiddenProof', 'staleProof', 'hiddenReply', 'hiddenPay', 'sent'
]

async function exercise(lang, mode) {
  const ui = [], events = {}, storage = new Map()
  const createElement = tag => {
    const node = {tag, style:{}, value:'', textContent:'', append(){}, setAttribute(k,v){this[k]=v}}
    ui.push(node)
    return node
  }
  const root = {ownerDocument:{createElement, defaultView:{addEventListener:(k,v)=>{events[k]=v}}},append(){}}
  const origin='https://test.invalid', chain='fixture'
  const id={account:'wallet-'+'0'.repeat(40),policy:{version:1,keys:{a:1,b:1},threshold:2}}
  const key='test-grant-v1:'+chain+':'+id.account
  const funded=['funded','hiddenPay','sent'].includes(mode)
  if (mode==='held') storage.set(key,'hold')
  let grants=0, submits=0, stale=false, reads=0, grantProofs=0, signatures=0
  const words={steps:Array(6).fill('step'),grant:'REQUEST',review:'REVIEW',pending:'PENDING',waiting:'WAIT',closed:'CLOSED'}
  const context={
    URL, location:{origin},isSecureContext:true,copy:{en:words,fr:words},
    navigator:{locks:{request:async(k,fn)=>{
      if (mode==='hiddenLock') events.pagehide()
      return await fn()
    }}},
    localStorage:{
      getItem:k=>{if(mode==='storage') throw Error('unavailable');return storage.get(k)??null},
      setItem:(k,v)=>storage.set(k,v)
    },
    certifiedState:()=>{
      if(stale) throw Error('expired')
      return {owner:funded?{...id,balance:25,nonce:0}:null,sponsorNonce:2}
    },
    inWorker:async(secret,network,req)=>{
      if(req.kind==='identify'){
        if(mode==='hiddenOpen') events.pagehide()
        return secret[0]===171?id:{account:'other'}
      }
      if(req.kind==='pay'){
        signatures++
        if(mode==='hiddenPay') events.pagehide()
        return {id:'d'.repeat(64),wire:'synthetic'}
      }
      grantProofs++
      if(mode==='hiddenProof') events.pagehide()
      if(mode==='staleProof') stale=true
      return {kind:'synthetic'}
    },
    signOnce:async(secret,network,req,options)=>options.signer(secret,network,req)
  }
  vm.runInNewContext(moduleBody,context)
  context.mount(root,lang,{
    wallet:'community-00001-public-h5-v1',mode:'certified-history',readMode:'public-single-test',
    origins:[origin],pins:{height:5,tip:'b5',chain,head:'h'},funding:{ttlBlocks:12}
  },async()=>{
    reads++
    if (mode==='hiddenRead' && reads===2) events.pagehide()
    return {origin,payload:{profile:JSON.stringify({chain})},rows:Array(5).fill({receipt:{block_hash:'b5'}})}
  },async()=>{},{
    chain,head:'h',funding:{ttlBlocks:12},
    grant:async()=>{
      grants++
      if(mode==='hiddenReply'){events.pagehide();return}
      throw Error('lost reply')
    },
    submit:async()=>{submits++}
  })
  const [find,,,unlock,grant,prepare,send]=ui.filter(n=>n.tag==='button')
  const [code,to,amount]=ui.filter(n=>n.tag==='input')
  const note=ui.find(n=>n.role==='status')
  const enter=(byte='ab')=>{code.value=byte.repeat(32);code.oninput()}
  await find.onclick()
  enter()
  await unlock.onclick()
  assert.equal(code.value,'')
  if(mode!=='blank') enter(mode==='wrong'?'cd':'ab')
  if(['held','storage'].includes(mode)){
    assert.equal(note.textContent,lang==='en'?'Refresh certified blocks. Do not request again.':
      'Actualisez les blocs certifiés. Ne refaites pas la demande.')
  }
  if(['held','storage','blank','funded','hiddenOpen'].includes(mode)) assert.ok(grant.disabled)
  await grant.onclick()
  if(mode==='lost'){
    enter()
    assert.ok(grant.disabled)
    await grant.onclick()
  }
  if(mode==='sent'||mode==='hiddenPay'){
    to.value='wallet-'+'1'.repeat(40)
    amount.value='7'
    await prepare.onclick()
    enter()
    await send.onclick()
  }
  if(mode.startsWith('hidden')){
    assert.ok(!ui.some(n=>String(n.textContent).includes(id.account)))
    assert.equal(note.textContent,'WAIT')
  }
  if(mode==='hiddenReply') assert.equal(reads,2)
  assert.equal(signatures,['sent','hiddenPay'].includes(mode)?1:0)
  assert.equal(submits,mode==='sent'?1:0)
  assert.equal(grants,['lost','hiddenReply'].includes(mode)?1:0)
  assert.equal(grantProofs,['lost','hiddenReply','hiddenProof','staleProof'].includes(mode)?1:0)
  assert.equal(storage.get(key),mode==='held'||grantProofs?'hold':undefined)
}

for(const lang of ['en','fr']){
  for(const mode of cases){
    try {await exercise(lang,mode)}
    catch(error){throw Error(lang+' '+mode,{cause:error})}
  }
}
console.log('PASS '+(2*cases.length)+' isolated EN/FR UI handler cases')
