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
