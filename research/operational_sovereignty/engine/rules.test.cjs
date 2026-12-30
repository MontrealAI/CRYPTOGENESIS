'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
require('./rules.js');
const {quorum,exposure,explain,requirements,workflows,decisionWindow}=globalThis.OmegaRules;
test('A full electorate and an empty body',()=>{
  assert.deepEqual([0,1,2,3,4,5,6,7].map(quorum),[null,1,2,3,3,4,5,5]);
  for(const n of ['4',-1,false,1.5,Infinity])assert.equal(quorum(n),null);
});
test('Recusal never lowers threshold, one vote per seat',()=>{
  let x={phase:'ordinary',seats:4,conflicted:2,yes:2};
  assert.deepEqual(explain('W08',x).codes,['QUORUM_MISSING']);
  assert.ok(explain('W08',{...x,yes:3}).codes.includes('INVALID_ROSTER'));
  assert.equal(explain('W08',{...x,yes:3,conflicted:1}).status,'REVIEW');
});
test('Bilingual explanations must carry identical machine facts across all five states',()=>{
  assert.equal(workflows.length,19);
  assert.equal(new Set(workflows.flatMap(x=>x.trials)).size,20);
  for(const {id} of workflows)for(const phase of ['founding','gap','first','ordinary','lost']){
    const x={phase,seats:4,yes:3,conflicted:0};
    const en=explain(id,x),fr=explain(id,{...x,lang:'fr'});
    for(const key of ['codes','status','clauses','threshold','trials'])assert.deepEqual(en[key],fr[key]);
    assert.notEqual(en.title,fr.title);
    assert.notEqual(en.requirements[0],fr.requirements[0]);
    assert.notEqual(en.authority,fr.authority);
    assert.ok(['REVIEW','HOLD'].includes(en.status));
  }
});
test('Prospective appointments, continuity and operational debits have separate routes',()=>{
  const counts={review:4,governors:4,cert:4,confirm:4,readiness:4};
  const req=(action,phase)=>requirements({action,phase,counts,target:'founder',payer:'treasury'});
  for(const phase of ['gap','lost']){
    assert.equal(req('settle',phase).code,'NO_AUTHORITY');
    assert.equal(req('authorize',phase).code,'NO_AUTHORITY');
  }
  assert.deepEqual(req('restore','gap').thresholds,{review:3,cert:3,confirm:3});
  assert.deepEqual(req('restore','ordinary').thresholds,{review:3,governors:3});
  assert.deepEqual(req('appoint','gap').thresholds,{review:3});
  assert.deepEqual(req('authorize','founding').thresholds,{review:3});
  assert.deepEqual(req('authorize','ordinary').thresholds,{review:3,governors:3});
  assert.equal(req('ratify','founding').code,'PRIOR_RULE_REQUIRED');
  assert.equal(req('extend','ordinary').code,'UNKNOWN_RULE');
});
test('Exact integer amounts, including fees, reservations and all five opening shares',()=>{
  assert.equal([500000000n,200000000n,150000000n,97800000n,52200000n].reduce((a,b)=>a+b)*10n**9n,10n**18n);
  const x={amount:'100',fee:'9',limit:'9007199254741000',used:'9007199254740888',reserved:'3'};
  assert.deepEqual(exposure(x),{code:'OK',total:'109',remaining:'0'});
  assert.equal(exposure({...x,amount:'101'}).code,'EXCEEDS_LIMIT');
  for(const amount of ['0','1.0','-1','01','+2','1e2',null,1])assert.equal(exposure({...x,amount}).code,'INVALID_AMOUNT');
});
test('Contested recovery observes complete evidence at every successor height',()=>{
  const base={before:12,last:17,ruling:20,minimum:3,interval:30,deadline:60,upheld:true};
  const decide=(observations,edits={})=>decisionWindow({...base,observations,...edits});
  assert.equal(decide([]).code,'AWAIT_NEXT_HEIGHT');
  assert.equal(decide([1,2,3,4,5]).code,'OPEN');
  assert.deepEqual(decide([5,10,15,20,24,30]),{code:'LAST_ELIGIBLE',close:26});
  assert.deepEqual(decide([31,32,33,34,35]),{code:'LAST_ELIGIBLE',close:25});
  assert.deepEqual(decide([31,32,33,34,35,36]),{code:'CLOSED',close:25});
  assert.deepEqual(decide([10,25,61]),{code:'LEGAL_EXPIRY',close:22});
  assert.equal(decide([5,null,22]).code,'TIME_UNPROVEN');
  assert.equal(decide([4,3,45]).code,'TIME_UNPROVEN');
  assert.equal(decide([10,50],{upheld:false}).code,'DENIED');
  assert.equal(decide([1,2,3],{minimum:0}).code,'INVALID_WINDOW');
});
test('The final qualified appointment has evidence of readiness and no additional Founder decision',()=>{
  const counts={review:4,governors:3};
  const final=requirements({action:'appoint',phase:'gap',opens:true,counts});
  assert.deepEqual(final.roles,['founder','incoming','operator','witness']);
  assert.deepEqual(final.thresholds,{review:3});
  assert.equal(final.capacity,'appointment+automatic-handoff');
  assert.equal(requirements({action:'constitute',phase:'gap',counts}).code,'UNKNOWN_RULE');
});
test('Mirrored notice receipt depends on the governing predecessor',()=>{
  const at=mirrored=>requirements({action:'publish',phase:'ordinary',counts:{},mirrored});
  assert.ok(!at(false).roles.includes('examiner'));
  assert.ok(at(true).roles.includes('examiner'));
});
test('Loss never supplies a missing vote. Only an expressly preserved prior effect is reviewable',()=>{
  const f={phase:'lost',counts:{governors:4,review:4},payer:'treasury',preserved:true};
  assert.equal(requirements({...f,action:'settle'}).capacity,'prior-independent-execution');
  for(const action of ['earn','discharge','mandate','reissue','authorize','reuse'])
    assert.equal(requirements({...f,action}).code,'NO_AUTHORITY');
  for(const phase of ['gap','lost']){
    assert.equal(requirements({...f,action:'settle',phase,preserved:false}).code,'NO_AUTHORITY');
    assert.equal(explain('W06',{phase,prior:true}).status,'HOLD');
  }
  assert.equal(explain('W06',{phase:'lost',prior:true,preserved:true}).status,'REVIEW');
});
test('Prior strategic assent is distinct from institutional, reviewer and custody approval',()=>{
  const f={phase:'ordinary',action:'reuse',counts:{governors:5,review:4},payer:'treasury'};
  assert.equal(requirements(f).code,'NO_MATCHING_ASSENT');
  const x=requirements({...f,reused:true});
  assert.deepEqual(x.roles,['operator','provider','treasury']);
  assert.deepEqual(x.thresholds,{review:3,governors:4});
  assert.ok(requirements({...f,reused:true,action:'reissue'}).roles.includes('founder'));
});
test('Reviewer capacity is assessed independently before Governor constitution',()=>{
  for(const phase of ['founding','gap']){
    for(const lang of ['en','fr']){
      assert.equal(explain('W11',{phase,lang,body:'reviewers'}).status,'REVIEW');
      assert.deepEqual(explain('W11',{phase,lang,body:'reviewers',seats:4,yes:3}).codes,['UNREQUESTED_VOTE']);
      assert.deepEqual(explain('W11',{phase,lang,body:'governors'}).codes,['WRONG_PHASE']);
    }
    for(const suffix of ['plan','queue','notice','challenge','judgment','appeal','install','restart','revoke']){
      const r=requirements({action:'review'+suffix,phase});
      assert.equal(r.workflow,'W11');assert.equal(r.capacity,'separate-review-plan');
      assert.deepEqual(r.roles,[]);assert.deepEqual(r.thresholds,{});
    }
  }
  const {confirmationDay}=globalThis.OmegaRules;
  assert.equal(confirmationDay(1,3*86400+8),18);
  assert.equal(confirmationDay(3*86400+8,1),18);
  assert.equal(confirmationDay(1,null),null);
});
test('Partial settlement distinguishes fee-only and total excess',()=>{
  const part=(amount,fee)=>globalThis.OmegaRules.installment({amount,fee,principal:'60',feeRoom:'5'});
  assert.deepEqual(part('59','6').reasons,['FEE_EXCEEDED']);
  assert.deepEqual(part('60','6').reasons,['FEE_EXCEEDED','GROSS_EXCEEDED']);
  assert.deepEqual(part('61','4').reasons,['PRINCIPAL_EXCEEDED']);
  assert.deepEqual(part('60','5'),{reasons:[],authority:false});
  assert.deepEqual(part('00','5').reasons,['INVALID_AMOUNT']);
});
