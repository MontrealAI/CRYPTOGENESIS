'use strict';
/* MILLENNIUM Ω × FAST TAKEOFF Ω. Months 1200–11999 only.
   Exact hypothetical USD and independent atom accounts. See METHODS.md.
   Inherited equations come from century/model.js, never patched. */
const {centuryPolicy}=require('./century/games/policy');
const {floor,ceil,min,max,trunc}=Math;
const check=(ok,why)=>{if(!ok)throw Error(why)};
const scenarios={
 fast:{},earlier:{pace:135},slow:{pace:70},noASI:{pace:0,trend:0},interrupted:{scarcity:135,pause:1},
 abundant:{pace:230,trend:540,willingness:2,ore:1.6e12},decline:{pace:25,trend:-90,scarcity:145},
 empty:{trend:0},correlated:{domains:1},loss:{from:'fast',loss:1}
};
const base={pace:100,trend:130,willingness:1,ore:1e12,scarcity:100,pause:0,domains:0,loss:0,
 batch:64,mode:'adaptive',reinvest:85,science:1,orbit:1,repair:1,security:100,grid:100,shock:1,
 purchase:100,delay:1,contest:100,coalition:0};
const assets=['plants','compute','energy','materials','rights','review','lanes','knowledge','orbit'];
const atoms=['frontier','security','ecosystem','treasury','founder','buyer','seller','fees','duty'].map(k=>k+'Atoms');
const extra=['kWh','kg','beneficiaryUSD','orbitW','thermalW','epoch','delegates','scarcity','oreLeft','stress',
'permit','robots','freight','grid','kWhEach','powerCap','supply','order_orbit','buildKg','buildKWh','orbit','research','recheck','renewalUSD',
'ageLoss','batch','customerFund','buyerForecast','riskCost','sample','qualified','release','retirement','governanceUSD','plantCap','gridKWh','factoryKg','failedUSD','effort'];
const blank=Object.fromEntries(extra.map(k=>[k,'']));
function stepOwners(r){
 const want=floor(r.onchain/12);return r.owners+trunc((max(4,want)-r.owners)/(want>r.owners?4:20));
}
function stepTrust(r,good){return max(4000,min(9900,r.trust+(good&&r.quality>9000?70:-400)-floor(600*r.rejected/max(1,r.want))))}
const policyCache=new Map();
function committee(owners,stress,mode){
 const key=owners+'_'+stress+'_'+mode;
 if(!policyCache.has(key))policyCache.set(key,centuryPolicy(owners,stress,mode));
 return policyCache.get(key);
}
function simulate(prefix,changes={},full=true,observe=null,procure=null,at){
 const c={...base,...changes};
 check(prefix.length===1200&&prefix.at(-1).wip===0,'prefix');
 const r=prefix.at(-1);
 let {cash,buyers,escrow,cum,agiNet,annual,ttm,capbook,wip,backlog,gov,edition,control}=r;
 let owners=stepOwners(r),trust=stepTrust(r,r.verified),stores=BigInt(r.stores),nextId=r.last+1;
 let stock=assets.map(k=>r[k]||0),atom=atoms.map(k=>BigInt(r[k])),pending=[],epoch=1,oreLeft=c.ore,qualified=0;
 let paid=0,eco=0,independent=0,attemptNo=0,canRestore=true,repaired=-1,hadLoss=false;
 let out=full?prefix.map(x=>({...x,...blank,beneficiaryUSD:x.accepted*(x.rival-x.price)})):null;
 const ring=prefix.slice(-12).map(r=>r.net);
 const totals={};const measures='collections opex capex accepted onchain attempts transactions disputed chainNet alphaNet net beneficiaryUSD participants ecosystem securityUSD verifications blocks rejected'.split(' ');
 const sums=Object.fromEntries(measures.map(k=>[k,0n]));
 let goodMonths=0,peakN=0,peakOwners=0,exposure=0,peakW=0,lastSale='',peakAccepted=0,firstOrbit='',firstNadir='';
 function tally(x){
  for(const k of measures)sums[k]+=BigInt(k==='beneficiaryUSD'?x.accepted*(x.rival-x.price):x[k]);
  if(x.verified){goodMonths++;exposure+=x.risk/1200}
  peakN=max(peakN,x.n);peakOwners=max(peakOwners,x.owners);peakAccepted=max(peakAccepted,x.accepted);
  if(x.accepted)lastSale=x.date;
  if(x.orbitW&&!firstOrbit)firstOrbit=x.date;
  if(x.orbitW)peakW=max(peakW,x.orbitW);
 }
 for(const row of prefix){paid+=row.opex+row.capex;eco+=row.ecosystem;independent+=row.participants;tally(row)}
 for(let t=1200;t<12000;t++){
  const z=at(t);
  const date=(2027+floor(t/12))+'-'+String(t%12+1).padStart(2,'0'),a=t-1200,year=2027+floor(t/12),event=[];
  const span=(y,m)=>!!c.shock&&year>=y&&t-(y-2027)*12<m;
  const onset=y=>year===y&&t%12===0;
  const opening=cash,refund=escrow;buyers+=refund;escrow=0;
  const phase=r.phase,frontier=r.frontier;
  if(!a)event.push('rollover');
  const wave=span(2187,36),fall=span(2287,6),lost=!!(c.shock&&year>=2287&&(!canRestore||c.loss||!c.repair)),
        breakage=span(2447,60),reviewStop=span(2517,12),shift=span(2627,24),brownout=span(2727,120);
  const interruption=c.pause&&a%1200>=720&&a%1200<840;
  const stress=span(2187,3)||c.coalition?2:(wave||c.domains?1:0);
  const outage=fall||lost||interruption;
  if(onset(2147))event.push('orbit-window');
  if(c.shock&&onset(2187))event.push('partition');
  if(c.shock&&onset(2207))event.push('robotics-shock');
  if(c.shock&&onset(2287)){event.push('archive-loss');hadLoss=true}
  if(c.shock&&onset(2447))event.push('materials-shock');
  if(c.shock&&onset(2517))event.push('evaluator-loss');
  if(c.shock&&onset(2627))event.push('technology-break');
  if(c.shock&&onset(2727))event.push('grid-shock');
  if(onset(2897))event.push('diversion-refused');
  const P=committee(owners,stress,c.mode),{n,q}=P;
  const eligible=owners+floor(owners/4),registered=eligible+floor(eligible/5);
  const scarcity=ceil(c.scarcity*(breakage?170:brownout?140:100)/100);
  const governanceUSD=onset(2327)&&gov>=3?300000:0;
  const riskCost=ceil((n*2600+5700+owners*2+stock[6]*14000+Number((stores+999999999n)/1000000000n)*3)*c.security/100);
  const renewalUSD=epoch<=floor(a/1200)?5000000:0;
  const securityNeed=ceil(riskCost*scarcity/100)+renewalUSD+governanceUSD;
  const verified=z.frame(q)&&P.safe&&!outage&&cash>=securityNeed;
  const securityUSD=verified?securityNeed:0;
  const restoreUSD=c.shock&&onset(2287)&&c.repair&&!c.loss&&cash>=2000000?2000000:0;
  if(c.shock&&onset(2287))canRestore=restoreUSD>0;
  const overhead=securityUSD+restoreUSD;
  if(verified){
   if(hadLoss){event.push('archive-restored');hadLoss=false}
   if(renewalUSD){epoch++;event.push('proof-renewal')}
   if(onset(2217))event.push('device-recovery');
   if(onset(2257))event.push('validator-fenced');
   if(onset(2327)&&gov>=3){gov-=2;event.push('two-vacancies')}
   else if(gov===1&&year>=2327&&c.repair){gov=3;repaired=t;event.push('roster-repaired')}
   else if(repaired>=0&&t>repaired){repaired=-1;event.push('fresh-vote')}
   if(onset(2527))event.push('evaluator-replaced');
   if(onset(2827)){control++;event.push('succession-assumed')}
  }
  const available=gov-(gov&&repaired===t?1:0),delegates=available>=3&&verified?available:0;
  const permit=+(delegates>=3&&!reviewStop&&!shift);
  const service=verified&&!reviewStop&&!shift&&!(gov&&available<3);
  let matured=0,failedUSD=0,release=0;
  const keep=[];
  for(const p of pending){
   if(p.due>t||!permit){keep.push(p);continue}
   // A failed recheck retires the prepaid cost without creating assets.
   wip-=p.cost;
   if(p.reject){failedUSD+=p.cost;event.push('proof-refused');continue}
   matured+=p.cost;capbook+=p.cost;
   for(let i=0;i<stock.length;i++)stock[i]+=p.add[i];
   if(p.add[7]){qualified++;release=1;edition++;event.push('capability-proved')}
   if(p.add[8]&&stock[8]===p.add[8])event.push('orbit-online');
  }
  pending=keep;
  // Annual proportional retirement, floor-sized fractions stay in service.
  let ageLoss=0,retirement=0;
  if(a>0&&t%12===0)for(const i of [0,1,2,3,4,5,6,8]){
   let loss=floor(stock[i]/(i===6?60:i===8?40:30));stock[i]-=loss;
   if(i===2)ageLoss=loss;if(i===8)retirement=loss;
  }
  const [plants,compute,energy,materials,rights,review,lanes,knowledge,orbit]=stock;
  const intelligence=frontier+knowledge;
  const orbitW=orbit*1500,thermalW=orbit*8166;
  const research=floor(c.pace*a/(a+1800));
  // Saturating opportunity, pressure on price, and funded buyer reservations.
  const technologyScale=100+min(160,qualified*4);
  const opportunity=z.opportunity(max(0,floor(at.unscaledOpportunity*(100+c.trend*a/(a+3200))*technologyScale/10000)));
  const rival=ceil((5000+(r.rival-5000)*900/(900+a))*c.contest/100);
  const price=max(1,rival-min(1000,floor(rival/10)));
  const quality=min(9950,r.quality+qualified*3);
  const learning=100+qualified*7;
  const effort=ceil((3000+(r.cost-3000)*750/(750+a))*100/learning);
  const B=c.elastic&&c.wait?64:c.batch;
  const delayCharge=(c.wait||0)*max(0,ceil(B/64)-1);
  const cost=z.cost(ceil((effort+600)*scarcity/100)+delayCharge);
  const customerFund=floor(buyers*c.willingness/4800),buyerForecast=floor(customerFund*c.purchase/100);
  const budget=min(buyers,z.demand(buyerForecast),opportunity*75000);
  const choice=[20,35,45].map((weight,i)=>price<=[rival+2000,rival-500,rival][i]&&quality>=[8500,8800,9200][i]?
    min(floor(opportunity*weight/100),z.demand(floor(opportunity*weight/100*trust/10000))):0);
  const willing=min(choice.reduce((x,y)=>x+y,0),floor(budget/price));
  const unitAtoms=1000,feeAtoms=9,per=unitAtoms+feeAtoms;
  const certBytes=81724+max(0,q-3)*27239;
  function lanesFor(T){
   return max(ceil(T*(128+n)/6400000),ceil((2*T*B+2*ceil(T/64)*(q+2))/240000),
     ceil((T*(480+128*B)+ceil(T/64)*certBytes)/9e9));
  }
  let lo=0,hi=ceil(lanes*6400000/(128+n));
  while(lo<hi){const mid=ceil((lo+hi)/2);if(lanesFor(mid)<=lanes)lo=mid;else hi=mid-1}
  const txCap=verified?lo:0,plantCap=z.plant(plants*10);
  const kWhEach=z.energyNeeded(ceil(100000/(100+qualified*2)));
  const grid=floor(energy*(brownout?30:100)*c.grid/10000);
  const gridKWh=grid*1000,powerCap=floor((gridKWh+orbit*1000)*998/(1000*kWhEach));
  const robots=floor(plantCap*(span(2207,12)?30:103)/100),freight=floor(materials*(span(2447,12)?20:breakage?60:110)/100);
  const supply=floor(materials*(breakage?55:100)/100);
  const limits={customers:willing,plant:plantCap,compute:z.compute(compute*intelligence),energy:outage?0:powerCap,
    materials:min(supply,floor(oreLeft/2)),robots,freight,rights,evaluation:service?review:0,
    liquidity:floor((cash-overhead)/cost),margin:floor(price*quality/10000)>cost?Number.MAX_SAFE_INTEGER:0};
  const offered=min(...Object.values(limits)),want=floor(offered*8/10),outside=offered-want;
  const slots=min(Number(atom[5]/BigInt(per)),txCap*B);
  const admitted=min(want,slots),rejected=want-admitted;
  const carryIn=min(backlog,want),priorityServed=min(carryIn,admitted);backlog=min(rejected,ceil(want/3));
  const attempts=admitted+outside,onchain=floor(admitted*quality/10000),offchain=floor(outside*quality/10000),accepted=onchain+offchain;
  const disputed=attempts-accepted,collections=accepted*price;
  escrow=disputed*price;buyers-=escrow+collections;
  const first=nextId;nextId+=attempts;
  const instructions=onchain,operations=onchain,transactions=ceil(operations/B),blocks=ceil(transactions/64);
  const stored=transactions*480+instructions*128+blocks*certBytes,traffic=String(BigInt(stored)*BigInt(n+3));
  const verifications=2*instructions+2*blocks*(q+2);
  stores+=BigInt(stored);
  const latency=onchain?2+ceil(n/20)+ceil(30*(admitted+carryIn)/max(1,slots)):0;
  atom[5]-=BigInt(onchain*per);atom[6]+=BigInt(onchain*unitAtoms);atom[7]+=BigInt(onchain*feeAtoms);
  const award=verified?min(Number(atom[1]/1000000n),n+3)*1000000:0;
  atom[1]-=BigInt(award);atom[8]+=BigInt(award);
  const variable=attempts*cost,opex=variable+overhead,margin=collections-opex;
  const ecosystem=floor(max(0,margin)/20),participants=floor(max(0,margin)/10),alphaOperating=margin-ecosystem-participants;
  paid+=opex;eco+=ecosystem;independent+=participants;cash+=alphaOperating;
  // Pay on order. Six-month local construction, ten-year orbital logistics.
  const pipe=stock.map((_,i)=>pending.reduce((s,p)=>s+p.add[i],0));
  const target=min(willing,ceil(attempts*1.25)+200);
  const expected=max(0,floor(price*quality/10000)-cost);
  const allowance=permit?max(0,min(cash-opex,floor(alphaOperating*c.reinvest/100))):0;
  const factoryKg=min(oreLeft-2*attempts,floor(min(freight,robots)*0.10),floor((gridKWh+orbit*1000-attempts*kWhEach)/20));
  const plantQuote=max(0,z.plantsNeeded(target)-plants-pipe[0]);
  const gate=procure?procure(t,plantQuote,{
   cash,earned:max(0,alphaOperating),protected:opex,cost:150000,materials:floor(factoryKg/20),staff:robots,
   sites:permit,energy:powerCap,compute:z.compute(compute*intelligence),orders:willing,slots:plantCap+pipe[0]*10,
   margin_floor:expected,life:min(60,max(0,12000-t-6*c.delay)),stop:!permit}):plantQuote;
  let capex=0,buildKg=0,technology='hold',recheck=0;
  const order=stock.map(()=>0);
  function commit(add,amount,mass,lag,reject=false){
   check(t+lag<12000&&amount+capex<=allowance&&mass+buildKg<=factoryKg,'order');
   if(!amount)return;
   pending.push({add,cost:amount,due:t+lag,reject});wip+=amount;capex+=amount;buildKg+=mass;
   add.forEach((x,i)=>order[i]+=x);
  }
  if(allowance>0&&t+6*c.delay<12000){
   const quotes=[900000000+attempts*200,700000000+attempts*220,1200000000+attempts*185];
   const quote=min(...quotes);
   const months=180*c.delay;
   if(c.science&&research>qualified*3&&!pipe[7]&&quote<=allowance/3&&factoryKg>=1000&&
       t+months+60<12000&&60*attempts*z.cost(floor(effort*7/(learning+7)))>quote){
    technology=['invent','partner','acquire'][quotes.indexOf(quote)];
    attemptNo++;recheck=attemptNo%5===0?2:1;
    commit([0,0,0,0,0,0,0,1,0],quote,1000,months,recheck===2);
   }
   const demandEnergy=ceil(target*kWhEach/1000);
   const gridLimit=floor(r.energy*1.10);
   const goals=[z.plantsNeeded(target),z.computeNeeded(target,intelligence),min(demandEnergy,gridLimit),target,target,target,
      lanesFor(ceil(target*0.8/B)),0,0];
   const add=goals.map((x,i)=>max(0,x-stock[i]-pipe[i]));
   add[0]=gate;
   const prices=[150000,6000,7200,4800,2800,5000,2800000,0,0];
   const masses=[20,1,2,1,0,1,100,0,0];
   const dot=(x,m)=>x.reduce((s,v,i)=>s+v*m[i],0);
   const raw=dot(add,prices),mass=dot(add,masses);
   const benefit=60*max(0,target-attempts)*expected;
   const fraction=raw&&benefit>raw?min(1,(allowance-capex)/raw,mass?(factoryKg-buildKg)/mass:1):0;
   const bundle=add.map(x=>floor(x*fraction));
   commit(bundle,dot(bundle,prices),dot(bundle,masses),6*c.delay);
   // Off-world additions require proven techniques, a local thermal sink and consent.
   const lag=120*c.delay;
   if(c.orbit&&qualified>=1&&year>=2147&&t+lag+60<12000&&60*expected>14000){
    const count=min(max(0,demandEnergy-gridLimit-orbit-pipe[8]),floor((allowance-capex)/14000),
      floor((factoryKg-buildKg)/14),floor(freight/1400));
    if(count)commit([0,0,0,0,0,0,0,0,count],count*14000,count*14,lag);
   }
  }
  const buildKWh=buildKg*20,kg=2*attempts+buildKg,kWh=attempts*kWhEach+buildKWh;
  oreLeft-=kg;cash-=capex;paid+=capex;
  const net=margin-capex,alphaNet=alphaOperating-capex;
  const chainNet=onchain*price-admitted*cost-overhead-(attempts?Number(BigInt(capex)*BigInt(admitted)/BigInt(attempts)):capex);
  const outsideNet=net-chainNet;
  cum+=net;if(phase===1)agiNet+=net;
  annual=(t%12?annual:0)+net;ttm+=net-ring[t%12];ring[t%12]=net;
  const asiRatio=phase===2?ttm/1.28e20:null;
  const reason=outage?'outage':!P.safe?'risk':!verified?'security':!service?'evaluation':!limits.margin?'margin':rejected?(slots===txCap*B?'throughput':'tokens'):Object.keys(limits).find(k=>limits[k]===offered);
  check(stored<=lanes*9e9&&verifications<=lanes*240000&&transactions<=txCap,'service envelope');
  check([cash,buyers,escrow,paid,eco,independent,net,stored,capex,cum,annual,ttm].every(Number.isSafeInteger),'unsafe integer '+t);
  check(min(cash,buyers,escrow,opening-opex,oreLeft,wip)>=0&&capex<=allowance&&atom.every(x=>x>=0n),'unfunded '+t);
  check(cash+paid+eco+independent+buyers+escrow===6000001000000000,'cash '+t);
  check(atom.reduce((a,b)=>a+b)===10n**18n&&cash-1000000000+eco+independent===cum,'conservation '+t);
  check(kg<=2*attempts+factoryKg&&kWh<=gridKWh+orbit*1000,'resource limits');
  let x={t,date,phase,event:event.join('|'),reason,frontier,knowledge,intelligence,plants,compute,energy,materials,rights,review,lanes,
    opportunity,addressable:opportunity*rival,rival,price,cost,quality,trust,budget,human:choice[0],ai:choice[1],enterprise:choice[2],willing,
    offered,want,admitted,outside,attempts,accepted,onchain,offchain,disputed,first,last:nextId-1,refund,escrow,buyers,collections,
    variable,securityNeed,securityUSD,restoreUSD,opex,margin,ecosystem,participants,alphaOperating,allowance,capex,matured,wip,capbook,technology,
    order_plants:order[0],order_compute:order[1],order_energy:order[2],order_materials:order[3],order_rights:order[4],order_review:order[5],order_lanes:order[6],order_knowledge:order[7],
    opening,cash,net,alphaNet,chainNet,outsideNet,cum,agiNet,agiRatio:agiNet/15e15,annual,ttm,asiRatio,asiWB:asiRatio===null?null:ttm/1.18618878739043e20,
    asiCalendar:t%12===11&&asiRatio!==null?annual/1.28e20:null,unitAtoms,feeAtoms,award};
  if(full){
   x={...x,frontierAtoms:String(atom[0]),securityAtoms:String(atom[1]),ecosystemAtoms:String(atom[2]),treasuryAtoms:String(atom[3]),founderAtoms:String(atom[4]),buyerAtoms:String(atom[5]),sellerAtoms:String(atom[6]),feesAtoms:String(atom[7]),dutyAtoms:String(atom[8]),submitted:ceil(want/B),instructions,operations,transactions,blocks,rejected,carryIn,priorityServed,backlog,txCap,stored,stores:String(stores),traffic,verifications,latency,
    registered,eligible,owners,n,q,signers:blocks?q:0,risk:P.risk,safe:+P.safe,verified:+verified,gov,available,edition,control,
    kWh,kg,beneficiaryUSD:accepted*(rival-price),orbitW,thermalW,epoch,delegates,scarcity,oreLeft,stress,permit,robots,freight,grid,kWhEach,powerCap,supply,
    order_orbit:order[8],buildKg,buildKWh,orbit,research,recheck,renewalUSD,ageLoss,batch:B,customerFund,buyerForecast,riskCost,sample:verified?t+1:0,
    qualified,release,retirement,governanceUSD,plantCap,gridKWh,factoryKg,failedUSD,effort};
   out.push(x);
  }else Object.assign(x,{instructions,transactions,blocks,rejected,verifications,owners,n,risk:P.risk,verified,orbitW});
  if(observe)observe(x);
  tally(x);
  owners=stepOwners(x);trust=stepTrust(x,service);
 }
 check(BigInt(cum)===sums.net&&exposure<=1e-5,'aggregate');
 for(const key of measures)totals[key]=String(sums[key]);
 Object.assign(totals,{goodMonths,peakN,peakOwners,exposure,peakW,firstOrbit,peakAccepted,lastSale,cash,escrow,wip,oreLeft,qualified,ttm,buyersAfterRefund:buyers+escrow});
 return {out,totals};
}
module.exports={simulate,base,scenarios};
