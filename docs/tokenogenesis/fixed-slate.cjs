'use strict';
// Prospective unbonded offers for generated R6 markets only. No authority or settlement.
const E = require('./engine.js');
const assert = require('node:assert/strict');

function evaluate(m, group, extra, premium) {
  const options = group.map(x => Object.entries(E.game(x.p, m, x.pay+extra, 0, 0).gains));
  const maxima = [0, -Infinity, -Infinity, -Infinity, -Infinity];
  let profiles = 0;
  function walk(i, gain, changed, fake, censor) {
    if (i === 4) {
      profiles++;
      if (changed) maxima[changed] = Math.max(maxima[changed], gain +
        100*((fake >= 2 ? m.cartel : 0) + (censor >= 2 ? m.bribe : 0) +
             (censor >= 3 ? premium : 0)));
      return;
    }
    walk(i+1, gain, changed, fake, censor);
    for (const [action, value] of options[i])
      walk(i+1, gain+value, changed+1, fake+(action==='fake'), censor+(action==='censor'));
  }
  walk(0, 0, 0, 0, 0);
  assert.equal(profiles, 1296);
  return {profiles, maxima, worst:Math.max(...maxima.slice(1))};
}

function quote(m, available, premium) {
  if (![available,premium].every(x=>Number.isSafeInteger(x) && x>=0 && x<=1e9) ||
      premium<150 || !Number.isInteger(m.audit) || m.audit<=0 || m.audit>100)
    return {hold:'assumptions'};
  const q=E.choose(m,'adaptive',available);
  if(q.reason!=='ok') return {hold:q.reason};
  // No substitution, borrowing, or use of outstanding commitments.
  const limit=Math.min(available, Math.floor((100*m.value-1)/m.power));
  let lo=0, hi=Math.floor((limit-q.pay)/4);
  const assess=n=>evaluate(m,q.group,n,premium);
  if(hi<0 || assess(hi).worst>=0) return {hold:'insufficient safe budget'};
  // Unbonded R6 gains are nonincreasing in pay, including integer rounding.
  while(lo<hi) {
    const mid=Math.floor((lo+hi)/2);
    if(assess(mid).worst<0) hi=mid;
    else lo=mid+1;
  }
  const audit=assess(lo);
  assert(audit.worst<0 && (!lo || assess(lo-1).worst>=0));
  return {providers:q.group.map(x=>x.p.i), pay:q.group.map(x=>x.pay+lo),
    uplift:lo,total:q.pay+4*lo,audit};
}

if(require.main===module) {
  const seed=470598196, m=E.market(seed,0,E.defaults)[0];
  const q=E.choose(m,'adaptive',1060), before=evaluate(m,q.group,0,150);
  assert.equal(before.maxima[3],9250);
  const after=quote(m,1060,150);
  assert.deepEqual(after.providers,q.group.map(x=>x.p.i));
  assert.equal(after.total,347);
  assert.equal(after.audit.maxima[3],-200);
  for(const bound of [0,149,null,NaN,Infinity,undefined]) assert(quote(m,1060,bound).hold);
  assert(quote(m,346,150).hold);
  assert.equal(quote(m,347,150).total,347);
  assert(quote({...m,value:347},1060,150).hold);
  assert(quote({...m,audit:30},1060,150).hold);
  assert(quote(m,1060,1000).hold);
  assert(evaluate(m,q.group,35,153).worst>0);
  const cohorts=[];
  for(const key of [seed,0x89748cbf,0x9203ba52]) {
    let served=0, complete=0, paid=0, worst=-Infinity;
    for(let i=0;i<96;i++){
      let cash=E.defaults.reserve, count=0;
      for(const period of E.market(key,i,E.defaults)){
        cash+=period.income;
        const offer=quote(period,cash,150);
        if(offer.hold) continue;
        cash-=offer.total;
        assert(cash>=0 && offer.total*period.power<period.value*100);
        worst=Math.max(worst,offer.audit.worst);
        count++; served++; paid+=offer.total;
      }
      if(count===12) complete++;
    }
    assert(served>0 && worst<0);
    cohorts.push({key,served,complete,paid,worst});
  }
  console.log(JSON.stringify({before,after,cohorts},null,2));
}
module.exports={quote};
