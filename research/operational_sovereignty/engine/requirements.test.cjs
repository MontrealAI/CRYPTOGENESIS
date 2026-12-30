'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const A=require('./requirements.cjs');
const payment={account:'operating',recipient:'payee',reference:'invoice',amount:'100',fee:'9'};
function body(name,binding){
  const seats=Array.from({length:4},(_,i)=>({id:name+i,person:'p'+name+i,control:'c'+name+i,eligible:true,yes:i<3,binding}));
  return {complete:true,threshold:3,binding,seats};
}
// Synthetic fixtures only. No proof is generated here.
function sample(kind,phase='ordinary',fields={}) {
  const x={kind,...fields},contextPin='a'.repeat(64);
  const binding=x.binding=A.bindingFor(x,contextPin);
  const s={edition:A.edition,kind,binding,contextPin,phase,height:30,through:40,
    first:['founding','gap'].includes(phase)?null:phase==='first'?30:18,retired:phase==='founding'?null:6,
    roster:{body:'governors',constituted:false,alternatesExhausted:false,seats:[]},
    pureAddition:true,outcomeTargeted:false,vestedOrIndependent:false,
    foundingScopes:['createOffice','firstBook','renewal','amendment'],planFrom:1,planThrough:40,
    planScopes:['sameHolder','repair','accession','nextBook','continuityHold','hold','disposition'],
    successors:{retirement:['a','b'],death:['a','b'],permanentIncapacity:['b','c']},
    examinerForm:'individual',founderInterested:false,relatedBenefit:false,excludedControllers:[],
    start:1,last:30,governorSeats:4,governorThreshold:3,
    losses:[{seat:'g1',cause:'death'},{seat:'g2',cause:'irrevocableResignation'}],
    instruction:{...payment,reserve:false,start:1,end:30},limit:'218',used:'109',reserved:'0',
    initialClasses:['listed'],affectsFounding:false,affectsProtected:false,weakensSafeguards:false,
    measure:'fullUtcDays',noticeDays:14,initialRules:true,published:1,ratificationTime:15*86400,
    activationHeight:kind==='activation'?30:31};
  const r=A.inspect(x,s);
  s.checked=Object.fromEntries(r.required.map(k=>[k,binding]));
  s.bodies=Object.fromEntries(r.bodies.map(k=>[k,body(k,binding)]));
  return {x,s};
}
function read({x,s}){
  const r=A.inspect(x,s);
  assert.equal(r.authority,false);assert.equal(r.finality,false);return r;
}
function hold(pair,reason){
  const r=read(pair);
  assert.equal(r.status,'HOLD');assert.ok(r.reasons.includes(reason),JSON.stringify(r.reasons));return r;
}
const pause={event:'sameHolder'},advance={classId:'listed'};
const cases=[
  ...['founding','gap','ordinary','lost'].flatMap(phase=>[
    ...['strategy','veto','suspend'].map(kind=>[kind,phase,{reference:'scope'},[]]),
    ['addSeat',phase,{reference:'pureAddition'},['review']]
  ]),
  ['createOffice','ordinary',{reference:'office'},['review','governors']],
  ['createOffice','founding',{reference:'office'},['review']],
  ['sameHolder','gap',{reference:'continuity'},['certification','confirmation']],
  ['sameHolder','ordinary',{reference:'continuity'},['governors']],
  ['firstBook','founding',{},[]],['firstBook','first',{},['governors']],
  ['renewal','founding',{},[]],['renewal','ordinary',{},['governors']],
  ['repair','gap',{},['certification','confirmation']],
  ['accession','gap',{event:'death'},['certification','confirmation']],
  ['accession','ordinary',{event:'retirement'},['governors']],
  ['stewardshipDebit','ordinary',payment,['governors']],
  ['hold','gap',{},['review','certification','confirmation']],
  ['hold','ordinary',{},['review','governors']],
  ['continuityHold','gap',pause,['certification','confirmation']],
  ['continuityHold','lost',pause,['certification','confirmation']],
  ['continuityHold','ordinary',pause,['governors']],
  ['disposition','ordinary',{},['governors']],['hearing','lost',{},['hearing']],
  ['appeal','ordinary',{},['appeal']],
  ['ratification','founding',advance,['review','ratifiers']],
  ['ratification','ordinary',advance,['review','ratifiers','governors']],
  ['activation','ordinary',advance,['review','ratifiers','governors']]
];
for(const [kind,phase,fields,groups] of cases)test(kind+' '+phase+' requires all displayed checks',()=>{
  const p=sample(kind,phase,fields),r=read(p);
  assert.equal(r.status,'REVIEW_ONLY',JSON.stringify(r.reasons));assert.deepEqual(r.bodies,groups);
  assert.ok(r.clauses.length&&r.label[0]&&r.label[1]);
  for(const key of r.required){
    p.s.checked[key]='stale';assert.deepEqual(hold(p,'MISSING_CHECKS').missing,[key]);
    p.s.checked[key]=p.x.binding;
  }
});
test('first examination cannot be replaced by invented panel or Governor votes',()=>{
  const p=sample('firstBook','founding');
  p.s.examinerForm='body';hold(p,'MISSING_BODY_examiners');
  p.s.bodies.examiners=body('examiners',p.x.binding);
  p.s.bodies.governors=body('governors',p.x.binding);hold(p,'UNREQUESTED_VOTE');
});
test('renewal cannot be reclassified as gap repair',()=>{
  for(const k of ['firstBook','renewal'])hold(sample(k,'gap'),'OUTSIDE_FOUNDING_SCOPE');
  const p=sample('repair','gap');p.s.planThrough=29;hold(p,'PLAN_OUT_OF_FORCE');
});
test('incoming assent replaces old holder only for applicable events',()=>{
  const p=sample('accession','gap',{event:'death'});
  assert.ok(!read(p).required.includes('activeUndisputedFounder'));
  assert.ok(read(sample('accession','gap',{event:'retirement'})).required.includes('voluntaryRetirement'));
  p.s.planScopes=['accession'];hold(p,'NEXT_BOOK_NOT_ADMITTED');
  p.s.successors.death=['a','a'];hold(p,'INSUFFICIENT_SUCCESSORS_death');
});
test('stewardship requires functioning Governors even with prior plan',()=>{
  for(const phase of ['gap','lost','founding'])
    hold(sample('stewardshipDebit',phase,payment),'FUNCTIONING_GOVERNORS_REQUIRED');
});
test('stewardship counts fees, reservations and instruction expiry',()=>{
  const p=sample('stewardshipDebit','ordinary',payment);
  assert.equal(read(p).exposure.remaining,'0');
  p.s.reserved='1';hold(p,'EXCEEDS_LIMIT');
  p.s.instruction.reserve=true;hold(p,'NON_RESERVE_ONLY');
  p.s.instruction.end=29;hold(p,'STEWARDSHIP_EXPIRED');
  p.x.recipient='other';hold(p,'RECORD_MISMATCH');hold(p,'UNLISTED_OR_CHANGED_PAYMENT');
});
test('a loss pause permits no disposition, ordinary hold or late pause',()=>{
  for(const k of ['disposition','hold'])hold(sample(k,'lost'),'FUNCTIONING_GOVERNORS_REQUIRED');
  const p=sample('continuityHold','lost',pause);
  p.s.last=29;hold(p,'UNTIMELY_PAUSE');
  p.s.losses[0].cause='absence';hold(p,'PERMANENT_VACANCIES_INSUFFICIENT');
  p.s.losses.shift();hold(p,'PERMANENT_VACANCIES_INSUFFICIENT');
});
test('panels must be independent by controller',()=>{
  const p=sample('continuityHold','lost',pause);
  p.s.bodies.confirmation.seats[0].control=p.s.bodies.certification.seats[0].control;
  hold(p,'SHARED_CONTROL');
});
test('hearing and appeal exclude conflicted controllers',()=>{
  for(const k of ['hearing','appeal']){
    const p=sample(k);p.s.excludedControllers=[p.s.bodies[k].seats[0].control];hold(p,'INELIGIBLE_VOTE');
  }
});
test('distinguishes too few votes and too few eligible seats',()=>{
  const p=sample('renewal'),seats=p.s.bodies.governors.seats;
  seats[0].yes=false;hold(p,'SHORTFALL_governors');
  seats[0].eligible=false;seats[3].eligible=false;
  const r=hold(p,'INSUFFICIENT_CAPACITY_governors');
  assert.equal(r.tallies.governors.threshold,3);assert.equal(r.tallies.governors.full,4);
});
test('stricter rules, duplicate seats and stale votes',()=>{
  const p=sample('renewal'),g=p.s.bodies.governors;
  g.threshold=4;hold(p,'SHORTFALL_governors');
  g.threshold=2;hold(p,'UNSUPPORTED_THRESHOLD_governors');
  g.seats[1].id=g.seats[0].id;hold(p,'DUPLICATE_SEAT');
  g.seats[0].binding='old';hold(p,'STALE_VOTE');
});
test('predecessor amendment list defaults to empty and cannot weaken safeguards',()=>{
  for(const key of ['affectsFounding','affectsProtected','weakensSafeguards']){
    const p=sample('ratification','founding',advance);
    p.s[key]=true;hold(p,'PROTECTED_CHANGE');
  }
  const p=sample('ratification','founding',advance);
  delete p.s.initialClasses;hold(p,'UNLISTED_AMENDMENT');
  p.s.relatedBenefit=true;hold(p,'FOUNDER_INTEREST');
  hold(sample('ratification','gap',advance),'OUTSIDE_FOUNDING_SCOPE');
});
test('full UTC days exclude publication day and require more if stricter',()=>{
  const p=sample('ratification','ordinary',advance);
  p.s.ratificationTime--;hold(p,'NOTICE_UNPROVEN');
  p.s.ratificationTime++;p.s.noticeDays=15;hold(p,'NOTICE_UNPROVEN');
  p.s.noticeDays=13;hold(p,'NOTICE_UNPROVEN');
});
test('ratification does not activate and cannot migrate across contexts',()=>{
  const p=sample('activation','ordinary',advance);
  p.s.activationHeight=31;hold(p,'ACTIVATION_BOUNDARY');
  p.s.contextPin='b'.repeat(64);hold(p,'RECORD_MISMATCH');
});
test('contiguous observations preserve one last inclusive height',()=>{
  const z={before:3,last:5,ruling:9,minimum:1,interval:2,deadline:10,upheld:true,observations:[1,2]};
  assert.deepEqual(A.window(z),{code:'LAST_ELIGIBLE',close:11});
  z.observations.push(3);assert.equal(A.window(z).code,'CLOSED');
});
test('malformed inputs remain on hold',()=>{
  hold({x:{kind:'toString'},s:{}},'UNSUPPORTED_ACTION');
  const p=sample('hold');p.s.contextPin=null;hold(p,'MALFORMED_FACTS');
});
test('linked unexamined effects cannot hide in a different action',()=>{
  hold(sample('hold','ordinary',{debit:'1'}),'UNSUPPORTED_TERMS');
  hold(sample('activation','ordinary',{}),'UNSUPPORTED_TERMS');
});
function fallback(basis='advance',fill='1',bodyName='governors'){
  const p=sample('restoreBody','lost',{body:bodyName,fill,basis});
  Object.assign(p.s,{roster:{body:bodyName,constituted:true,alternatesExhausted:true,
    seats:['death','irrevocable-resignation','serving','serving'].map((state,i)=>({id:'s'+i,state,established:true}))},
    holderEvent:'authenticationLoss',revoked:false,contradiction:false,notified:86401,confirmationTime:16*86400});
  const r=read(p);
  p.s.checked=Object.fromEntries(r.required.map(k=>[k,p.x.binding]));
  p.s.bodies=Object.fromEntries(r.bodies.map(k=>[k,body(k,p.x.binding)]));
  return p;
}
test('Two panels, one body and only the needed vacancies',()=>{
  for(const name of ['reviewers','governors']){
    for(const basis of ['advance','current']){
      const p=fallback(basis,'1',name),r=read(p);
      assert.equal(r.status,'REVIEW_ONLY',JSON.stringify(r.reasons));
      assert.deepEqual(r.bodies,['certification','confirmation']);
      for(const check of r.required){
        delete p.s.checked[check];hold(p,'MISSING_CHECKS');p.s.checked[check]=p.x.binding;
      }
      for(const field of ['person','control']){
        const q=structuredClone(p);
        q.s.bodies.confirmation.seats[0][field]=q.s.bodies.certification.seats[0][field];
        hold(q,'SHARED_CONTROL');
      }
      const q=structuredClone(p);
      q.s.bodies.certification.seats[1].yes=false;
      hold(q,'SHORTFALL_certification');
    }
  }
  hold(fallback('advance','2'),'INSUFFICIENT_OR_EXCESS_FILL');
});
test('No transfer on obstruction, nondelivery, mixed loss or withdrawn assent',()=>{
  for(const event of ['unreachable','disagreement','refusal','lawfulRestriction','uncooperative']){
    const p=fallback();p.s.holderEvent=event;hold(p,'CURRENT_ASSENT_REQUIRED');
  }
  for(const state of ['unavailable','expired','serving','vacant']){
    const p=fallback();p.s.roster.seats[0].state=state;hold(p,'NO_EXCEPTIONAL_TRIGGER');
  }
  for(const k of ['revoked','contradiction']){
    const p=fallback();p.s[k]=true;hold(p,'PRIOR_ASSENT_BLOCKED');
  }
  const p=fallback();p.s.confirmationTime--;hold(p,'NOTICE_UNPROVEN');
  const q=fallback();q.s.roster.alternatesExhausted=false;hold(q,'NO_EXCEPTIONAL_TRIGGER');
});
test('Restore seats and the same holder in different acts',()=>{
  hold(sample('sameHolder','lost',{reference:'holder'}),'FUNCTIONING_GOVERNORS_REQUIRED');
  const p=sample('addSeat','lost',{reference:'candidate'});
  p.s.outcomeTargeted=true;hold(p,'STRICTER_PROCEDURE_REQUIRED');
  const q=sample('veto','ordinary',{reference:'effect'});
  q.s.vestedOrIndependent=true;hold(q,'RIGHTS_PRESERVED');
  hold(sample('createOffice','gap',{reference:'office'}),'OUTSIDE_FOUNDING_SCOPE');
});
test('A review body has its own prior constitution and restoration record',()=>{
  const p=fallback('current','1','reviewers');
  Object.assign(p.s,{phase:'gap',first:null,planRule:'9.7',planIndependent:true,
                     prequalified:true,foundingUsed:false,selfApproval:false});
  const r=hold(p,'MISSING_CHECKS');
  assert.deepEqual(r.missing,['separatelyConstitutedReviewBody','exactPreGovernorRestorationBasis']);
  for(const k of r.missing)p.s.checked[k]=p.x.binding;
  assert.equal(read(p).status,'REVIEW_ONLY');
  p.s.roster.constituted=false;
  hold(p,'NO_EXCEPTIONAL_TRIGGER');
  const q=fallback('current');
  Object.assign(q.s,{phase:'gap',first:null});
  hold(q,'NO_EXCEPTIONAL_TRIGGER');
});
test('Reviewers use the same qualified plan with live or retired founding authorization',()=>{
  for(const phase of ['founding','gap'])for(const basis of ['current','advance']){
    const p=fallback(basis,'1','reviewers');
    Object.assign(p.s,{phase,first:null,retired:phase==='gap'?10:null,planRule:'9.7',
      planIndependent:true,prequalified:true,foundingUsed:false,selfApproval:false});
    for(const k of read(p).missing)p.s.checked[k]=p.x.binding;
    const r=read(p);
    assert.equal(r.status,'REVIEW_ONLY');
    assert.deepEqual(r.bodies,['certification','confirmation']);
    assert.ok(r.clauses.includes('9.17'));
    for(const field of ['planRule','planIndependent','prequalified','foundingUsed','selfApproval']){
      const x=structuredClone(p);
      x.s[field]=field==='planRule'?'9.18':!x.s[field];
      hold(x,['foundingUsed','selfApproval'].includes(field)?'NO_SUBSTITUTION':'REVIEWER_PLAN_REQUIRED');
    }
    for(const group of ['governors','review']){
      const x=structuredClone(p);
      x.s.bodies[group]=body(group,x.x.binding);
      hold(x,'UNREQUESTED_VOTE');
    }
    for(const field of ['samePhaseOrRefreshed','existingFinality','independentObjectionRoute','restartPendingVotes']){
      const x=structuredClone(p);delete x.s.checked[field];hold(x,'MISSING_CHECKS');
    }
  }
});
test('The mixed-loss predecessor counterexample is refused in both directions',()=>{
  for(const name of ['reviewers','governors'])for(const state of ['unavailable','recused','expired','suspended']){
    for(const fill of ['1','2']){
      const p=fallback('current',fill,name);
      p.s.roster.seats[2].state=state;
      const r=read(p);
      assert.equal(r.status,fill==='1'?'REVIEW_ONLY':'HOLD');
      if(fill==='2')assert.ok(r.reasons.includes('INSUFFICIENT_OR_EXCESS_FILL'));
      assert.deepEqual(r.restoration,{full:4,threshold:3,structural:2,shortfall:1,availableBefore:1,
        availableIfRepaired:2,votesSupplied:0,dependent:'CAPACITY_SHORT'});
      p.s.roster.stricter=4;
      assert.equal(read(p).status,fill==='2'?'REVIEW_ONLY':'HOLD');
    }
  }
});
test('Unaffected work is separate. A return restores capacity but cannot supply a vote',()=>{
  const p=fallback('advance','1','reviewers');
  p.s.holderEvent='authenticationCompromise';
  assert.equal(read(p).restoration.dependent,'FRESH_VOTES_REQUIRED');
  p.s.roster.seats[2].state='unavailable';
  p.s.roster.seats[3].state='unavailable';
  assert.equal(read(p).restoration.availableIfRepaired,1);
  p.s.roster.seats[3].state='serving';
  assert.equal(read(p).restoration.availableIfRepaired,2);
  p.s.roster.seats[2].state='serving';
  assert.equal(read(p).restoration.votesSupplied,0);
  p.s.roster.seats[0].state='serving';
  hold(p,'NO_EXCEPTIONAL_TRIGGER');
});
