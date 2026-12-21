// Offline DOM/worker boundary tests called by exercise.mjs with native fixture output.
import assert from 'node:assert/strict'
import {mount} from './entrance.mjs'
import {operate} from './wallet.mjs'
import {copy} from './journey.mjs'

function container() {
  const elements=[]
  const ownerDocument={
    defaultView:{addEventListener(){}},
    createElement(type) {
      const el={type,ownerDocument,style:{},value:'',append(){},setAttribute(){}}
      elements.push(el)
      return el
    }
  }
  return {ownerDocument, append(){}, elements,
    buttons:()=>elements.filter(el=>el.type==='button'),
    fields:()=>elements.filter(el=>el.type==='text'||el.type==='password')}
}
const origins=['https://first.invalid','https://replacement.invalid']
const map=new Map()
globalThis.isSecureContext=true
globalThis.localStorage={getItem:key=>map.get(key)??null,setItem:(k,v)=>map.set(k,v)}
Object.defineProperty(navigator,'locks',{value:{request:async(_,work)=>work()}})
globalThis.Worker=class {
  terminate(){}
  async postMessage({secret,chain,request}){
    try { this.onmessage({data:{ok:true,result:await operate(secret,chain,request)}}) }
    catch { this.onerror() }
  }
}
for (const lang of ['en','fr']) {
  const root=container()
  mount(root,lang,null,null,null)
  assert([...root.buttons(),...root.fields()].every(e=>e.disabled))
  for (const step of copy[lang].steps) assert(root.elements.some(e=>e.textContent.endsWith('· '+step)))
}
export async function uiFlow({history,floor,request,code,slot}) {
  const lang=request.kind==='grant'?'en':'fr'
  const profile={origins,pins:floor,mode:'certified-history',wallet:'disposable-return-1'}
  let grant=null,wire=null
  const roster=[]
  roster[slot]=request.account
  const hooks={chain:floor.chain,head:floor.head,roster,
    grant:async value=>{assert(!grant);grant=value},
    submit:async value=>{assert(!wire);wire=value;throw Error('lost response')}}
  const root=container()
  mount(root,lang,profile,async origin=>{
    if (origin===origins[0]) throw Error()
    return {...history,origin}
  },async()=>{throw Error()},hooks)
  const [find,,create,unlock,get,review,pay,check]=root.buttons()
  const [secret,to,amount,,latest]=root.fields()
  const enter=()=>{secret.value=Buffer.from(code).toString('hex')}
  await find.onclick()
  assert(!create.disabled)
  enter()
  await unlock.onclick()
  assert(!secret.value)
  if (request.kind==='grant') {
    enter()
    await get.onclick()
    assert.equal(grant.body.payload.account,request.account)
    return grant
  }
  to.value=request.to
  amount.value=String(request.amount)
  await review.onclick()
  assert(!pay.disabled)
  enter()
  await pay.onclick()
  assert(wire && pay.disabled && latest.readOnly && latest.value.length===64)
  await pay.onclick()
  await check.onclick()
  assert(pay.disabled && !secret.value)
  const reopened=container()
  mount(reopened,lang,profile,async origin=>({...history,origin}),async()=>{throw Error()},hooks)
  await reopened.buttons()[0].onclick()
  reopened.fields()[0].value=Buffer.from(code).toString('hex')
  await reopened.buttons()[3].onclick()
  assert(reopened.buttons()[6].disabled && reopened.fields()[4].value===latest.value)
  return {wire,id:latest.value}
}
export async function uiVerify(history,floor,proofs) {
  for (const lang of ['en','fr']) {
    const root=container()
    mount(root,lang,{origins,pins:floor,mode:'certified-history'},async origin=>{
      if (origin===origins[0]) throw Error()
      return {...history,origin}
    },async(_,id)=>proofs.find(p=>p.id===id))
    const [,,,earlier,latest]=root.fields()
    earlier.value=proofs[0].id
    latest.value=proofs[1].id
    await root.buttons().at(-1).onclick()
    assert(root.elements.some(el=>el.textContent.includes(copy[lang].verified+'5') &&
      el.textContent.includes(earlier.value) && el.textContent.includes(latest.value)))
  }
}
