// Exploratory extension after confirmation. No promotion on the basis of these results.
'use strict';
const E=require('./engine.js'),assert=require('node:assert/strict');
const seed=470598196;
const quote=E.choose(E.market(seed,0,E.defaults)[0],'adaptive',1060);
const actions=['honest',...Object.keys(quote.group[0].gains)];
// Revalue the SAME contracts under a deeper capture scenario, without repricing.
function exact(audit,external){
  const m={...E.market(seed,0,E.defaults)[0],audit};
  const people=quote.group.map(x=>E.game(x.p,m,x.pay,0,0));
  const maxima=[0,-Infinity,-Infinity,-Infinity,-Infinity],moves=[];
  let profiles=0;
  function visit(profile){
    if(profile.length<4){
      for(const a of actions) visit([...profile,a]);
      return;
    }
    profiles++;
    const count=a=>profile.filter(b=>a===b).length;
    const k=4-count('honest');
    let gain=profile.reduce((s,a,i)=>s+(people[i].gains[a]??0),0);
    if(count('fake')>=2) gain+=100*m.cartel;
    if(count('censor')>=2) gain+=100*m.bribe;
    if(count('censor')>=3) gain+=external*100;
    if(gain>maxima[k]){maxima[k]=gain;moves[k]=profile}
  }
  visit([]);
  assert.equal(profiles,1296);
  return {audit,external,profiles,maxima,moves};
}
// Pivotal governance coalition, cost to buy assent = lost continuation utility.
// Fixed balanced transfers. Reviewer, all four payees and three of four governors.
function capture(delta,loot){
  const rents=[3,4,6,8,5,2,2,3,4];
  let least=Infinity,winning=0;
  for(let mask=0;mask<512;mask++){
    const yes=rents.map((_,i)=>Boolean(mask & (1<<i)));
    if(yes.slice(0,4).filter(Boolean).length<3 || !yes.slice(4).every(Boolean)) continue;
    winning++;
    least=Math.min(least,rents.reduce((s,v,i)=>s+(yes[i]?v:0),0));
  }
  // delta in hundredths. Compare without dividing.
  return {delta,loot,winning,minRent:least,profitable:loot*(100-delta)>least*delta};
}
const results={coalitions:[exact(90,0),exact(90,150),exact(30,0)],
  governance:[capture(50,100),capture(95,100)]};
assert.equal(results.coalitions[0].maxima[2],quote.joint);
assert(results.coalitions[1].maxima[3]>0 && results.coalitions[2].maxima[1]>0);
assert.deepEqual(results.governance.map(x=>x.profitable),[true,false]);
console.log(JSON.stringify(results,null,2));
