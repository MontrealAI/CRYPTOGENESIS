/* CENTURY Ω × FAST TAKEOFF Ω | 1.0 | closed, deterministic research sandbox.
   Integer dollars, distinct SOV atom register, no RPC, market rate or wallet. */
'use strict';
const selectCommittee=typeof module==='undefined'?centuryPolicy:require('./games/policy.js').centuryPolicy;
const floor=Math.floor, min=Math.min, max=Math.max, ceil=Math.ceil;
const GENESIS=[500000000n,200000000n,150000000n,97800000n,52200000n].map(n=>n*1000000000n);
const cases={fast:{},earlier:{agi:1,asi:14},slow:{agi:72,asi:228},interrupted:{pause:1},noASI:{asi:1200},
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
function run(input={},at){
 const c={...base,...input};
 check(Object.values(c).every(x=>typeof x==='string'||(Number.isSafeInteger(x)&&x>=0)),'input');
 check(c.agi<c.asi&&c.asi<=1200&&c.batch>=1&&c.wallet<=52200000&&c.lag>=1&&[1,2].includes(c.clear)&&c.reinvest<=100,'terms');
 let cash=c.capital,buyers=6000000000000000,escrow=0,paid=0,eco=0,independent=0,cum=0,agiNet=0,annual=0,ttm=0;
 const atom=[...GENESIS,0n,0n,0n,0n]; // founder gift is hypothetical consent, no claim on institutional reserves
 atom[5]=BigInt(c.wallet)*1000000000n;atom[4]-=atom[5];
 let plants=100,compute=1200,energy=1250,materials=1220,rights=1200,review=1100,lanes=1,knowledge=0,
     stores=0n,capbook=0,wip=0,pending=[],trust=9800,owners=4,backlog=0,gov=0,edition=1,control=1,vacancies=false,repaired=-1,prng=c.seed,rows=[],nextId=1;
 const stock=['plants','compute','energy','materials','rights','review','lanes','knowledge'];
 for(let t=0;t<1200;t++){
  const z=at(t);
  const date=(2027+floor(t/12))+'-'+String(t%12+1).padStart(2,'0'),event=[];
  if(t===c.agi)event.push('AGI');if(t===c.asi)event.push('ASI');
  const phase=t>=c.asi?2:t>=c.agi?1:0;
  const opening=cash,refund=escrow;buyers+=refund;escrow=0;
  let matured=0;
  for(const p of pending.filter(x=>x.due===t)){
   plants+=p.add[0];compute+=p.add[1];energy+=p.add[2];materials+=p.add[3];rights+=p.add[4];review+=p.add[5];lanes+=p.add[6];knowledge+=p.add[7];
   wip-=p.cost;matured+=p.cost;capbook+=p.cost;
  }
  pending=pending.filter(x=>x.due>t);
  const shock=t>=40&&t<52,loss=c.crisis&&t===480,unrest=c.failure==='loss'&&t>=480;
  if(loss)event.push('site-loss');if(c.crisis&&t===481&&!unrest)event.push('archive-restored');
  const interrupted=c.pause&&t>=24&&t<108;
  const frontier=interrupted?1:[1,4,12][phase], intelligence=frontier+knowledge;
  // 1 unit = one distinct contracted outcome. Personal, machine and enterprise cohorts.
  const age=max(0,t-max(407,c.asi+371)),tail=c.tail==='flat'?0:c.tail==='decline'?-80:c.tail==='abundant'?90:25;
  const longScale=10000+floor(age*tail*100/(age+240));
  let noise=100;
  if(c.seed){prng=(Math.imul(1664525,prng)+1013904223)>>>0;noise=80+prng%41}
  const originalOpportunity=floor(demandCurve(min(max(407,c.asi+371),t),c.agi,c.asi)*longScale/10000*c.demand/100*noise/100);
  const opportunity=z.opportunity(originalOpportunity);
  const rival=max(32000,97000-floor(49000*t/(t+52))-min(16000,age*30));
  const cost=z.cost(max(12000,54000-floor(39000*(intelligence-1)/(intelligence+4))));
  const price=floor(min(94000,rival-1000)*c.price/100);
  const quality=min(9950,floor((8750+min(1150,intelligence*65))*c.quality/100));
  const budget=min(buyers,z.demand(opportunity*75000));
  const share=[20,35,45],choice=share.map((w,i)=>price<=[rival+2000,rival-500,rival][i]&&quality>=[8500,8800,9200][i]?
   min(floor(opportunity*w/100),z.demand(floor(opportunity*w/100*trust/10000))):0);
  const willing=min(choice.reduce((a,b)=>a+b,0),floor(budget/max(1,price)));
  const outage=loss||unrest||(shock&&c.failure==='power');
  const stress=shock&&c.failure==='corruption'?2:c.stress;
  const P=selectCommittee(owners,stress,c.mode),n=P.n,q=P.q;
  const eligible=owners+floor(owners/4),registered=eligible+floor(eligible/5);
  // Per-seat and witness contracts, enrollment checks, historical replicas and repair. No monetization of fees.
  const storageUSD=Number((stores+999999999n)/1000000000n)*3;
  const securityNeed=ceil((n*2600+3*1900+owners*2+lanes*14000+storageUSD)*c.securityCost/100);
  const verified=z.frame(q)&&P.safe&&!outage&&!(shock&&c.failure==='security')&&cash>=securityNeed;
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
  const securityUSD=verified?securityNeed:0;
  const service=verified&&!(shock&&c.failure==='verifier')&&!interrupted;
  const restoreUSD=loss?min(cash,2000000):0;
  const overhead=securityUSD+restoreUSD;
  const unitAtoms=1000,feeAtoms=c.fee,per=unitAtoms+feeAtoms;
  const certBytes=81724+max(0,q-3)*27239, B=c.batch*c.clear;
  // Worst-case full transactions. Pool lanes before rounding partial blocks.
  function lanesFor(T){
    return max(ceil(T*(128+n)/6400000),ceil((2*T*B+2*ceil(T/64)*(q+2))/240000),
     ceil((T*(480+128*B)+ceil(T/64)*certBytes)/9e9));
  }
  let lo=0,hi=ceil(lanes*6400000/(128+n));
  while(lo<hi){let mid=ceil((lo+hi)/2);if(lanesFor(mid)<=lanes)lo=mid;else hi=mid-1}
  const txCap=verified?lo:0;
  const limits={customers:willing,plant:z.plant(plants*10),compute:z.compute(compute*intelligence),
    energy:outage?0:z.energy(floor(energy*c.power/100)),materials,rights:shock&&c.failure==='rights'?0:rights,
    evaluation:service?review:0,liquidity:floor((cash-overhead)/cost),margin:floor(price*quality/10000)>cost?Number.MAX_SAFE_INTEGER:0};
  const offered=min(...Object.values(limits)),want=floor(offered*8/10),outside=offered-want;
  const slots=min(floor(Number(atom[5]/BigInt(per))),txCap*c.batch*c.clear);
  const admitted=min(want,slots),rejected=want-admitted;
  const carryIn=min(backlog,want),priorityServed=min(carryIn,admitted);backlog=min(rejected,ceil(want/3));
  // Only fresh voluntary proposals. Unfilled priority requests expire after one month.
  const attempts=admitted+outside, onchain=floor(admitted*quality/10000),offchain=floor(outside*quality/10000),accepted=onchain+offchain;
  const disputed=attempts-accepted;
  escrow=disputed*price;const collections=accepted*price;
  buyers-=escrow+collections;
  const first=nextId;nextId+=attempts;
  const instructions=onchain,operations=ceil(instructions/c.clear),transactions=ceil(operations/c.batch),blocks=ceil(transactions/64);
  const stored=transactions*480+instructions*128+blocks*certBytes;
  const traffic=String(BigInt(stored)*BigInt(n+3)),verifications=2*instructions+2*blocks*(q+2);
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
  const add=[max(0,z.plantsNeeded(target)-plants-pipeline[0]),max(0,z.computeNeeded(target,intelligence)-compute-pipeline[1]),
   max(0,z.energyNeeded(target)-energy-pipeline[2]),max(0,target-materials-pipeline[3]),max(0,target-rights-pipeline[4]),
   max(0,target-review-pipeline[5]),max(0,lanesFor(ceil(target*.8/B))-lanes-pipeline[6]),0];
  const bid=min(800000000,1000000+attempts*150),partner=ceil(bid*(t%7===2?.91:1.16)),buy=ceil(bid*(t%3===0?.96:1.08));
  const quote=min(bid,partner,buy);
  const forecast=12*attempts*(cost-z.cost(max(12000,54000-floor(39000*intelligence/(intelligence+5)))));
  let technology='hold';
  const runway=c.rule==='fixed'?0:opex;
  const allowance=max(0,min(cash-runway,floor(alphaOperating*(c.rule==='fixed'?65:c.reinvest)/100)));
  if(c.science&&forecast>quote&&quote<=allowance/3&&pipeline[7]===0&&knowledge<30){
    technology=buy===quote?'acquire':partner===quote?'partner':'invent';prices[7]=quote;add[7]=1;
  }
  const raw=add.slice(0,7).reduce((v,x,i)=>v+x*prices[i],0);
  const gain=max(0,target-attempts)*max(0,floor(price*quality/10000)-cost)*12;
  const fraction=raw&&gain>raw&&t+c.lag<1200?min(1,(allowance-prices[7])/raw):0;
  for(let i=0;i<7;i++)add[i]=floor(add[i]*fraction);
  if(t+c.lag>=1200){add[7]=0;technology='hold'}
  const capex=add.reduce((v,x,i)=>v+x*prices[i],0);
  if(capex){pending.push({due:t+c.lag,cost:capex,add});wip+=capex}
  cash-=capex;paid+=capex;
  const net=margin-capex,alphaNet=alphaOperating-capex;
  const chainNet=onchain*price-admitted*cost-overhead-(attempts?Number(BigInt(capex)*BigInt(admitted)/BigInt(attempts)):capex);
  const outsideNet=net-chainNet;
  cum+=net;if(phase===1)agiNet+=net;
  annual=(t%12?annual:0)+net;ttm+=net-(t>=12?rows[t-12].net:0);
  const asiRatio=t>=c.asi+11?ttm/1.28e20:null;
  const reason=outage?'outage':!P.safe?'risk':!verified?'security':!service?'evaluation':!limits.margin?'margin':rejected?(slots===txCap*c.batch*c.clear?'throughput':'tokens'):Object.keys(limits).find(k=>limits[k]===offered);
  check(stored<=lanes*9e9&&verifications<=lanes*240000&&transactions<=txCap,"service envelope");
  check([cash,buyers,escrow,paid,eco,independent,net,stored,capex].every(Number.isSafeInteger),'unsafe integer '+t);
  check(min(cash,buyers,escrow,opening-opex) >=0 && capex<=allowance && atom.every(x=>x>=0n),'unfunded '+t);
  check(cash+paid+eco+independent+buyers+escrow===6000000000000000+c.capital,'cash '+t);
  check(atom.reduce((a,b)=>a+b)===10n**18n&&cash-c.capital+eco+independent===cum,'conservation '+t);
  rows.push({t,date,phase,event:event.join('|'),reason,frontier,knowledge,intelligence,plants,compute,energy,materials,rights,review,lanes,
    opportunity,addressable:opportunity*rival,rival,price,cost,quality,trust,budget,human:choice[0],ai:choice[1],enterprise:choice[2],willing,
    offered,want,admitted,outside,attempts,accepted,onchain,offchain,disputed,first,last:nextId-1,refund,escrow,buyers,collections,
    variable,securityNeed,securityUSD,restoreUSD,opex,margin,ecosystem,participants,alphaOperating,allowance,capex,matured,wip,capbook,technology,
    ...Object.fromEntries(stock.map((k,i)=>["order_"+k,add[i]])),opening,cash,net,alphaNet,chainNet,outsideNet,cum,agiNet,agiRatio:agiNet/15e15,annual,ttm,asiRatio,asiWB:asiRatio===null?null:ttm/1.18618878739043e20,
    asiCalendar:t%12===11&&t>=c.asi+11?annual/1.28e20:null,unitAtoms,feeAtoms,award,
    ...Object.fromEntries(['frontierAtoms','securityAtoms','ecosystemAtoms','treasuryAtoms','founderAtoms','buyerAtoms','sellerAtoms','feesAtoms','dutyAtoms'].map((k,i)=>[k,String(atom[i])])),
    submitted:ceil(want/(c.batch*c.clear)),instructions,operations,transactions,blocks,rejected,carryIn,priorityServed,backlog,txCap,stored,stores:String(stores),traffic,verifications,latency,
    registered,eligible,owners,n,q,signers:blocks?q:0,risk:P.risk,safe:+P.safe,verified:+verified,gov,available,edition,control});
  trust=max(4000,min(9900,trust+(service&&quality>9000?70:-400)-floor(600*rejected/max(1,want))));
  // Independent controllers respond to previously served demand. No Sybil voting weight.
  const entrants=floor(onchain/12);
  owners+=Math.trunc((max(4,entrants)-owners)/(entrants>owners?4:20));
 }
 return rows;
}
function csv(rows){return [Object.keys(rows[0]).join(','),...rows.map(r=>Object.values(r).join(','))].join('\n')+'\n'}
if(typeof module!=='undefined')module.exports={run,cases,base,csv};
