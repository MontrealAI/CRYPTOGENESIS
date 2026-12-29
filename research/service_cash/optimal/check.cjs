'use strict';
// Run at repository root. No remote requests or package dependencies.
const assert=require('node:assert/strict');
const {inputs,I,sum,optimize,audit}=require('./optimize.cjs');
const {receipt,obligations,gaps,run}=require('./study.cjs');
const root=process.cwd(), {E}=inputs(root), args=process.argv.slice(2);
const n=receipt(args), m=E.market(470598196,0,E.defaults)[0], q=E.choose(m,'adaptive',1060);
const x=optimize(m,q,150), y=optimize(m,q,153,0,100);
assert.deepEqual(x.b.T,[252,254,254,252]);
assert.deepEqual(x.pay,[85,83,84,86]);
assert.deepEqual(y.pay,[85,85,86,88]);
assert.deepEqual(audit(E,m,q,x.pay,150).maxima,[0,-100,-200,-80,-180]);
assert.deepEqual(audit(E,m,q,y.pay,153).maxima,[0,-100,-200,-140,-240]);
assert.equal(audit(E,m,q,x.b.uniform,153).worst,100);
assert.equal(audit(E,m,q,x.pay,153).worst,220);
assert.equal(audit(E,m,q,x.pay,150,6).worst,1720);

// Verify a lower bound without the solver. In this case each additional
// nominal credit removes 90 hundredths from the active censor's gain.
for(const [X,g,amount] of [[150,1,338],[150,100,339],[153,1,342],[153,100,344]]){
  const thresholds=I.map(omit=>{
    const gain=pay=>sum(q.group.map(({p},i)=>i===omit?0:E.game(p,m,pay[i],0,0).gains.censor))
      +100*(m.bribe+X);
    const floor=Math.ceil((gain([0,0,0,0])+g)/90);
    const witness=I.map(i=>i===(omit+1)%4?floor:0);
    assert(gain(witness)<=-g);
    witness[(omit+1)%4]--;
    assert(gain(witness)>-g);
    return floor;
  });
  const result=optimize(m,q,X,0,g);
  assert.equal(Math.ceil(sum(thresholds)/3),amount);
  assert.equal(result.total,amount);
  assert(audit(E,m,q,result.pay,X).worst<=-g);
}

for(const bad of [NaN,null,149,Infinity,150.1,1e10])assert.throws(()=>optimize(m,q,bad));
for(const audit of [0,90.5,101])assert.throws(()=>optimize({...m,audit},q,150));
for(const change of [{online:false},{capital:0},{owner:q.group[1].p.owner},{zone:q.group[1].p.zone}]){
  const altered=structuredClone(q);
  Object.assign(altered.group[0].p,change);
  assert.throws(()=>optimize(m,altered,150));
}
if(args.length)assert.throws(()=>receipt([args[0],'0'.repeat(64),args[2]]),/wrong H37/);
const money=obligations(n,x.pay,n.before).required;
assert.equal(sum(Object.values(money)),398);
assert.deepEqual(obligations(n,x.pay,n.end).deficits,{'service-payer':157,'service-reviewer':10});
for(const [value,result] of [[0,'NO_DEMAND'],[397,'NONPOSITIVE'],[398,'NONPOSITIVE'],[399,'BUDGET_ONLY']])
  assert.equal(gaps(n,{...m,value},x.pay,money).screen,result);
for(const k of Object.keys(money)){
  const v=gaps(n,{...m,value:399},x.pay,money,{[k]:1});
  assert.deepEqual(v.deficits,{[k]:1});
  assert(v.screen==='UNFUNDED' && v.committed===0);
}
for(const v of [-1,0.5,Infinity,true]){
  assert.throws(()=>gaps(n,{...m,value:v},x.pay,money));
  assert.throws(()=>gaps(n,m,[v,1,1,1],money));
  assert.throws(()=>gaps(n,m,x.pay,money,{'service-reviewer':v}));
}
const report=run(root,args), base=report.rows.slice(0,3);
assert.deepEqual(base.map(r=>r.originalGrossOnly.exact.count),[455,471,447]);
assert.deepEqual(base.map(r=>r.feeScreen.exact.count),[187,211,183]);
assert.deepEqual(base.map(r=>r.positiveAgainstUniform.exact),[7,0,2]);
assert.deepEqual(base.map(r=>r.positiveAgainstUniform.againstEqualRisk),[1,0,1]);
for(const r of report.rows){
  assert.equal(r.priced,r.lowerBoundTight);
  assert.equal(r.enumeratedProfiles,1296*4*r.priced);
  assert.equal(r.noDemand,96);
  assert.equal(r.feeScreen.exact.fullPaths,0);
  assert.equal(r.oneOffH37.exact.count,0);
}
assert(report.authority==='NONE' && report.committed===0);
console.log(JSON.stringify(report,null,2));
