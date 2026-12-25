// Run locally with Node. Exercise only the visitor handlers with synthetic inputs and no network.
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import assert from 'node:assert/strict'
const source=readFileSync(new URL('./entrance.mjs',import.meta.url),'utf8')
function part(start,end) {
  const a=source.indexOf(start), b=source.indexOf(end,a)
  assert.ok(a>=0 && b>a)
  return source.slice(a,b)
}
const fixture=`
const profile={pins:{}}
const guided=false,publicVisitor=true,visitor=true,armed=true,uncertain=false,chain='mock',get={},pageEpoch=0,ttlBlocks=2,identity={account:'alice'},code={value:'ab'.repeat(32)},backup={textContent:''},grantHelp={},words={},requireThat=assert.ok,t=(x,y)=>x,button=(x,y,z)=>z,read=async()=>({}),certifiedState=()=>({}),samePolicy=()=>true,inWorker=async secret=>secret[0]===171?identity:{account:'other'},ended=()=>false,navigator={locks:{request:(k,cb)=>cb()}}
let holds=0,sends=0,funded=false
const localStorage={getItem:()=>holds?'hold':null,setItem:()=>holds++},bindings={grant:async()=>{sends++;throw Error('lost reply')}}

`
const handlers=[
  source.match(/const validId = .*/)[0],
  part('function take()', '  // The private coordinator'),
  part('function grantHeld()', '  const payHelp='),
  'function buttons(){',part('    const held=grantHeld()', '    if (guided && uncertain && activeId'),'}'
].join('\n')
const checks=`
take()
assert.equal(code.value,'')
await assert.rejects(grant)
assert.equal(sends,0)
assert.equal(holds,0)
buttons()
assert.ok(grant.disabled)
code.value='cd'.repeat(32)
await assert.rejects(grant)
assert.equal(sends,0)
code.value='ab'.repeat(32)
buttons()
assert.ok(!grant.disabled)
await assert.rejects(grant,/lost reply/)
assert.equal(sends,1)
code.value='ab'.repeat(32)
buttons()
assert.ok(grant.disabled)
await assert.rejects(grant)
assert.equal(sends,1)
holds=0
funded=true
buttons()
assert.ok(grant.disabled)
funded=false
localStorage.getItem=()=>{throw Error()}
buttons()
assert.ok(grant.disabled)

`
await runInNewContext('(async()=>{\n'+fixture+handlers+'\n'+checks+'\n})()', {assert})
console.log('PASS public grant re-entry and lost-response hold')
