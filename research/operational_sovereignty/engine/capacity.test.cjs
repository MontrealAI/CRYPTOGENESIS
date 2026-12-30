'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {capacity,windowReader}=require('./capacity.cjs');
const seats=(...states)=>states.map((state,i)=>({id:'seat-'+i,state,established:true}));
const roster={body:'governors',constituted:true,alternatesExhausted:true};
const mixed=seats('serving','serving','irrevocable-resignation','expired');
test('Unanimity of remaining members does not remove a mixed loss',()=>{
  for(const body of ['reviewers','governors']){
    const assess=(a,b,overrides={})=>capacity({...roster,body,seats:seats('serving','serving',a,b),...overrides});
    assert.equal(assess('serving','serving').code,'THRESHOLD_POSSIBLE');
    assert.equal(assess('unavailable','unavailable').trigger,false);
    assert.deepEqual(assess('irrevocable-resignation','expired'),{body,full:4,threshold:3,
      structural:3,shortfall:0,available:2,qualified:1,trigger:false,authority:false,code:'DEPENDENT_DECISIONS_HELD'});
    assert.equal(assess('irrevocable-resignation','death').trigger,true);
    assert.equal(assess('permanent-incapacity','death',{alternatesExhausted:false}).code,'CHECK_ALTERNATES');
    assert.equal(assess('permanent-incapacity','death',{constituted:false}).trigger,false);
    assert.equal(assess('serving','death',{stricter:4}).threshold,4);
  }
});
test('Reject duplicate roster, unknown state and unproved permanent vacancy',()=>{
  for(const entries of [[...mixed,mixed[0]],seats('voted-no'),[]]){
    assert.equal(capacity({...roster,seats:entries}).code,'INSUFFICIENT_ROSTER_EVIDENCE');
  }
  const list=seats('serving','serving','death','death');
  list[2].established=false;
  assert.equal(capacity({...roster,seats:list}).trigger,false);
});
const plan={before:100,last:103,ruling:120,minimum:2,interval:5,deadline:12,upheld:true};
test('Certified closure is inclusive and recorded without a request',()=>{
  const tick=windowReader(plan);
  for(let h=121;h<=124;h++)assert.equal(tick(h,h-120).code,'OPEN');
  assert.deepEqual(tick(125,5),{height:125,code:'LAST_ELIGIBLE',close:125,authority:false});
  assert.throws(()=>tick(125,5),/NONCONTIGUOUS_HEIGHT/);
  assert.equal(tick(126,0).code,'CLOSED');
  const faster=windowReader({...plan,interval:1});
  assert.equal(faster(121,1).code,'OPEN');
  assert.equal(faster(122,2).code,'OPEN');
  assert.equal(faster(123,3).close,123);
});
test('Distinguish mandatory expiry, absent proof and denial',()=>{
  const expired=windowReader({...plan,deadline:2});
  expired(121,1);expired(122,2);
  assert.equal(expired(123,3).code,'LEGAL_EXPIRY');
  assert.equal(expired(124,2).close,122);
  const unknown=windowReader(plan);
  assert.throws(()=>unknown(122,1),/NONCONTIGUOUS_HEIGHT/);
  assert.equal(unknown(121,null).code,'TIME_UNPROVEN');
  assert.equal(unknown(122,8).code,'TIME_UNPROVEN');
  assert.equal(windowReader({...plan,upheld:false})(121,null).code,'DENIED');
});
test('Strict thresholds, ordinary alternates, exclusions and votes remain distinct',()=>{
  const {counts,illustration}=require('./capacity.cjs');
  const a={full:4,stricter:0,permanent:2,excluded:1,condition:'valid',requested:1};
  assert.deepEqual(counts(a),{threshold:3,structural:2,shortfall:1,available:1});
  assert.equal(illustration(a).availableNow,2);
  assert.equal(illustration({...a,alternates:1}).disposition,'no_trigger');
  assert.equal(illustration({...a,requested:2}).disposition,'wrong_count');
  assert.equal(illustration({...a,returned:1,yes:2}).voteTest,'votes_short');
  const r=illustration({...a,returned:1,yes:3});
  assert.equal(r.voteTest,'votes_met');assert.equal(r.authority,false);assert.equal(r.finality,false);
  assert.equal(illustration({...a,condition:'first_G'}).disposition,'reassess');
  assert.equal(illustration({...a,condition:'combined'}).filled,0);
  assert.equal(illustration({...a,condition:'never'}).disposition,'no_prior_body');
  assert.equal(illustration({...a,condition:'common_loss'}).filled,0);
  assert.equal(illustration({...a,full:7,permanent:4,stricter:6,requested:3}).filled,3);
  for(const bad of [{stricter:5},{excluded:3},{alternates:3},{yes:3},{returned:2},{full:'4'},
                    {condition:'unverified'},{requested:1.2},{alternates:-1},{permanent:Infinity}]){
    assert.equal(illustration({...a,...bad}).code,'INVALID_ROSTER');
  }
});
