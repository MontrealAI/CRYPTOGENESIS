'use strict';
// Reproduce with node research/service_cash/optimal/check.cjs
const assert=require('node:assert/strict'),fs=require('node:fs');
const {engines,inputs,sha,I,sum,bounds,optimize,audit}=require('./optimize.cjs');
const keys=[470598196,0x89748cbf,0x9203ba52], ids=I.map(i=>'payee-'+i);
const payer='service-payer', reviewer='service-reviewer';
// Deterministic stress-fixture balances, supplied only as alternative historical snapshots.
// The offline study cannot authenticate a witness or authorize spending. For a fresh
// native run first verify the full H37 prefix with research.service_cash.coverage.
function receipt(args=[]){
  const fees={ [payer]:24, [reviewer]:12, 'payee-0':6,'payee-1':6,'payee-2':6,'payee-3':6 };
  const before={ [payer]:436,[reviewer]:14,'payee-0':121,'payee-1':16,'payee-2':16,'payee-3':15,
    'service-arbiter':17,'network-fees':45,'test-recipient':20 };
  const earned={ 'payee-0':53,'payee-1':56,'payee-2':51,'payee-3':47 };
  const total=sum(Object.values(fees)),gross=sum(Object.values(earned)),end={...before};
  end[payer]-=gross;
  for(const [k,v] of Object.entries(fees)) end[k]-=v;
  for(const [k,v] of Object.entries(earned)) end[k]+=v;
  end['network-fees']+=total;
  assert(total===60 && gross===207 && sum(Object.values(before))===700 && sum(Object.values(end))===700);
  const result={fees,total,before,end,earned};
  if(!args.length) return {...result,source:'illustrative R6 snapshots only'};
  assert.equal(args.length,3,'expected pin.json, trusted SHA-256 and coverage.json');
  const [file,pinSHA256,report]=args,raw=fs.readFileSync(file);
  assert.equal(sha(raw),pinSHA256,'wrong H37 checkpoint');
  const pin=JSON.parse(raw),coverage=JSON.parse(fs.readFileSync(report));
  assert(pin.scope==='tokenogenesis-economic-evolution-r3-test-only-v1' && pin.height===37 &&
    pin.escrow===0 && pin.supply===700 && typeof pin.tip==='string' && pin.tip===coverage.certified_tip);
  assert(coverage.live===false && coverage.authority==='NONE' && coverage.gross===gross &&
    coverage.worker_net===183 && coverage.supply===700);
  assert.deepEqual(pin.balances,end);
  assert.deepEqual(coverage.fees,fees);
  assert.deepEqual(coverage.earned,earned);
  return {...result,pinSHA256,tip:pin.tip,source:coverage.source};
}
function obligations(n,pay,cash,holds={}){
  const valid=x=>Number.isSafeInteger(x) && x>=0 && x<=1e9;
  assert(Array.isArray(pay) && pay.length===4 && I.every(i=>valid(pay[i]) && pay[i]>0));
  assert(Object.keys(holds).every(k=>Object.hasOwn(cash,k) && valid(holds[k])));
  const required={...n.fees};
  required[payer]+=sum(pay);
  const deficits={};
  for(const [k,v] of Object.entries(required)){
    assert(valid(cash[k]));
    const free=cash[k]-(holds[k]??0);
    assert(Number.isSafeInteger(free) && free>=0);
    if(v>free) deficits[k]=v-free;
  }
  return {required,deficits};
}
function gaps(n,m,pay,cash,holds={}){
  assert(Number.isSafeInteger(m.value) && m.value>=0 && m.value<=1e9 && [50,100].includes(m.power));
  const {required,deficits}=obligations(n,pay,cash,holds);
  const gross=sum(pay),all=gross+n.total;
  return {gross,all,beneficiaryValue:m.value,payerMarginHundredths:100*m.value-required[payer]*m.power,
    headroomHundredths:100*m.value-all*m.power,required,deficits,
    screen:!m.value?'NO_DEMAND':Object.keys(deficits).length?'UNFUNDED':
      100*m.value<=all*m.power?'NONPOSITIVE':'BUDGET_ONLY',committed:0};
}
function first(E,n){
  const m=E.market(keys[0],0,E.defaults)[0], q=E.choose(m,'adaptive',1060);
  assert.deepEqual(q.group.map(x=>x.p.i),I);
  const old=q.group.map(x=>x.pay);
  assert.deepEqual(old,ids.map(k=>n.earned[k]));
  const uniform=bounds(m,q,150).uniform;
  function line(pay,X,avoid=0){
    return {pay,...audit(E,m,q,pay,X,avoid),
      H17Illustration:gaps(n,m,pay,n.before),H37Repeat:gaps(n,m,pay,n.end)};
  }
  function exact(X,g=1,avoid=0){
    const {pay,b,margin}=optimize(m,q,X,avoid,g);
    const out=line(pay,X,avoid);
    assert.equal(out.worst,-margin);
    return {X,g,avoid,...out,tripleMinimumExcludingEach:b.T,tripleFloor:Math.ceil(sum(b.T)/3),unit:b.D,
      intercepts:b.C,lowerBound:b.lb};
  }
  const strict=exact(150), one=exact(150,100), robust=exact(153,100), raised=exact(153);
  const low={...m,audit:30};
  const lowQ=E.choose(low,'adaptive',1060);
  assert.deepEqual(lowQ.group.map(x=>x.p.i),I);
  const weaker=optimize(low,lowQ,150);
  return {seed:keys[0],index:0,t:0,providerIds:I,market:m,observedTermsUnder150:line(old,150),
    uniform150:line(uniform,150),uniform150At153:line(uniform,153),exact150:strict,
    exact150At153:line(strict.pay,153),exact153:raised,oneCredit150:one,
    oneCredit153:robust,oneCredit153At150:line(robust.pay,150),feeAvoidance150:exact(150,1,6),
    oldTermsIfNoDemand:gaps(n,{...m,value:0,income:0},old,n.end),
    zeroDemand:gaps(n,{...m,value:0,income:0},strict.pay,n.before),
    lowerDetection:{audit:30,pay:weaker.pay,total:weaker.total,all:weaker.total+n.total,
      ...audit(E,low,lowQ,weaker.pay,150)}};
}
function stats(){return {count:0,fullPaths:0,gross:0,totalOutlay:0,minCushion:Infinity};}
const methods=['uniform','equalRisk','exact','oneCredit'];
function table(){return Object.fromEntries(methods.map(k=>[k,stats()]));}
function tally(stats,amount,margin,fees){
  stats.count++;stats.gross+=amount;stats.totalOutlay+=amount+fees;
  stats.minCushion=Math.min(stats.minCushion,margin);
}
function cohort(E,fixed,key,X,n,avoid){
  const out={key,X,workerFeeAvoidance:avoid,periods:0,noDemand:0,entryHold:0,priced:0,
    strictSavingVsUniform:0,strictSavingVsEqualRisk:0,lowerBoundTight:0,enumeratedProfiles:0,
    originalGrossOnly:table(),feeScreen:table(),oneOffH17:table(),oneOffH37:table(),
    positiveAgainstUniform:{exact:0,oneCredit:0,againstEqualRisk:0},
    matchedFirstFour:0,firstNew:null,firstNewVsEqualRisk:null,firstNewOneCredit:null,
    crossCheckPublished:X===150 && avoid===0};
  const init=()=>Object.fromEntries(methods.map(method=>[method,{balance:E.defaults.reserve,count:0}]));
  for(let i=0;i<96;i++){
    const grossPath=init(),feePath=init();
    for(const m of E.market(key,i,E.defaults)){
      out.periods++;if(!m.value)out.noDemand++;
      for(const mode of methods)for(const p of [grossPath,feePath])p[mode].balance+=m.income;
      // Freeze original procurement before any repricing. Affordability is checked separately below.
      const q=E.choose(m,'adaptive',1e9);
      if(!q.group){out.entryHold++;continue;}
      assert(['ok','buyer'].includes(q.reason));
      const x=optimize(m,q,X,avoid),y=optimize(m,q,X,avoid,100);
      const prices={uniform:x.b.uniform,equalRisk:x.b.split,exact:x.pay,oneCredit:y.pay};
      out.priced++;
      if(x.total<sum(prices.uniform))out.strictSavingVsUniform++;
      if(x.total<sum(prices.equalRisk))out.strictSavingVsEqualRisk++;
      if(x.total===x.b.lb)out.lowerBoundTight++;
      assert(x.total<=sum(prices.uniform)&&x.total<=sum(prices.equalRisk));
      const same=I.every(j=>q.group[j].p.i===j);
      if(same)out.matchedFirstFour++;
      const eligible={};
      for(const mode of methods){
        const pay=prices[mode],amount=sum(pay);
        const a=audit(E,m,q,pay,X,avoid);
        if(mode==='exact' || mode==='oneCredit')
          assert.equal(amount,mode==='exact'?x.b.lb:y.b.lb,'unattained algebraic lower bound');
        out.enumeratedProfiles+=a.profiles;
        assert(a.worst<0 && pay.every((v,j)=>v>=q.group[j].pay));
        if(mode==='exact')assert.equal(a.worst,-x.margin);
        if(mode==='oneCredit')assert.equal(a.worst,-100);
        const p=grossPath[mode], f=feePath[mode];
        const affordable=q.reason==='ok' && p.balance>=amount && m.value*100>amount*m.power;
        if(out.crossCheckPublished && mode==='uniform'){
          const original=fixed.quote(m,p.balance,X);
          assert.equal(!original.hold,affordable);
          if(affordable) assert.deepEqual(original.pay,pay);
        }
        if(affordable){
          p.balance-=amount;p.count++;
          tally(out.originalGrossOnly[mode],amount,-a.worst,0);
        }
        // Necessary budget screen on synthetic paths only. Debit the sponsor's own charges.
        // Do not transfer its cash to reviewers or count their payments again as sponsor spending.
        const positive=m.value>0 && 100*m.value>(amount+n.total)*m.power;
        const capital=q.group.every((x,j)=>
          100*(x.p.capital-x.p.cost)>=n.fees[ids[j]]*m.power &&
          (pay[j]-n.fees[ids[j]])*m.power>100*(x.p.cost+x.p.outside));
        if(positive && capital && f.balance>=amount+n.fees[payer]){
          f.balance-=amount+n.fees[payer];f.count++;
          tally(out.feeScreen[mode],amount,-a.worst,n.total);
        }
        assert(p.balance>=0 && f.balance>=0);
        // One-off matched counterfactuals, never a sequence of dispatches.
        // No future income, no re-use of another provider's account and no invented reviewer balance.
        const h17=same && capital && gaps(n,m,pay,n.before).screen==='BUDGET_ONLY';
        const h37=same && capital && gaps(n,m,pay,n.end).screen==='BUDGET_ONLY';
        eligible[mode]=h17;
        if(h17)tally(out.oneOffH17[mode],amount,-a.worst,n.total);
        if(h37)tally(out.oneOffH37[mode],amount,-a.worst,n.total);
      }
      const example=()=>({key,i,t:m.t,value:m.value,power:m.power,market:m.shock,bribe:m.bribe,audit:m.audit,
        providers:q.group.map(({p})=>p.i),base:x.b.base,prices,allAccountDraws:Object.fromEntries(
          methods.map(k=>[k,sum(prices[k])+n.total])),exactH17:gaps(n,m,prices.exact,n.before),
        exactH37:gaps(n,m,prices.exact,n.end),strict:audit(E,m,q,prices.exact,X,avoid)});
      if(eligible.exact&&!eligible.uniform){out.positiveAgainstUniform.exact++;out.firstNew??=example();}
      if(eligible.oneCredit&&!eligible.uniform){out.positiveAgainstUniform.oneCredit++;out.firstNewOneCredit??=example();}
      if(eligible.exact&&!eligible.equalRisk){out.positiveAgainstUniform.againstEqualRisk++;out.firstNewVsEqualRisk??=example();}
    }
    for(const mode of methods){
      if(grossPath[mode].count===12)out.originalGrossOnly[mode].fullPaths++;
      if(feePath[mode].count===12)out.feeScreen[mode].fullPaths++;
    }
  }
  for(const mode of methods){
    assert.equal(out.oneOffH37[mode].count,0);
    for(const set of ['originalGrossOnly','feeScreen','oneOffH17','oneOffH37'])
      if(!out[set][mode].count)out[set][mode].minCushion=null;
    for(const set of ['oneOffH17','oneOffH37'])delete out[set][mode].fullPaths;
  }
  return out;
}

