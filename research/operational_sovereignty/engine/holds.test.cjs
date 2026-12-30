'use strict';
// Rule projections only. Native replay is required to check actual approval and effect.
const {test}=require('node:test');
const assert=require('node:assert/strict');
require('./rules.js');
const {requirements}=globalThis.OmegaRules;
const counts={governors:5,review:4,cert:4,confirm:4};
const rule=(action,phase,bodies=counts)=>requirements({action,phase,counts:bodies});
test('Hold needs real independent panels before first constitution, even after expiry',()=>{
 for(const phase of ['founding','gap']){
  const r=rule('casehold',phase);
  assert.equal(r.workflow,'W12');
  assert.deepEqual(r.roles,[]);
  assert.deepEqual(r.thresholds,{review:3,cert:3,confirm:3});
  assert.equal(r.capacity,'initial-effect-hold');
  for(const key of ['cert','confirm','review']){
   assert.equal(rule('casehold',phase,{...counts,[key]:0}).code,'NO_ELECTORATE');
  }
 }
});
test('Existing Governor body required after handoff, new holds unavailable under quorum loss',()=>{
 for(const phase of ['first','ordinary']){
  const r=rule('casehold',phase);
  assert.deepEqual(r.thresholds,{review:3,governors:4});
  assert.deepEqual(r.roles,[]);
  assert.equal(r.capacity,'ordinary-effect-hold');
 }
 assert.equal(rule('casehold','lost').code,'NO_AUTHORITY');
});
test('Filing, reasons and appeal remain distinct from protective control and spending',()=>{
 for(const phase of ['founding','gap','first','ordinary','lost']){
  for(const [action,actor] of [['casefile','witness'],['caseassign','witness'],['casestatus','witness'],
                              ['casehearing','hearing'],['caseappeal','appeal']]){
   const r=rule(action,phase);
   assert.equal(r.workflow,'W12');
   assert.deepEqual(r.roles,[actor]);
   assert.deepEqual(r.thresholds,{});
  }
 }
});
const {paymentReasons}=globalThis.OmegaRules;
const clear={held:false,withheld:false,material:[],prior:null};
test('Every combination retains exactly the applicable reasons across all case records',()=>{
 const fields=['withheld','held','material','prior'];
 const codes=['CUSTODY_CONSENT_WITHHELD','EFFECT_UNDER_REVIEW','MATERIAL_DISPUTE','PRIOR_EFFECT_UNCERTAIN'];
 for(let mask=0;mask<16;mask++){
  const rows=fields.map((name,i)=>mask&(1<<i)?{...clear,[name]:[true,true,['amount'],'bridge:1'][i]}:{...clear});
  const expected=codes.filter((_,i)=>mask&(1<<i));
  assert.deepEqual(paymentReasons([...rows,...rows].reverse()),expected);
  for(const action of ['settle','discharge']){
   const output=requirements({action,counts,phase:'ordinary',payer:'treasury',cases:rows});
   assert.equal(output.code,expected.join('+')||'OK');
  }
 }
 assert.deepEqual(paymentReasons([{}]),['UNKNOWN_CASE_STATE']);
 assert.deepEqual(paymentReasons(undefined),['UNKNOWN_CASE_STATE']);
});
test('Payment verification, adjudication and actual custody remain distinct',()=>{
 for(const phase of ['founding','gap','ordinary','lost']){
  assert.deepEqual(rule('casecontest',phase).roles,['operator']);
  assert.deepEqual(rule('casereconcile',phase).roles,['examiner']);
  assert.deepEqual(rule('casenotice',phase).roles,['witness']);
  for(const action of ['casewithhold','caseconsent']){
   assert.equal(rule(action,phase).code,'NO_CUSTODY_ROUTE');
   assert.deepEqual(requirements({action,phase,counts,payer:'security'}).roles,['security']);
  }
 }
 assert.equal(requirements({action:'settle',counts,phase:'lost',preserved:true,
   cases:[{...clear,material:['authority']}]}).code,'MATERIAL_DISPUTE');
 assert.equal(requirements({action:'settle',counts,phase:'lost',preserved:false,cases:[clear]}).code,'NO_AUTHORITY');
});
