// Exploratory successor to the preregistered study. No native execution or automatic adoption.
'use strict';
const E=require('./engine.js'),assert=require('node:assert/strict');
// Integer certificates for the smallest unbonded offer meeting per-provider shares.
// Pair premium for two censors, plus one separate external payment at three or more.
function price(p,m,external){
  if(!m.audit || !p.online || p.capital<p.cost) return null;
  function covers(pay){
    const x=E.game(p,m,pay,0,0);
    return x.uni<0 && 2*x.gains.fake+100*m.cartel<0 &&
      2*x.gains.censor+100*m.bribe<0 &&
      3*x.gains.censor+100*(external+m.bribe)<0;
  }
  let low=0,high=1;
  while(!covers(high)){
    high*=2;
    if(high>1e7) throw Error('price outside research domain');
  }
  while(low<high){
    const mid=Math.floor((low+high)/2);
    if(covers(mid)) high=mid;
    else low=mid+1;
  }
  assert(covers(low)&&!covers(low-1));
  return E.game(p,m,low,0,0);
}
function slate(m,external){
  const options=m.providers.map(p=>price(p,m,external)).filter(Boolean);
  let best=null;
  function visit(index,group,total){
    if(best && best.total<=total) return;
    if(group.length===4){
      best={group,total};
      return;
    }
    for(let i=index;i<options.length;i++){
      const x=options[i];
      if(group.every(y=>x.p.owner!==y.p.owner && x.p.zone!==y.p.zone))
        visit(i+1,[...group,x],total+x.pay);
    }
  }
  visit(0,[],0);
  return best;
}
function audit(m,group,external){
  // Enumerate all action profiles. Group membership and costs are fixed.
  let max=-Infinity,profiles=0;
  function visit(i,gain,f,c,changed){
    if(i===4){
      profiles++;
      if(changed) max=Math.max(max,gain+100*((f>=2?m.cartel:0)+(c>=2?m.bribe:0)+(c>=3?external:0)));
      return;
    }
    visit(i+1,gain,f,c,changed);
    for(const [key,v] of Object.entries(group[i].gains))
      visit(i+1,gain+v,f+(key==='fake'),c+(key==='censor'),true);
  }
  visit(0,0,0,0,false);
  assert.equal(profiles,1296);
  return max;
}
function evaluate(seed,external,cap){
  let served=0,continuous=0,paid=0,unsafe=0,refused=0,peak=-Infinity,first;
  for(let i=0;i<96;i++){
    let cash=E.defaults.reserve,n=0;
    for(const actual of E.market(seed,i,E.defaults)){
      cash+=actual.income;
      const m={...actual,audit:Math.min(cap,actual.audit)};
      const s=slate(m,external);
      if(!s) continue;
      const worst=audit(m,s.group,external);
      assert(worst<0);
      if(i===0 && m.t===0) first={pay:s.group.map(x=>x.pay),total:s.total,worst};
      peak=Math.max(peak,worst);
      if(s.total>cash || s.total*m.power>=m.value*100){refused++;continue}
      if(audit(m,s.group,150)>=0) unsafe++;
      n++; paid+=s.total;cash-=s.total;
      assert(cash>=0);
    }
    served+=n;
    if(n===12)continuous++;
  }
  return {seed,external,cap,first,served,continuous,paid,unsafeAt150:unsafe,refused,peak};
}
const rows=[];
for(const seed of [470598196,0x89748cbf]){
  for(const premium of [0,60,150]) rows.push(evaluate(seed,premium,90));
  rows.push(evaluate(seed,150,30));
}
console.log(JSON.stringify(rows,null,2));
