'use strict';
// Offline, price-taking simulation. No signing API, no pending orders, no native activation.
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const assert=require('node:assert/strict');
const hash=s=>crypto.createHash('sha256').update(s).digest('hex');
const root=path.resolve(process.argv[2]||'.'), tape=process.argv[3]?fs.openSync(process.argv[3],'wx'):null;
const file=path.join(root,'research/service_cash/optimal/optimize.cjs');
assert.equal(hash(fs.readFileSync(file)),'b3716d6a9903dfdcce0d0ab392eb9658dd81f46028e9d0b74d218362b788c05a');
assert.equal(hash(fs.readFileSync(path.join(__dirname,'design.md'))),'346602401ef9a8d4f9c28f451a47403e1bff6a5a84926a96dce7b3a40402d75d');
const {inputs,optimize,audit,sum}=require(file),{E}=inputs(root);
const anchor='e182f87cda44834c68e74d972fd1a9135703f575';
const seed0=parseInt(hash(anchor+'/tokenogenesis/01/confirm').slice(0,8),16);
const policies=['fixed','retry','leastCash','leastResource','none'];
const ids=q=>q.group.map(x=>x.p.i);
const order=key=>(a,b)=>a[key]-b[key]||a.total-b.total||a.cost-b.cost||a.key-b.key;
function sample(seed,idx,m,X,s,primary){
  const selected=E.choose(m,'adaptive',1e9);
  const fixed=selected.group?ids(selected):null, slates=[];
  // Use the actual adaptive tariff on each available subset. No new floor estimator.
  function select(group,from){
    if(group.length<4){
      for(const p of m.providers.slice(from)){
        if(p.online && p.capital>=p.cost+6 && group.every(v=>v.owner!==p.owner && v.zone!==p.zone))
          select([...group,p],p.i+1);
      }
      return;
    }
    const q=E.choose({...m,providers:group},'adaptive',1e9);
    assert(q.group);
    const {pay,total,margin}=optimize(m,q,X,6,100);
    const test=audit(E,m,q,pay,X,6);
    assert.equal(test.worst,-100); assert.equal(margin,100);
    s.profiles+=test.profiles; s.slates++;
    const floors=q.group.map(x=>x.pay);
    slates.push({ids:ids(q),key:Number(ids(q).join('')),floors,floor:sum(floors),
      total,pay,cost:q.cost,owners:group.map(p=>p.owner)});
  }
  select([],0);
  if(primary && tape!==null) fs.writeSync(tape,JSON.stringify({seed,index:idx,m,X,slates,fixed})+'\n');
  const viable=slates.filter(x=>100*m.value>(x.total+60)*m.power);
  const first=viable.find(x=>fixed && x.key===Number(fixed.join('')));
  const best=[...viable].sort(order('total'))[0];
  if(first){
    assert(best && best.total<=first.total); s.matched++;
    s.baseGross+=first.total; s.saved+=first.total-best.total;
    if(first.total>best.total) {
      s.strict++;
      if(!s.example || s.example.saved<first.total-best.total)
        s.example={index:idx,t:m.t,shock:m.shock,value:m.value,power:m.power,first,best,saved:first.total-best.total};
    }
  } else if(best) s.newlyPossible++;
  const options={fixed:first,retry:[...viable].sort(order('floor')),leastCash:best,
    leastResource:[...viable].sort(order('cost')),none:null};
  return {m,options,slates:slates.length};
}
function run(seed,{review=144,X=153,noIncome=false,weak=false,expensive=false,primary=false}={}){
  const s={seed,X,review,noIncome,weak,expensive,profiles:0,slates:0,matched:0,baseGross:0,saved:0,strict:0,
    newlyPossible:0,upperCount:0,upperSurplus:0,example:null,policies:{}};
  for(const k of policies) s.policies[k]={count:0,full:0,gross:0,payer:0,surplus:0,hhiSum:0,active:0,
    shocks:Object.fromEntries(E.shocks.map(z=>[z,0])),holds:{entry:0,valueOrGroup:0,review:0,payer:0}};
  for(let j=0;j<96;j++){
    const periods=E.market(seed,j,E.defaults).map(m=>sample(seed,j,{...m,
      income:noIncome?0:m.income,audit:weak?30:m.audit,
      providers:m.providers.map(p=>({...p,cost:expensive?2*p.cost:p.cost}))},X,s,primary));
    // Perfect-foresight bound. At each count the cheapest past dominates on future affordability.
    let dp=[800];
    for(const {m,options} of periods){
      const best=options.leastCash,real=options.leastResource[0];
      if(real)s.upperSurplus+=Math.max(0,m.value-real.cost);
      dp=dp.map(v=>v+m.income);
      if(best)for(let k=dp.length-1;k>=0;k--)
        if(review>=12*(k+1) && dp[k]>=24+best.total)
          dp[k+1]=Math.max(dp[k+1]??-1,dp[k]-24-best.total);
    }
    s.upperCount+=dp.length-1;
    for(const k of policies){
      const st=s.policies[k],counts=Array(6).fill(0);
      let cash=800,r=review,n=0;
      for(const {m,options,slates} of periods){
        cash+=m.income;
        const menu=[options[k]].flat().filter(Boolean);
        if(!menu.length){st.holds[slates?'valueOrGroup':'entry']++;continue;}
        if(r<12){st.holds.review++;continue;}
        const z=menu.find(x=>cash>=x.total+24);
        if(!z){st.holds.payer++;continue;}
        n++; st.count++; st.shocks[m.shock]++; st.gross+=z.total; st.payer+=24+z.total;
        st.surplus+=m.value-z.cost;
        r-=12; cash-=z.total+24;
        assert(cash>=0 && r>=0);
        for(const o of z.owners)counts[o]++;
      }
      assert(n<=dp.length-1);
      if(n===12)st.full++;
      if(n){st.hhiSum+=sum(counts.map(a=>a*a))/(4*n)**2;st.active++;}
    }
  }
  for(const v of Object.values(s.policies)){
    v.hhi=v.active?Number((v.hhiSum/v.active).toFixed(6)):null;delete v.hhiSum;
    assert.equal(v.count+sum(Object.values(v.holds)),1152);
    v.gap=s.upperCount-v.count;
    v.allIn=v.gross+60*v.count;
  }
  // Maximizing dispatch and provider-cost-adjusted surplus, minimizing total payer cash and conditional HHI.
  const dominates=(a,b)=>a.count>=b.count && a.surplus>=b.surplus && a.payer<=b.payer && a.hhi<=b.hhi &&
   (a.count>b.count || a.surplus>b.surplus || a.payer<b.payer || a.hhi<b.hhi);
  const active=policies.filter(k=>s.policies[k].count>0);
  s.pareto=active.filter(k=>!active.some(l=>dominates(s.policies[l],s.policies[k])));
  return s;
}
const cohorts=[470598196,0x89748cbf,0x9203ba52,seed0].map(seed=>run(seed,{primary:true}));
if(tape!==null)fs.closeSync(tape);
const stress=[{review:14},{review:2},{noIncome:true},{X:150},{weak:true},{expensive:true}].map(a=>run(seed0,a));
assert.equal(stress[1].upperCount,0);
console.log(JSON.stringify({anchor,seed0,cohorts,stress,claim:cohorts.at(-1).strict?'PASS':'FAIL',
  authority:'NONE',formal:'HOLD'},null,2));
