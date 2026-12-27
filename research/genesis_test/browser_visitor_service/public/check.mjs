// Isolated UI projection fixture. No signatures, keys, network or chain changes.
import assert from 'node:assert/strict'
import {certifiedState,copy} from './journey.mjs'
import {publicGrantBody} from './wallet.mjs'
import {mount} from './entrance.mjs'
assert.equal(typeof mount,'function')
const chain='a'.repeat(96)+':'+'b'.repeat(96)
const floor={height:5,tip:'h5',chain}
const genesis={native_asset:{symbol:'TEST',decimals:0},native_fees:{transfer:9,registration:14,collector:'fees'}}
const wallets=['a','b','c'].map(c=>'wallet-'+c.repeat(40))
const [first,second,last]=wallets
const grant=(n,amount)=>({kind:'sponsor_account',actor:'sponsor',nonce:n,payload:{account:wallets[n],policy:{},amount,fee:14}})
const bodies=[{kind:'transfer'},{kind:'transfer'},grant(0,100),grant(1,100),{kind:'transfer'},grant(2,25)]
function project(account,height=6){
 const rows=bodies.slice(0,height).map((_,i)=>({validators:[1,2,3,4],certificate:[1,2,3],receipt:{block_hash:'h'+(i+1)}}))
 rows.at(-1).accounts={sponsor:height===5?[9571,2]:[9532,3],[first]:[100,0],[second]:[84,1],
  ...(height===6?{[last]:[25,0]}:{}),other:[height===6?259:245,0]}
 const seals=bodies.slice(0,height).map(body=>JSON.stringify({native_block:{body:{transactions:[{body}]}}}))
 const checkpoints=rows.map((_,i)=>JSON.stringify({statement:{chain_id:chain,height:i+1,block_id:'h'+(i+1),issued_at:1,valid_until:3}}))
 return certifiedState({rows,payload:{profile:JSON.stringify({chain,genesis}),seals,checkpoints}},floor,account,null,2)
}
assert.equal(project(first).owner.balance,100)
assert.equal(project(second).owner.balance,84)
assert.equal(project(last).owner.balance,25)
const head=project(last,5)
const build=s=>publicGrantBody(s,last,{}, {account:last,ttlBlocks:12})
assert.deepEqual(build(head),{...grant(2,25),chain_id:chain,protocol:1,policy_version:1,valid_until:17})
assert.equal(build({...head,sponsorNonce:101,sponsorBalance:5710}).nonce,101)
for(const sponsorNonce of [0,1,102])assert.throws(()=>build({...head,sponsorNonce}))
assert.throws(()=>build({...head,sponsorBalance:9570}))
assert.throws(()=>build(project(last)))
for(const bad of [grant(2,100),grant(1,25),grant(2,26)]){bodies[5]=bad;assert.throws(()=>project(last))}
for(const l of ['en','fr'])assert.match(copy[l].grant,/25.*14/)
console.log('PASS public 25+14, two historical grants, nonce bounds, reserve, EN/FR')
