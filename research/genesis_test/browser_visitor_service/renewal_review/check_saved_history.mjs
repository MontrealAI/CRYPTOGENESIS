// Exercise the exact saved-floor functions with rows verified in Python.
// No WebAssembly or browser credit. The backing store is an isolated test file.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync,existsSync} from 'node:fs'
import vm from 'node:vm'

const {source,view,previous,record,mode}=JSON.parse(readFileSync(0,'utf8'))
const store='reader-floor.json'
const saved=existsSync(store)?readFileSync(store,'utf8'):null
const context=vm.createContext({
  saved, parts:view,
  need:assert.ok, PROFILE:{floor:record},
  C:/^bafkrei[a-z2-7]{52}$/,key:()=>store,localStorage:{getItem:()=>saved}
})
const a=source.indexOf('const auditedH5=')
const b=source.indexOf('const expanded=',a)
const c=source.indexOf('need(rows.at(-1).receipt.block_hash===latest.tip)')
const d=source.indexOf('return rows',c)
assert.ok(a>0 && b>a && c>b && d>c)
vm.runInContext(source.slice(a,b)+`
function read({rows,payload,chunks,latest}){
  ${source.slice(c,d)}
  return saveFloor(chunks,chunks.at(-1).link)
}
`,context)
const read=history=>context.read(structuredClone(history))
if(mode==='start') assert.equal(saved,null)
else {
  const floor=JSON.parse(saved)
  assert.equal(floor.link,previous)
  if(mode==='reload') assert.equal(read(view),saved)
}
const bytes=read(view)
const current=JSON.parse(bytes)
assert.equal(current.version,2)
assert.equal(current.height,view.chunks.length)
assert.equal(current.tip,view.latest.tip)
assert.equal(current.link,view.chunks.at(-1).link)
assert.equal(current.issued,JSON.parse(view.payload.checkpoints.at(-1)).statement.issued_at)
if(mode==='renew'){
  assert.ok(current.issued>JSON.parse(saved).issued)
  assert.notEqual(current.link,previous)
  assert.equal(current.tip,JSON.parse(saved).tip)
}
if(mode==='reload') {
  assert.throws(()=>read(view.rollback))
  assert.equal(readFileSync(store,'utf8'),bytes)
} else {
  writeFileSync(store,bytes,{mode:0o600})
}
