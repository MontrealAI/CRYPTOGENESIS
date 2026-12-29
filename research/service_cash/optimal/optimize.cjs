'use strict';
// A four-seat integer certificate, for generated R6 research inputs only.
// No signing, authorization, orders, balance changes, provider substitution or bonds.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const sha = raw=>crypto.createHash('sha256').update(raw).digest('hex');
const I = [0,1,2,3], sum = a=>a.reduce((t,x)=>t+x,0);
const ceil = (n,d)=>Math.ceil(n/d);
const engines = {
  'engine.js':'1f39079acac5d9053ee1a463fe1a764f17ad57279dca67d82c6030797b237c67',
  'fixed-slate.cjs':'c74e3e199c1e333ecbcc44cdce4aee3d183d6d3146417035bbbc8e6674fa7661',
  'fixed-slate.json':'00479ec4407afe9e7a7451a0a07306e5f808e81fd2f26b126e1b38eb721f4221',
};
function inputs(root){
  root = path.resolve(root,'docs/tokenogenesis');
  for(const [name,digest] of Object.entries(engines))
    assert.equal(sha(fs.readFileSync(path.join(root,name))),digest,name);
  return {E:require(path.join(root,'engine.js')), fixed:require(path.join(root,'fixed-slate.cjs')),
          reference:require(path.join(root,'fixed-slate.json'))};
}

// The formula applies when P*d/100 is integral. It is exact for both R6 powers and audit rates.
// g is the required loss in hundredths of a real credit for each non-honest profile.
// avoid is a separate sensitivity where exit/shirk/fake/censor can avoid nominal worker fees.
function bounds(m,q,X,g=1,avoid=0){
  assert(Number.isSafeInteger(X) && X>=150 && X<=1e9);
  assert([0,6].includes(avoid) && Number.isInteger(g) && 1<=g && g<=100);
  assert([100,50].includes(m.power) && [90,30].includes(m.audit));
  const D = m.power*m.audit/100;
  const group=q.group, p=group.map(x=>x.p), base=group.map(x=>x.pay);
  assert.equal(group.length,4);
  assert.equal(new Set(p.map(x=>x.owner)).size,4);
  assert.equal(new Set(p.map(x=>x.zone)).size,4);
  assert(group.every(x=>!x.bond && !x.base && x.p.online && x.p.capital>=x.p.cost));
  const F = p.map(x=>100*(x.cost+x.outside)+avoid*m.power);
  const C = p.map(x=>20*x.cost+100*(x.outside+m.bribe)+avoid*m.power);
  const L = I.map(i=>Math.max(base[i],ceil(Math.max(F[i],C[i])+g,D)));
  const B = I.map(i=>I.map(j=>ceil(Math.max(F[i]+F[j]+100*m.cartel,
                                             C[i]+C[j]+100*m.bribe)+g,D)));
  const T = I.map(i=>ceil(sum(C)-C[i]+100*(m.bribe+X)+g,D));
  const lb = Math.max(sum(L),ceil(sum(T),3),...I.map(i=>L[i]+T[i]));
  let uplift=0;
  for(const i of I){
    uplift=Math.max(uplift,L[i]-base[i],ceil(T[i]-sum(base)+base[i],3));
    for(const j of I) if(i<j)
      uplift=Math.max(uplift,ceil(B[i][j]-base[i]-base[j],2));
  }
  const uniform = base.map(v=>v+uplift);
  // Prior per-provider equal-risk screen, but still fixed to this slate and these base prices.
  const split = I.map(i=>Math.max(L[i],ceil(B[i][i],2),
                                ceil(3*C[i]+100*(m.bribe+X)+g,3*D)));
  return {F,C,D,L,B,T,lb,base,uniform,split};
}

// For a fixed total S the four triples give pointwise ceilings U_i=S-T_i.
// For each possible (a,b) the other two payments must be (c,S-a-b-c).
// Intersect four lower and four upper bounds on c. The first surviving point
// is the lexicographically first feasible integer vector for this total.
function feasible({L,B,T},S){
  const U=T.map(t=>S-t);
  if(sum(U)<S || sum(L)>S || I.some(i=>U[i]<L[i])) return null;
  for(let a=Math.max(L[0],S-U[1]-U[2]-U[3]);a<=Math.min(U[0],S-L[1]-L[2]-L[3]);a++){
    const low=Math.max(L[1],B[0][1]-a,S-a-U[2]-U[3]);
    const hi=Math.min(U[1],S-a-B[2][3],S-a-L[2]-L[3]);
    for(let b=low;b<=hi;b++){
      const r=S-a-b;
      const c=Math.max(L[2],r-U[3],B[0][2]-a,B[1][2]-b);
      const last=Math.min(U[2],r-L[3],r+a-B[0][3],r+b-B[1][3]);
      if(c<=last) return [a,b,c,r-c];
    }
  }
  return null;
}

function optimize(m,q,X,avoid=0,g=1){
  const b=bounds(m,q,X,g,avoid);
  let lo=b.lb,hi=Math.min(sum(b.uniform),sum(b.split));
  assert(feasible(b,hi));
  while(lo<hi){
    const mid=Math.floor((lo+hi)/2);
    if(feasible(b,mid)) hi=mid; else lo=mid+1;
  }
  assert(!feasible(b,lo-1));
  // At minimum total maximize the strict margin. An alias alone always loses exactly 100.
  let min=g,max=100;
  while(min<max){
    const test=ceil(min+max,2);
    if(feasible(bounds(m,q,X,test,avoid),lo)) min=test; else max=test-1;
  }
  const pay=feasible(bounds(m,q,X,min,avoid),lo);
  assert(pay && sum(pay)===lo);
  return {pay,total:lo,margin:min,b};
}

// Independent forward scoring of all profiles through the frozen engine,
// without using the linear reduction, lower bounds or optimizer decisions.
function audit(E,m,q,pay,X,avoid=0){
  const gains=q.group.map(({p},i)=>{
    const d=E.game(p,m,pay[i],0,0).gains;
    return [0,d.exit+avoid*m.power,d.shirk+avoid*m.power,d.fake+avoid*m.power,
            d.censor+avoid*m.power,d.split];
  });
  const maxima=[0,-Infinity,-Infinity,-Infinity,-Infinity];
  let profiles=0;
  for(let a=0;a<6;a++) for(let b=0;b<6;b++) for(let c=0;c<6;c++) for(let d=0;d<6;d++){
    const k=(a!==0)+(b!==0)+(c!==0)+(d!==0);
    const f=(a===3)+(b===3)+(c===3)+(d===3);
    const z=(a===4)+(b===4)+(c===4)+(d===4);
    const s=gains[0][a]+gains[1][b]+gains[2][c]+gains[3][d]+
      100*((f>=2?m.cartel:0)+(z>=2?m.bribe:0)+(z>=3?X:0));
    maxima[k]=Math.max(maxima[k],s);
    profiles++;
  }
  assert.equal(profiles,1296);
  return {profiles,maxima,worst:Math.max(...maxima.slice(1))};
}
module.exports={engines,inputs,sha,I,sum,bounds,feasible,optimize,audit};
