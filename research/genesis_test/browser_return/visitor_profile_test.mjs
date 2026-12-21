// Use the authenticated #295 candidate/web/pq.js. No network, vault, or live profile.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createRecovery, operate} from './wallet.mjs';
import {mount} from './entrance.mjs';

const pqPath=process.argv[2];
assert(pqPath, 'Usage: node visitor_profile_test.mjs /path/to/authenticated/pq.js');
assert.equal(createHash('sha256').update(readFileSync(pqPath)).digest('hex'),
  'be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f');
await import(pathToFileURL(pqPath));
const chain='a'.repeat(96)+':'+ 'b'.repeat(96);
const code=createRecovery(), id=await operate(code.slice(),chain,{kind:'identify'});
const state={chain,height:112,sponsorNonce:7,sponsorBalance:114,owner:null};
const req={kind:'visitor_grant',state,account:id.account,ttlBlocks:24};
const {body,proof}=await operate(code.slice(),chain,req);
assert.deepEqual([body.kind,body.actor,body.nonce,body.valid_until,body.payload.account,body.payload.amount,body.payload.fee],['sponsor_account','sponsor',7,136,id.account,100,14]);
assert.deepEqual(body.payload.policy,id.policy);
assert.deepEqual(Object.keys(proof).sort(),['ml-dsa-65','slh-dsa-sha2-128f']);
for (const a of [{account:'wallet-'+'0'.repeat(40)}, {state:{...state, sponsorBalance:113}},{state:{...state,owner:{}}},{state:{...state,sponsorNonce:-1}},{ttlBlocks:0},{ttlBlocks:Number.MAX_SAFE_INTEGER}]) await assert.rejects(operate(code.slice(),chain,{...req,...a}));
const old={...req,kind:'grant',slot:0,state:{...state,height:1,sponsorNonce:0,sponsorBalance:9799}};
const oldResult=await operate(code.slice(),chain,old);
assert.equal(oldResult.body.valid_until,100);
function root(){const es=[];const doc={defaultView:{addEventListener(){}},createElement(type){const e={type,ownerDocument:doc,append(){},setAttribute(){},style:{},value:''};es.push(e);return e;}};return {ownerDocument:doc,append(){},es}}
globalThis.isSecureContext=true;
const pins={chain,height:2,head:'header',tip:'retained-2'};
const p={mode:'certified-history',pins,origins:['https://primary.invalid','https://replacement.invalid'],wallet:'visitor-disposable-1',funding:{ttlBlocks:24}};
const proofFn=async()=>{};
for(const lang of ['en','fr']) {
  const a=root(); mount(a,lang,null,null,null); assert(a.es.filter(x=>x.type==='button').every(x=>x.disabled));
  const b=root(); const hooks={chain,head:'header',funding:{ttlBlocks:24},grant:proofFn,submit:proofFn};
  const read=async origin=>({origin,payload:{profile:JSON.stringify({chain})},rows:[{receipt:{block_hash:'old-1'}},{receipt:{block_hash:'retained-2'}}]});
  mount(b,lang,p,read,proofFn,hooks);
  const discover=b.es.filter(x=>x.type==='button')[0];
  const creation=b.es.filter(x=>x.type==='button')[2];
  assert(!discover.disabled && creation.disabled); await discover.onclick(); assert(!creation.disabled);
  const c=root();mount(c,lang,p,read,proofFn,{...hooks,funding:{ttlBlocks:23}});
  await c.es.filter(x=>x.type==='button')[0].onclick();assert(c.es.filter(x=>x.type==='button')[2].disabled);
}
code.fill(0);
console.log('PASS: real #295 provider produced fresh-wallet native possession proofs at non-fixture height and nonce; six refusals; fixed two-slot fixture preserved; EN/FR staged profile and floor guards checked in simulated DOM.');
