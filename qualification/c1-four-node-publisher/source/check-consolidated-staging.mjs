import assert from 'node:assert/strict'
import {access} from 'node:fs/promises'
import {prepareC1Role} from './commission-roles.mjs'
import {prepareFourRelay,prepareFourFollower} from './four-node-links.mjs'
import {isRouteAvailability} from './route-availability.mjs'
const signal=new AbortController().signal
const plan={profile:'private-overlay',digest:'22'.repeat(32),end:Date.now()+10000}
const root={plan,identity:null,signal,authorized:()=>false,charge:()=>false,chargeCircuit:()=>false}
const dir=new URL('./must-remain-uncreated/',import.meta.url).pathname
await assert.rejects(prepareC1Role({...root,role:'mirror',dir}),/approval required/)
await assert.rejects(prepareFourRelay(root),/approval required/)
await assert.rejects(prepareFourFollower(root),/approval required/)
assert.equal(isRouteAvailability({read:()=>'/imitated/route'},plan.digest),false)
await assert.rejects(access(dir),e=>e.code==='ENOENT')
assert.equal(process._getActiveHandles().filter(h=>h.listening===true).length,0)
console.log('PASS: actual B2 imports; role preparations denied, fabricated availability refused, no state or listener')
