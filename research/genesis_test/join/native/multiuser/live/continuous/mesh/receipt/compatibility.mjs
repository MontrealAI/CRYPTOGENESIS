// An approval of the previous Beacon participant cannot authorize these new bytes.
import assert from 'node:assert/strict'
import { join } from 'node:path'
import { participant } from '../../commission/distribution/verify.mjs'
const [base, next] = process.argv.slice(2)
const check = (inventory, app) =>
  participant('beacon1', join(inventory,'FRONTS.json'), join(app,'web'))
assert.equal(check(base,base), 30)
assert.throws(() => check(base,next), /Browser bytes mismatch/)
assert.throws(() => check(next,next), /Browser inventory mismatch/)
console.log('Beacon1 base 30 assets matched. Changed app and changed manifest both refused.')
