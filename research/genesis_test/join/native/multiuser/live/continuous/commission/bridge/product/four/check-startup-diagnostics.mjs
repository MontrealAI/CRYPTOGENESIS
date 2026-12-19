import assert from 'node:assert/strict'
import { step,preserve,publicFailure } from './startup-diagnostics.mjs'
const cause=Object.assign(Error('sensitive data withheld'),{code:'ECONNREFUSED'})
let failure
try {await step('seed-authentication',async()=>{throw cause})}catch(e){failure=e}
assert.deepEqual(publicFailure(preserve(failure,Error('internal cleanup detail'))),{
 event:'hold',phase:'seed-authentication',reason:'connection-refused',withdrawalUnconfirmed:true})
assert.deepEqual(publicFailure(preserve(undefined,Error('another detail'))),{
 event:'hold',phase:'withdrawal',reason:'cleanup-failed',withdrawalUnconfirmed:true})
assert.equal(JSON.stringify(publicFailure(failure)).includes('sensitive'),false)
console.log('PASS: redacted first seed failure survives cleanup; cleanup-only failure stays separate')
