// Run with the generated review entrance. Only synthetic state and mocked capabilities.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'

if (process.argv.length !== 3) throw Error('usage: node check_entrance.mjs review-entrance.mjs')
const source = readFileSync(process.argv[2], 'utf8')
assert.equal(source.match(/^import /gm)?.length, 2)
const moduleBody = source.replace(/^import .*$/gm, '').replace('export function mount', 'function mount')
const noGrant=['unrelatedBalance','historical100']
const badReceipts=['malformedId','missingId','malformedDigest','missingDigest',
  'wrongChain','wrongPolicy','duplicateGrant','shortCertificate']
const cases = [
  'held', 'storage', 'blank', 'wrong', 'lost', 'funded', 'hiddenOpen', 'hiddenRead',
  'hiddenLock', 'hiddenProof', 'staleProof', 'hiddenReply', 'hiddenPay', 'sent',
  'proofError', 'tabHold', 'writeFail', 'writeUncertain', 'readFail', 'readMismatch',
  'reauth', 'lostReload', 'unknownHold', 'fundedHeld', ...noGrant, ...badReceipts
]

async function exercise(lang, mode) {
  const ui = [], events = {}, storage = new Map()
  const createElement = tag => {
    const node = {tag, style:{}, value:'', textContent:'', append(){}, setAttribute(k,v){this[k]=v}}
    ui.push(node)
    return node
  }
  const root = {ownerDocument:{createElement, defaultView:{addEventListener:(k,v)=>{events[k]=v}}},append(){}}
  const origin='https://test.invalid', chain='f'.repeat(96)+':'+'e'.repeat(96)
  const id={account:'wallet-'+'0'.repeat(40),policy:{version:1,keys:{'ml-dsa-65':'a','slh-dsa-sha2-128f':'b'},threshold:2}}
  const key='test-grant-v1:'+chain+':'+id.account
  const funded=['funded','fundedHeld','hiddenPay','sent',...noGrant,...badReceipts].includes(mode)
  const grantId='a'.repeat(64), settlement='b'.repeat(64), tip='c'.repeat(64)
  const recipient='wallet-'+'1'.repeat(40)
  const body={protocol:1,chain_id:chain,policy_version:1,kind:'sponsor_account',actor:'sponsor',
    nonce:2,valid_until:17,payload:{...id,amount:25,fee:14}}
  const rows=Array.from({length:funded?6:5},(_,i)=>({
    receipt:{height:i+1,block_hash:i===5?tip:String(i+1).repeat(64)},
    ids:[i===5?grantId:String(i+1).repeat(64)],settlements:[i===5?settlement:'f'.repeat(64)],
    validators:['v1','v2','v3','v4'],certificate:['v1','v2','v3'],fees:i===5?14:9
  }))
  rows.at(-1).accounts={sponsor:funded?[9532,3]:[9571,2],fees:[funded?69:55,0],
    [recipient]:[107,0],other:[267,0],...(funded?{[id.account]:[25,0]}:{})}
  // Hold the owner projection constant and perturb only the evidence displayed by the UI.
  // A balance of 25 can also follow an unrelated payment or a legacy 100 TEST registration.
  const transactions=rows.map((_,i)=>i===5?[{body}]:[])
  if(mode==='unrelatedBalance') body.payload.account=recipient
  if(mode==='historical100'){
    transactions[2]=transactions[5]
    transactions[5]=[]
    body.nonce=0
    body.payload.amount=100
  }
  if(mode==='malformedId') rows[5].ids[0]='g'.repeat(64)
  if(mode==='missingId') rows[5].ids=[]
  if(mode==='malformedDigest') rows[5].settlements[0]=settlement.slice(1)
  if(mode==='missingDigest') rows[5].settlements=[]
  if(mode==='wrongChain') body.chain_id='0'+chain.slice(1)
  if(mode==='wrongPolicy') body.payload.policy={...id.policy,keys:{...id.policy.keys,'ml-dsa-65':'different'}}
  if(mode==='duplicateGrant'){
    transactions[5].push({body:{...body,nonce:3}})
    rows[5].ids.push('d'.repeat(64))
    rows[5].settlements.push('e'.repeat(64))
  }
  if(mode==='shortCertificate') rows[5].certificate.pop()
  const seals=transactions.map(txs=>JSON.stringify({native_block:{body:{transactions:txs}}}))
  const history={origin,payload:{profile:JSON.stringify({chain}),seals},rows}
  if(mode==='held' || mode==='fundedHeld') storage.set(key,'hold')
  if(mode==='unknownHold') storage.set(key,'unresolved')
  const writes=[],dispatches=[]
  let proofReady=false, certifiedAfterProof=false, confirmed=false
  let grants=0, submits=0, stale=false, reads=0, grantProofs=0, signatures=0
  const words={steps:Array(6).fill('step'),grant:'REQUEST',review:'REVIEW',pending:'PENDING',waiting:'WAIT',closed:'CLOSED'}
  const context={
    URL, location:{origin},isSecureContext:true,copy:{en:words,fr:words},
    navigator:{locks:{request:async(k,fn)=>{
      if (mode==='hiddenLock') events.pagehide()
      return await fn()
    }}},
    localStorage:{
      getItem:k=>{
        if(mode==='storage') throw Error('unavailable')
        if(k===key && writes.length){
          if(mode==='readFail') throw Error('readback failed')
          confirmed=storage.get(k)==='hold'
        }
        return storage.get(k)??null
      },
      setItem:(k,v)=>{
        writes.push({k,v,ready:proofReady && certifiedAfterProof})
        if(mode==='writeFail') throw Error('quota')
        storage.set(k,mode==='readMismatch'?'unresolved':v)
        if(mode==='writeUncertain') throw Error('uncertain write')
      }
    },
    certifiedState:()=>{
      if(stale) throw Error('expired')
      if(proofReady) certifiedAfterProof=true
      return {chain,height:rows.length,owner:funded?{...id,balance:25,nonce:0}:null,
        sponsorNonce:funded?3:2,sponsorBalance:funded?9532:9571}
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
      if(mode==='proofError') throw Error('proof unavailable')
      if(mode==='tabHold') storage.set(key,'hold')
      proofReady=true
      return {body,proof:{}}
    },
    signOnce:async(secret,network,req,options)=>options.signer(secret,network,req)
  }
  vm.runInNewContext(moduleBody,context)
  const mount=()=>context.mount(root,lang,{
    wallet:'community-00001-public-h5-v1',mode:'certified-history',readMode:'public-single-test',
    origins:[origin],pins:{height:5,tip:rows[4].receipt.block_hash,chain,head:'h'},funding:{ttlBlocks:12}
  },async()=>{
    reads++
    if (mode==='hiddenRead' && reads===2) events.pagehide()
    return history
  },async()=>{},{
    chain,head:'h',funding:{ttlBlocks:12},
    grant:async()=>{
      grants++
      dispatches.push(confirmed && storage.get(key)==='hold')
      if(mode==='hiddenReply'){events.pagehide();return}
      throw Error('lost reply')
    },
    submit:async()=>{submits++}
  })
  mount()
  const [find,,,unlock,grant,prepare,send]=ui.filter(n=>n.tag==='button')
  const [code,to,amount]=ui.filter(n=>n.tag==='input')
  const note=ui.find(n=>n.role==='status')
  const enter=(byte='ab')=>{code.value=byte.repeat(32);code.oninput()}
  await find.onclick()
  enter()
  await unlock.onclick()
  assert.equal(code.value,'')
  if(mode!=='blank') enter(['wrong','reauth'].includes(mode)?'cd':'ab')
  if(['held','storage','unknownHold'].includes(mode)){
    assert.equal(note.textContent,lang==='en'?'Refresh certified blocks. Do not request again.':
      'Actualisez les blocs certifiés. Ne refaites pas la demande.')
  }
  if(['held','storage','unknownHold','blank','hiddenOpen'].includes(mode) || funded) assert.ok(grant.disabled)
  await grant.onclick()
  if(mode==='reauth'){
    assert.equal(grantProofs,0)
    assert.equal(storage.size,0)
    assert.equal(code.value,'')
    enter()
    assert.ok(!grant.disabled)
    await grant.onclick()
  }
  if(mode==='lostReload'){
    assert.equal(grants,1)
    events.pagehide()
    ui.length=0
    mount()
    const [again,,,open,request]=ui.filter(n=>n.tag==='button')
    const fresh=ui.find(n=>n.tag==='input')
    await again.onclick()
    fresh.value='ab'.repeat(32)
    fresh.oninput()
    await open.onclick()
    assert.ok(ui.some(n=>String(n.textContent).includes(id.account)))
    fresh.value='ab'.repeat(32)
    fresh.oninput()
    assert.ok(request.disabled)
    await request.onclick()
  }
  if(['lost','tabHold','writeUncertain','readFail','readMismatch'].includes(mode)){
    enter()
    assert.ok(grant.disabled)
    await grant.onclick()
  }
  if(mode==='sent'||mode==='hiddenPay'){
    to.value=recipient
    amount.value='7'
    await prepare.onclick()
    enter()
    await send.onclick()
  }
  if(mode.startsWith('hidden')){
    assert.ok(!ui.some(n=>[id.account,grantId,settlement].some(v=>String(n.textContent).includes(v))))
    assert.equal(note.textContent,'WAIT')
  }
  if(mode==='hiddenReply') assert.equal(reads,2)
  assert.equal(signatures,['sent','hiddenPay'].includes(mode)?1:0)
  assert.equal(submits,mode==='sent'?1:0)
  const dispatched=['lost','hiddenReply','lostReload','reauth'].includes(mode)
  const wrote=dispatched || ['writeUncertain','readFail','readMismatch'].includes(mode)
  const attempted=wrote || mode==='writeFail'
  const proved=attempted || ['hiddenProof','staleProof','proofError','tabHold'].includes(mode)
  assert.equal(grants,Number(dispatched))
  assert.deepEqual(dispatches,dispatched?[true]:[])
  assert.equal(grantProofs,Number(proved))
  assert.deepEqual(writes,attempted?[{k:key,v:'hold',ready:true}]:[])
  const held=wrote || ['held','tabHold','unknownHold','fundedHeld'].includes(mode)
  const marker=['unknownHold','readMismatch'].includes(mode)?'unresolved':'hold'
  assert.deepEqual([...storage],held?[[key,marker]]:[])
  const registration=ui.find(n=>n['data-proof']==='registration')
  if(noGrant.includes(mode) || badReceipts.includes(mode)){
    assert.equal(registration.textContent,'')
    const balance=id.account+' · 25 TEST'
    assert.equal(ui.some(n=>n.textContent===balance),noGrant.includes(mode))
    assert.equal(note.textContent==='REVIEW',noGrant.includes(mode))
  }
  if(mode==='funded' || mode==='fundedHeld'){
    const text=ui.map(n=>n.textContent).join(' ')
    assert.ok(text.includes(grantId) && text.includes(settlement) && text.includes('25 TEST'))
    assert.equal(registration.textContent,lang==='en'?
      'Verified grant · 25 TEST · block 6 · Transaction ID '+grantId+' · Settlement digest '+settlement:
      'Versement vérifié · 25 TEST · bloc 6 · Identifiant de transaction '+grantId+' · Empreinte du règlement '+settlement)
  }
}

for(const lang of ['en','fr']){
  for(const mode of cases){
    try {await exercise(lang,mode)}
    catch(error){throw Error(lang+' '+mode,{cause:error})}
  }
}
console.log('PASS '+(2*cases.length)+' isolated EN/FR UI handler cases')