function run(repo,args=[]){
  const {E,fixed,reference}=inputs(repo), n=receipt(args), market=first(E,n);
  const rows=[];
  for(const [X,avoid] of [[150,0],[153,0],[150,6]])
    for(const key of keys)rows.push(cohort(E,fixed,key,X,n,avoid));
  assert.deepEqual(rows.slice(0,3).map(r=>{
    const s=r.originalGrossOnly.uniform;
    return {key:r.key,served:s.count,complete:s.fullPaths,paid:s.gross,worst:-s.minCushion};
  }),reference.cohorts);
  assert.equal(market.exact150.H17Illustration.gross,338);
  assert.equal(market.exact153.H17Illustration.gross,342);
  assert.equal(market.oneCredit153.H17Illustration.gross,344);
  return {scope:'Exploratory R6 fixed-provider integer pricing. No commitments or authority.',
    units:'Nominal integer offers. Utility margins and incentives in hundredths of a real credit. Fees use an illustrative 1:1 nominal mapping only.',
    engines,cashSnapshots:n,market,rows,
    caveat:'feeScreen has no synthetic reviewer account and is a conditional affordability screen only. oneOffH17 uses mutually exclusive historical balances for matched provider sets. H37 cannot fund any repeat.',
    authority:'NONE',committed:0};
}
module.exports={receipt,obligations,gaps,run};
