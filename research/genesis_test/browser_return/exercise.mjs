// Disposable local integration. Generates secrets in memory and releases no recovery material.
import {uiFlow, uiVerify} from "./ui_test.mjs"
import {copy, signOnce, verifyReturn, certifiedState} from './journey.mjs'
import {createRecovery, operate} from './wallet.mjs'
import {createInterface} from 'node:readline'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const pqPath = process.argv[2]
const pin = createHash('sha256').update(readFileSync(pqPath)).digest('hex')
assert.equal(pin,'be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f')
assert(readFileSync(new URL('./local.mjs',import.meta.url),'utf8').includes('sha256-'+Buffer.from(pin,'hex').toString('base64')))
await import(pathToFileURL(pqPath))
assert.deepEqual(copy.en.steps, ['Discover','Watch','Get TEST','Pay','Verify','Introduce'])
assert.equal(copy.fr.steps.length,6)
const journal=new Map()
const store={getItem:k=>journal.get(k)??null,setItem:(k,v)=>journal.set(k,v)}
const locks={request:async (_,work)=>work()}
const codes = [createRecovery(),createRecovery()]
for await (const line of createInterface({input: process.stdin})) {
  const {slot,chain,request} = JSON.parse(line)
  if (request.kind === "grant") request.slot = slot
  if (request.kind === 'check') {
    const {history,proofs,floor} = request
    const origins = ['https://first.invalid','https://replacement.invalid']
    await uiVerify(history,request.anchor,proofs)
    const ids = proofs.map(p => p.id)
    const check = (f,mode,lang='en') => verifyReturn(lang,origins,f,ids,async origin => {
      if (origin === origins[0]) {
        if (mode === 'offline') throw Error('withdrawn')
        return {...history,origin,rows:history.rows.slice(0,-1)}
      }
      return {...history,origin}
    },async (_,id) => proofs.find(p=>p.id===id))
    for (const mode of ['offline','stale']) {
      const lang=mode==='offline'?'en':'fr'
      const result = await check(floor,mode,lang)
      assert.equal(result.messages[1],copy[lang].verified + 5)
      assert.equal(result.introduce,copy[lang].closed)
      assert.equal(result.origin,origins[1])
      assert.deepEqual(result.proofs,proofs)
    }
    await assert.rejects(check({...floor,tip:'wrong'},'offline'))
    proofs[1].settlement='wrong'
    await assert.rejects(check(floor,'offline'))
    console.log('{}')
    continue
  }
  let ui
  if (request.history) {
    const {history,floor}=request
    const account=request.account??request.from
    const to=request.to??null
    request.state=certifiedState(history,floor,account,to)
    assert.throws(()=>certifiedState(history,{...floor,tip:'wrong'},account,to))
    assert.throws(()=>certifiedState(history,floor,account,to,Number.MAX_SAFE_INTEGER))
    ui=await uiFlow({history,floor,request,code:codes[slot],slot})
    delete request.floor
    delete request.history
  }
  const run = (i,r) => operate(codes[i].slice(),chain,r)
  if (request.kind === 'pay') {
    for (const bad of [{fee:8},{nonce:request.nonce+1},{amount:9999},{to:request.from},
                       {state:{...request.state,chain:'wrong'}}]) {
      await assert.rejects(run(slot,{...request,...bad}))
    }
    await assert.rejects(run(1-slot,request))
  }
  if (request.kind === 'grant') {
    await assert.rejects(run(1-slot,request))
    await assert.rejects(run(slot,{...request,slot:1-slot}))
  }
  const ephemeral = codes[slot].slice()
  let result
  if (request.kind==='pay') {
    const options={store,locks,signer:async secret=>{secret.fill(0);return ui}}
    result=await signOnce(ephemeral,chain,request,options)
    assert([...journal.values()].includes(result.id))
    let triedAgain=false
    await assert.rejects(signOnce(codes[slot].slice(),chain,request,{
      ...options,signer:async()=>{triedAgain=true}
    }))
    assert.equal(triedAgain,false)
    const broken={getItem:()=>null,setItem:()=>{throw Error('storage unavailable')}}
    await assert.rejects(signOnce(codes[slot].slice(),chain,request,{
      ...options,store:broken,signer:async()=>{triedAgain=true}
    }))
    assert.equal(triedAgain,false)
  } else if(ui) {result=ui;ephemeral.fill(0)}
  else result=await operate(ephemeral,chain,request)
  assert(ephemeral.every(x=>x===0))
  console.log(JSON.stringify(result))
}
for (const code of codes) code.fill(0)
