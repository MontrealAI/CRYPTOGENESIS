import assert from 'node:assert/strict'
import fs from 'node:fs'
import vm from 'node:vm'
const read=n=>fs.readFileSync(n,'utf8')
const src=read('review-verify.js')
const old=read('verify.js')
const fixture=src.slice(src.indexOf('const auditedH5='),src.indexOf('const expanded='))
const legacy=old.slice(old.indexOf('function floor(chunks)'),old.indexOf('const expanded=')).replace('function floor','function original')
vm.runInNewContext(legacy+fixture+`
const ids=[...auditedH5.keys()]
const PROFILE={floor:{tip:'block5'}}, key=()=>0, need=assert.ok, C=/^bafkrei[a-z2-7]{52}$/
let saved={height:5,link:ids[0]}
const localStorage={getItem:()=>JSON.stringify(saved)}
const chunks=Array.from({length:5},()=>({link:ids[3]}))
assert.throws(()=>original(chunks))
assert.throws(()=>floor(chunks))
function set(tip,issued){verifiedFloors.set(chunks,Array(5).fill({height:5,tip,issued,link:ids[3]}))}
set('block5',1798232318)
for(const link of ids.slice(0,4)){saved.link=link;floor(chunks)}
assert.equal(ids.length,5)
saved.link=ids[4]
assert.throws(()=>floor(chunks))
set('block5',1798235536);assert.throws(()=>floor(chunks))
set('block5',1798235537);floor(chunks)
assert.throws(()=>original(chunks))
saved.link=ids[0]
set('other',1798232318);assert.throws(()=>floor(chunks))
set('block5',1798222717);assert.throws(()=>floor(chunks))
saved.height=6;assert.throws(()=>floor(chunks))
saved={height:5,link:'bafkrei'+'x'.repeat(52)}
set('block5',1798232318);assert.throws(()=>floor(chunks))
Object.assign(saved,{version:2,tip:'block5',issued:1798232317});floor(chunks)
saved.issued++;assert.throws(()=>floor(chunks))
`,{assert})
const ui=read('review-entrance.mjs')
const buttons=ui.slice(ui.indexOf('let held=true'),ui.indexOf('send.disabled=!draft'))
vm.runInNewContext(`const grant={},code={value:''},identity={account:'fixture'},chain='test',grantHelp={},words={},t=x=>x,validId=x=>x.length===64
let uncertain=false,registered=false,hold=null
const localStorage={getItem:()=>hold}
function refresh(){`+buttons+`}
refresh();assert.ok(grant.disabled)
code.value='a'.repeat(64);refresh();assert.ok(!grant.disabled)
hold='hold';refresh();assert.ok(grant.disabled)
hold=null;registered=true;refresh();assert.ok(grant.disabled)
registered=false;localStorage.getItem=()=>{throw Error()};refresh();assert.ok(grant.disabled)
`,{assert})
console.log('PASS prior failure, five H5 references, changed tip, stale proof, rollback, unknown reference, monotonic renewal, wallet controls')
