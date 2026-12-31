/* Living simulation. One monthly state from Jan 2027 through Dec 3026.
   Derived from CENTURY 1.0 model.js SHA-256 5c003f7e2f26db3e3471a65185f8b613a7632c5e8b525a12dbfa4017c704e64e.
   Isolated deterministic scenarios only. This module performs no network I/O.
   Browser global runLong, or require('./long.js') for the Node API. */
var runLong = (function () {
'use strict';
/* Ordered, cost-minimal native-threshold committee sizing in a hypothetical
 * independent-controller population. Research only. No operational election.
 * Include this file before the simulation in the offline reader. */
function centuryPolicy(owners, stress = 0, mode = 'adaptive') {
  if (!Number.isSafeInteger(owners) || owners < 0 ||
      ![0, 1, 2].includes(stress) || !['adaptive','fixed49','all'].includes(mode))
    throw new RangeError('Invalid committee scenario');
  const draws = 1200, limit = 1e-6, eligible = owners, selection = mode;
  const shock = [0, 1e-10, 1e-6][stress];
  // One adversarial controller in a small founding pool. Other bad sets are
  // disjoint worst cases. All counts use exact integral population floors.
  const bad = Math.min(owners, Math.max(1, Math.floor(owners / 10)) +
          Math.floor(owners / 50) + (stress ? Math.floor(owners / 20) : 0));
  function record(n, p) {
    const risk = Math.min(1, draws * (shock + p));
    return {n, q:n ? Math.floor(2 * n / 3) + 1 : 0, risk, limit, draws, eligible,
            safe:n >= 4 && risk <= limit, selection};
  }
  if (owners < 4 || shock * draws > limit) return record(0, 1);
  const chosen = mode === 'all' ? owners : mode === 'fixed49' ? Math.min(49, owners) : 0;
  if (chosen === owners) return record(owners, bad >= Math.ceil(owners / 3) ? 1 : 0);
  // h is the exact-law point mass at k=ceil(n/3), calculated in binary64.
  // Multiply the ratio of adjacent terms rather than subtracting two CDFs.
  let h = 1, k = 0, b = 0;
  for (let n=1; n<=owners; ++n) {
    if (n % 3 === 1) {
      h *= (bad - k) / (owners - n + 1) * (n / (k+1));
      ++k;
    } else {
      h *= (owners - bad - b) / (owners - n + 1) * (n / (b+1));
      ++b;
    }
    if (n < 4 || (chosen ? n !== chosen : n % 3 !== 1)) continue;
    if (!chosen && h > limit / draws - shock) continue;
    let p=h, term=h;
    for (let j=k; j<Math.min(n,bad); ++j) {
      term *= (bad - j) / (j + 1) * (n - j) / (owners - bad - n + j + 1);
      p += term;
      if (!chosen && p > limit / draws - shock) break;
    }
    if (chosen || p <= limit / draws - shock) return record(n,p);
  }
  return record(0,1);
}
const floor=Math.floor, min=Math.min, max=Math.max, ceil=Math.ceil;
const GENESIS=[500000000n,200000000n,150000000n,97800000n,52200000n].map(n=>n*1000000000n);
const cases={fast:{},earlier:{agi:1,asi:14},slow:{agi:72,asi:228},interrupted:{pause:1},noASI:{asi:12000},
 low:{demand:8},empty:{demand:0},price:{price:45},delay:{lag:24},verifier:{failure:'verifier'},
 security:{failure:'security'},corruption:{failure:'corruption'},blackout:{failure:'power'},rights:{failure:'rights'},
 depleted:{wallet:100},correlated:{stress:1},unbatched:{batch:1},net:{clear:2},fixed49:{mode:'fixed49'},all:{mode:'all'},
 flat:{tail:'flat'},decline:{tail:'decline'},abundant:{tail:'abundant'},zeroFee:{fee:0},
 fixed65:{rule:'fixed'},noBuild:{reinvest:0},noResearch:{science:0},noRecovery:{failure:'loss'},noCrisis:{crisis:0}};
const base={agi:6,asi:36,demand:100,price:100,lag:5,batch:64,clear:1,fee:9,wallet:1000000,
 mode:'adaptive',stress:0,tail:'renew',failure:'none',pause:0,crisis:1,reinvest:85,science:1,
 rule:'target',seed:0,power:100,quality:100,securityCost:100,capital:1000000000};
function demandCurve(t,a,s) {
 // Saturating opportunity flow. Prior 408 months are a separate frozen comparator.
 return 2200+min(280000,max(0,t-a+1)*9500)+floor(30000000*max(0,t-s+1)/(max(0,t-s+1)+100));
}
function check(v,msg){if(!v)throw Error(msg)}
// Multipliers are integer basis points. Monetary transfers stay integral.
const BPS=['costBps','energyBps','computeBps','demandBps','qualityBps','reviewBps','rightsBps','materialsBps','priceBps'];
function exact(x,reason){check(Number.isSafeInteger(x),reason);return x}
function scale(n,b){
 if(b===10000)return n;
 if(n===0||b===0)return 0;
 return exact(Number(BigInt(n)*BigInt(b)/10000n),'scaled amount');
}
function units(n,b){return b===10000?n:b===0?0:exact(Number((BigInt(n)*10000n+BigInt(b)-1n)/BigInt(b)),'capacity units')}
function plans(effects){
 check(Array.isArray(effects),'effects list');
 const seen=new Set();
 return effects.map(e=>{
  check(e&&typeof e.id==='string'&&e.id.length>0&&!seen.has(e.id),'unique evidence id');
  seen.add(e.id);
  const row={id:encodeURIComponent(e.id).replace(/^-/,'%2D'),start:e.start,months:e.months??12000,
    setupUSD:e.setupUSD??0,monthlyUSD:e.monthlyUSD??0,lagDelta:e.lagDelta??0,agiDelta:e.agiDelta??0,asiDelta:e.asiDelta??0};
  for(const k of BPS)row[k]=e[k]??10000;
  for(const [k,v] of Object.entries(row))if(k!=='id')
    check(Number.isSafeInteger(v)&&(k.endsWith('Delta')||v>=0),'effect term '+k);
  check(row.start<12000&&row.months>0&&Number.isSafeInteger(row.start+row.months),'effect dates');
  check(Number.isSafeInteger(row.setupUSD+row.monthlyUSD),'effect invoice');
  return {...row,paid:false};
 });
}
function closeLong(rows){
 check(rows.length===1200||rows.length===12000,'closing horizon');
 const r=rows[rows.length-1];
 check(r.wip===0,'outstanding work at cutoff');
 return {date:(2027+rows.length/12)+'-01',buyerRefund:r.escrow,buyers:r.buyers+r.escrow,escrow:0,cash:r.cash,
   net:r.cum,authority:'modeled refunds only'};
}
function verifyPrefix(short,long){
 check(short.length===1200&&long.length===12000,'paired horizons');
 for(let i=0;i<1200;i++) check(JSON.stringify(short[i])===JSON.stringify(long[i]),'prefix at '+i);
 const boundary=closeLong(short);
 check(boundary.buyerRefund===long[1200].refund&&boundary.cash===long[1200].opening,'boundary');
 return true;
}
function runLong(input={},effects=[],months=12000){
 check(months===1200||months===12000,'horizon');
 const c={...base,...input};
 if(typeof c.track==='boolean')c.track=+c.track;
 check(Object.values(c).every(x=>typeof x==='string'||(Number.isSafeInteger(x)&&x>=0)),'input');
 check(c.agi<c.asi&&c.asi<=12000&&c.batch>=1&&c.wallet<=52200000&&c.lag>=1&&[1,2].includes(c.clear)&&c.reinvest<=100,'terms');
 const schedule=plans(effects),track=!!(schedule.length||c.track);
 const frame=c.frame??'v1';
 check(['v1','monthly','persistent','framed','single'].includes(frame),'frame policy');
 check(c.capital<=Number.MAX_SAFE_INTEGER-6000000000000000,'system cash');
 let incompatible=false,riskBound=0,activeMonths=0;
 let agi=c.agi,asi=c.asi;
 let cash=c.capital,buyers=6000000000000000,escrow=0,paid=0,eco=0,independent=0,cum=0,agiNet=0,annual=0,ttm=0;
 const atom=[...GENESIS,0n,0n,0n,0n]; // founder gift is hypothetical consent, no claim on institutional reserves
 atom[5]=BigInt(c.wallet)*1000000000n;atom[4]-=atom[5];
 let plants=100,compute=1200,energy=1250,materials=1220,rights=1200,review=1100,lanes=1,knowledge=0,
     stores=0n,capbook=0,wip=0,pending=[],trust=9800,owners=4,backlog=0,gov=0,edition=1,control=1,vacancies=false,repaired=-1,prng=c.seed,rows=[],nextId=1;
 const stock=['plants','compute','energy','materials','rights','review','lanes','knowledge'];
 for(let t=0;t<months;t++){
  const date=(2027+floor(t/12))+'-'+String(t%12+1).padStart(2,'0'),event=[];
  const opening=cash,refund=escrow;buyers+=refund;escrow=0;
  let matured=0;
  for(const p of pending.filter(x=>x.due===t)){
   plants+=p.add[0];compute+=p.add[1];energy+=p.add[2];materials+=p.add[3];rights+=p.add[4];review+=p.add[5];lanes+=p.add[6];knowledge+=p.add[7];
   wip-=p.cost;matured+=p.cost;capbook+=p.cost;
  }
  pending=pending.filter(x=>x.due>t);
  const shock=t>=40&&t<52,loss=c.crisis&&t===480,unrest=c.failure==='loss'&&t>=480;
  const outage=loss||unrest||(shock&&c.failure==='power');
  const stress=shock&&c.failure==='corruption'?2:c.stress;
  const P=centuryPolicy(owners,stress,c.mode),n=P.n,q=P.q;
  const eligible=owners+floor(owners/4),registered=eligible+floor(eligible/5);
  // Per-seat and witness contracts, enrollment checks, historical replicas and repair. No monetization of fees.
  const storageUSD=Number((stores+999999999n)/1000000000n)*3;
  const securityNeed=ceil((n*2600+3*1900+owners*2+lanes*14000+storageUSD)*c.securityCost/100);
  // Diagnostic map constraint, holding the v1 network model fixed.
  const tooLarge=q>=77;
  if(tooLarge)incompatible=true;
  const enabled=frame==='framed'||frame==='single';
  const framed=enabled&&n===115&&q===77, single=framed&&frame==='single';
  const blocked=enabled?(tooLarge&&!framed):frame==='monthly'?tooLarge:frame==='persistent'&&incompatible;
  const verified=!blocked&&P.safe&&!outage&&!(shock&&c.failure==='security')&&cash>=securityNeed;
  const securityUSD=verified?securityNeed:0;
  const restoreUSD=loss?min(cash,2000000):0;
  if(verified){riskBound+=P.risk/1200;activeMonths++}
  const active=[],deferred=[],started=[];
  let evidenceUSD=0,setupPaid=0,lag=c.lag;
  let costBps=10000,energyBps=10000,computeBps=10000,demandBps=10000,qualityBps=10000,
      reviewBps=10000,rightsBps=10000,materialsBps=10000,priceBps=10000;
  for(const e of schedule){
   if(t<e.start||t>=e.start+e.months)continue;
   const setup=e.paid?0:e.setupUSD, invoice=setup+e.monthlyUSD;
   // Free evidence is observable even in a service interruption. Paid use
   // requires an available service and uncommitted, already-held cash.
   if(invoice&&(!verified||invoice>cash-securityUSD-restoreUSD-evidenceUSD)){
    deferred.push(e.id);continue;
   }
   if(!e.paid){
    started.push(e.id);e.paid=true;
    // Signed shifts are prospective. The AGI/ASI order stays strict.
    if(t<=agi)agi=max(t,min(11999,exact(agi+e.agiDelta,'AGI delta')));
    if(t<=asi)asi=max(agi+1,t,min(12000,exact(asi+e.asiDelta,'ASI delta')));
   }
   active.push(e.id);evidenceUSD+=invoice;setupPaid+=setup;
   lag=exact(lag+e.lagDelta,'lead time');
   costBps=scale(costBps,e.costBps);energyBps=scale(energyBps,e.energyBps);
   computeBps=scale(computeBps,e.computeBps);demandBps=scale(demandBps,e.demandBps);
   qualityBps=scale(qualityBps,e.qualityBps);reviewBps=scale(reviewBps,e.reviewBps);
   rightsBps=scale(rightsBps,e.rightsBps);materialsBps=scale(materialsBps,e.materialsBps);
   priceBps=scale(priceBps,e.priceBps);
  }
  lag=max(1,lag);
  if(t===agi)event.push('AGI');if(t===asi)event.push('ASI');
  if(loss)event.push('site-loss');if(c.crisis&&t===481&&!unrest)event.push('archive-restored');
  const phase=t>=asi?2:t>=agi?1:0;
  const interrupted=c.pause&&t>=24&&t<108;
  const frontier=interrupted?1:[1,4,12][phase], intelligence=frontier+knowledge;
  // 1 unit = one distinct contracted outcome. Personal, machine and enterprise cohorts.
  const age=max(0,t-max(407,asi+371)),tail=c.tail==='flat'?0:c.tail==='decline'?-80:c.tail==='abundant'?90:25;
  const longScale=10000+floor(age*tail*100/(age+240));
  let noise=100;
  if(c.seed){prng=(Math.imul(1664525,prng)+1013904223)>>>0;noise=80+prng%41}
  const opportunity=scale(floor(demandCurve(min(max(407,asi+371),t),agi,asi)*longScale/10000*c.demand/100*noise/100),demandBps);
  const rival=max(32000,97000-floor(49000*t/(t+52))-min(16000,age*30));
  const cost=max(1,scale(max(12000,54000-floor(39000*(intelligence-1)/(intelligence+4))),costBps));
  const price=scale(floor(min(94000,rival-1000)*c.price/100),priceBps);
  const quality=min(10000,scale(min(9950,floor((8750+min(1150,intelligence*65))*c.quality/100)),qualityBps));
  exact(opportunity*max(75000,rival),'gross capacity');
  exact(price*quality,'unit value');
  const budget=min(buyers,opportunity*75000);
  const share=[20,35,45],choice=share.map((w,i)=>price<=[rival+2000,rival-500,rival][i]&&quality>=[8500,8800,9200][i]?
   floor(opportunity*w/100*trust/10000):0);
  const willing=min(choice.reduce((a,b)=>a+b,0),floor(budget/max(1,price)));
  // Assumed valid consents and independent proofs. Routine work needs no personal signature.
  if(verified){
    if(t===96)event.push('device-restored');if(t===144)event.push('validator-fenced');
    if(t===216)event.push('evaluator-replaced');if(t===300)event.push('unauthorized-refused');
    if(t>=840&&control===1){control++;event.push('succession-assumed')}
    if(!gov&&owners>=100&&cash>=100000){gov=4;event.push('delegation')}
  }
  if(gov&&t>=600&&!vacancies){gov=2;vacancies=true;event.push('two-vacancies')}
  if(verified&&gov===2&&t>600){gov=3;repaired=t;event.push('one-repair-one-away')}
  const available=gov-(gov&&repaired===t?1:0);
  if(verified&&gov===3&&repaired>=0&&t>repaired){event.push('fresh-vote');repaired=-1}
  if(verified&&available>=3&&knowledge>=edition*5){edition++;event.push('compatible-upgrade')}
  const service=verified&&!(shock&&c.failure==='verifier')&&!interrupted;
  const overhead=securityUSD+restoreUSD+evidenceUSD;
  const unitAtoms=1000,feeAtoms=c.fee,per=unitAtoms+feeAtoms;
  // H5/H6 assume repeated acceptance of the #439 framed research format only at the measured roster.
  const sealChecks=framed?618:2*(q+2), group=single?1:64;
  const batch=single?1:c.batch, clearing=single?1:c.clear;
  const certBytes=framed?8454916:81724+max(0,q-3)*27239, B=batch*clearing;
  // Worst-case full transactions. Pool lanes before rounding partial blocks.
  function lanesFor(T){
    return max(ceil(T*(128+n)/6400000),ceil((2*T*B+sealChecks*ceil(T/group))/240000),
     ceil((T*(480+128*B)+ceil(T/group)*certBytes)/9e9));
  }
  let lo=0,hi=ceil(lanes*6400000/(128+n));
  while(lo<hi){let mid=ceil((lo+hi)/2);if(lanesFor(mid)<=lanes)lo=mid;else hi=mid-1}
  const txCap=verified?lo:0;
  const limits={customers:willing,plant:plants*10,compute:scale(floor(compute*intelligence/2),computeBps),
    energy:outage?0:scale(floor(energy*c.power/100),energyBps),materials:scale(materials,materialsBps),
    rights:shock&&c.failure==='rights'?0:scale(rights,rightsBps),
    evaluation:service?scale(review,reviewBps):0,liquidity:floor((cash-overhead)/cost),margin:floor(price*quality/10000)>cost?Number.MAX_SAFE_INTEGER:0};
  const offered=min(...Object.values(limits)),want=floor(offered*8/10),outside=offered-want;
  const submittedCapacity=txCap*B;
  const slots=min(floor(Number(atom[5]/BigInt(per))),submittedCapacity);
  const admitted=min(want,slots),rejected=want-admitted;
  const carryIn=min(backlog,want),priorityServed=min(carryIn,admitted);backlog=min(rejected,ceil(want/3));
  // Only fresh voluntary proposals. Unfilled priority requests expire after one month.
  const attempts=admitted+outside, onchain=floor(admitted*quality/10000),offchain=floor(outside*quality/10000),accepted=onchain+offchain;
  const disputed=attempts-accepted;
  escrow=disputed*price;const collections=accepted*price;
  buyers-=escrow+collections;
  const first=nextId;nextId+=attempts;
  const instructions=onchain,operations=ceil(instructions/clearing),transactions=ceil(operations/batch),blocks=ceil(transactions/group);
  const stored=transactions*480+instructions*128+blocks*certBytes;
  const traffic=String(BigInt(stored)*BigInt(n+3)),verifications=2*instructions+blocks*sealChecks;
  stores+=BigInt(stored);
  const latency=onchain?2+ceil(n/20)+ceil(30*(admitted+carryIn)/max(1,slots)):0;
  atom[5]-=BigInt(onchain*per);atom[6]+=BigInt(onchain*unitAtoms);atom[7]+=BigInt(onchain*feeAtoms);
  // Explicit conditional reserve mandate, availability only. No exchange, no USD offset.
  const award=verified?min(Number(atom[1]/1000000n),n+3)*1000000:0;
  atom[1]-=BigInt(award);atom[8]+=BigInt(award);
  const variable=attempts*cost,opex=variable+overhead;
  const margin=collections-opex;
  const ecosystem=floor(max(0,margin)/20),participants=floor(max(0,margin)/10);
  const alphaOperating=margin-ecosystem-participants;
  paid+=opex;eco+=ecosystem;independent+=participants;
  cash+=alphaOperating;
  // One competing capital plan per month. Quotes include lawful usage rights and installation.
  
  const pipeline=stock.map((_,i)=>pending.reduce((sum,x)=>sum+x.add[i],0));
  const target=min(willing,ceil(attempts*1.25)+200);
  const prices=[150000,6000,7200,4800,2800,5000,2800000,0];
  const add=[max(0,ceil(target/10)-plants-pipeline[0]),max(0,ceil(units(target,computeBps)*2/intelligence)-compute-pipeline[1]),
   max(0,units(target,energyBps)-energy-pipeline[2]),max(0,units(target,materialsBps)-materials-pipeline[3]),max(0,units(target,rightsBps)-rights-pipeline[4]),
   max(0,units(target,reviewBps)-review-pipeline[5]),max(0,lanesFor(ceil(target*.8/B))-lanes-pipeline[6]),0];
  const bid=min(800000000,1000000+attempts*150),partner=ceil(bid*(t%7===2?.91:1.16)),buy=ceil(bid*(t%3===0?.96:1.08));
  const quote=min(bid,partner,buy);
  const forecast=12*attempts*(cost-max(1,scale(max(12000,54000-floor(39000*intelligence/(intelligence+5))),costBps)));
  let technology='hold';
  const runway=c.rule==='fixed'?0:opex;
  const shareBps=c.rule==='fixed'?65:c.reinvest;
  const payout=alphaOperating<=0?0:scale(alphaOperating,shareBps*100);
  const allowance=max(0,min(cash-runway,payout));
  if(c.science&&forecast>quote&&quote<=allowance/3&&pipeline[7]===0&&knowledge<30){
    technology=buy===quote?'acquire':partner===quote?'partner':'invent';prices[7]=quote;add[7]=1;
  }
  const raw=add.slice(0,7).reduce((v,x,i)=>v+x*prices[i],0);
  const gain=max(0,target-attempts)*max(0,floor(price*quality/10000)-cost)*12;
  // The same inherited order cutoff binds both views at the first-century seam.
  const releaseBy=t<1200?1200:12000;
  const fraction=raw&&gain>raw&&t+lag<releaseBy?min(1,(allowance-prices[7])/raw):0;
  for(let i=0;i<7;i++)add[i]=floor(add[i]*fraction);
  if(t+lag>=releaseBy){add[7]=0;technology='hold'}
  const capex=add.reduce((v,x,i)=>v+x*prices[i],0);
  if(capex){pending.push({due:t+lag,cost:capex,add});wip+=capex}
  cash-=capex;paid+=capex;
  const net=margin-capex,alphaNet=alphaOperating-capex;
  const chainNet=onchain*price-admitted*cost-overhead-(attempts?Number(BigInt(capex)*BigInt(admitted)/BigInt(attempts)):capex);
  const outsideNet=net-chainNet;
  cum+=net;if(phase===1)agiNet+=net;
  annual=(t%12?annual:0)+net;ttm+=net-(t>=12?rows[t-12].net:0);
  const asiRatio=t>=asi+11?ttm/1.28e20:null;
  const reason=outage?'outage':!P.safe?'risk':!verified?'security':!service?'evaluation':!limits.margin?'margin':rejected?(slots===txCap*B?'throughput':'tokens'):Object.keys(limits).find(k=>limits[k]===offered);
  check(stored<=lanes*9e9&&verifications<=lanes*240000&&transactions<=txCap,"service envelope");
  check([cash,buyers,escrow,paid,eco,independent,net,stored,capex,opening,cum,agiNet,annual,ttm,opportunity*rival,price,cost,allowance,award,securityNeed,securityUSD,variable,chainNet,outsideNet,nextId,wip,capbook,stored,verifications,forecast,raw,gain,submittedCapacity,feeAtoms,per,onchain*per].every(Number.isSafeInteger),'unsafe integer '+t);
  check(min(cash,buyers,escrow,opening-opex) >=0 && capex<=allowance && atom.every(x=>x>=0n),'unfunded '+t);
  check(cash+paid+eco+independent+buyers+escrow===6000000000000000+c.capital,'cash '+t);
  check(atom.reduce((a,b)=>a+b)===10n**18n&&cash-c.capital+eco+independent===cum,'conservation '+t);
  rows.push({t,date,phase,event:event.join('|'),reason,frontier,knowledge,intelligence,plants,compute,energy,materials,rights,review,lanes,
    opportunity,addressable:opportunity*rival,rival,price,cost,quality,trust,budget,human:choice[0],ai:choice[1],enterprise:choice[2],willing,
    offered,want,admitted,outside,attempts,accepted,onchain,offchain,disputed,first,last:nextId-1,refund,escrow,buyers,collections,
    variable,securityNeed,securityUSD,restoreUSD,opex,margin,ecosystem,participants,alphaOperating,allowance,capex,matured,wip,capbook,technology,
    ...Object.fromEntries(stock.map((k,i)=>["order_"+k,add[i]])),opening,cash,net,alphaNet,chainNet,outsideNet,cum,agiNet,agiRatio:agiNet/15e15,annual,ttm,asiRatio,asiWB:asiRatio===null?null:ttm/1.18618878739043e20,
    asiCalendar:t%12===11&&t>=asi+11?annual/1.28e20:null,unitAtoms,feeAtoms,award,
    ...Object.fromEntries(['frontierAtoms','securityAtoms','ecosystemAtoms','treasuryAtoms','founderAtoms','buyerAtoms','sellerAtoms','feesAtoms','dutyAtoms'].map((k,i)=>[k,String(atom[i])])),
    submitted:ceil(want/B),instructions,operations,transactions,blocks,rejected,carryIn,priorityServed,backlog,txCap,stored,stores:String(stores),traffic,verifications,latency,
    registered,eligible,owners,n,q,signers:blocks?q:0,risk:P.risk,safe:+P.safe,verified:+verified,gov,available,edition,control});
  if(track){
   const row=rows[rows.length-1];
   Object.assign(row,{active:active.join('|'),deferred:deferred.join('|'),started:started.join('|'),
     evidenceUSD,setupPaid,lag,agiMonth:agi,asiMonth:asi,costBps,energyBps,computeBps,demandBps,qualityBps,
     reviewBps,rightsBps,materialsBps,priceBps,energySlots:limits.energy,computeSlots:limits.compute,
     reviewSlots:limits.evaluation,rightsSlots:limits.rights,materialSlots:limits.materials,frameBlocked:+blocked,
     oversized:+tooLarge,riskBound,activeMonths,buyerAffordable:floor(buyers/max(1,price))});
  }
  trust=max(4000,min(9900,trust+(service&&quality>9000?70:-400)-floor(600*rejected/max(1,want))));
  // Independent controllers respond to previously served demand. No Sybil voting weight.
  const entrants=floor(onchain/12);
  owners+=Math.trunc((max(4,entrants)-owners)/(entrants>owners?4:20));
 }
 return rows;
}
function csv(rows){return [Object.keys(rows[0]).join(','),...rows.map(r=>Object.values(r).join(','))].join('\n')+'\n'}
return Object.assign(runLong,{base,cases,csv,close:closeLong,verifyPrefix});
})();
if(typeof module !== 'undefined' && module.exports)
 module.exports={runLong,base:runLong.base,cases:runLong.cases,csv:runLong.csv,closeLong:runLong.close,verifyPrefix:runLong.verifyPrefix};
