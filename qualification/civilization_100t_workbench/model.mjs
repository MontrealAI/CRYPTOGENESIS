// Pure BigInt research model shared by the frozen CLI and the local workbench.
const N=100000000000000n, AU=149597870700n, C_LIGHT=299792458n, LIMIT63=(1n<<63n)-1n;
const MINUTE=60n, TICKS=1440, BYTES=65536n, LINK=1000000000n, MAX_RESIDENT=1000000n;
const TRANS={"fund":["unspent","funded"],"grant":["funded","granted"],"use":["granted","use"],"return":["granted","return"],"pay":["use","paid"],"refund":["return","refunded"]};
const STATES=["unspent","funded","granted","use","return","paid","refunded"];
function check(ok,msg){if(!ok)throw Error(msg);}

function min(...a){return a.reduce((x,y)=>x<y?x:y);}

function ceil(n,d){check(n>=0n&&d>0n,"ceil bounds");return (n+d-1n)/d;}

function dec(obj){return JSON.stringify(obj,(_,v)=>typeof v==="bigint"?v.toString():v,2)+"\n";}

function layout(pop,machinePct,rate,capacity,options={}){
  check(pop>0n&&machinePct>=0n&&machinePct<=100n&&rate>0n&&capacity>0n,"invalid layout");
  const m=pop*machinePct/100n, s=pop-m, specs=[["machine",m,rate*MINUTE],["slower",s,1n]];
  let next=0n,domain=0n;const groups=[];
  for(const [kind,count,perMinute] of specs){
    const designSize=min(options.maxResidents??MAX_RESIDENT,capacity*MINUTE/(2n*perMinute));
    const size=options.allowOverload && !designSize ? 1n : designSize;
    if(!count)continue;
    check(size>=1n,"one participant exceeds target operating envelope");
    const full=count/size,tail=count%size;
    for(const [copies,residents] of [[full,size],[tail?1n:0n,tail]]) {
      if(!copies)continue;
      const people=copies*residents;
      groups.push({kind,start:next,end:next+people,domainStart:domain,copies,residents,perMinute});
      next+=people;domain+=copies;
    }
  }
  check(next===pop,"population not fully partitioned");
  return {population:pop,machine:m,slower:s,domains:domain,groups};
}

function location(l,id){
  check(typeof id==="bigint"&&id>=0n&&id<l.population,"participant outside population");
  const g=l.groups.find(x=>x.start<=id&&id<x.end);
  check(!!g,"uncovered identity");
  const offset=id-g.start;
  return {domain:g.domainStart+offset/g.residents,slot:offset%g.residents};
}

function inverse(l,d,slot){
  const g=l.groups.find(x=>x.domainStart<=d&&d<x.domainStart+x.copies);
  check(!!g&&slot>=0n&&slot<g.residents,"invalid domain slot");
  return g.start+(d-g.domainStart)*g.residents+slot;
}

function verifyLayout(l){
  let end=0n,domain=0n,checked=0;
  for(const g of l.groups){
    check(g.start===end&&g.domainStart===domain&&g.end-g.start===g.copies*g.residents,"layout gap or overlap");
    end=g.end;domain+=g.copies;
    for(const id of [g.start,g.end-1n]){const p=location(l,id);check(inverse(l,p.domain,p.slot)===id,"boundary round trip");checked++;}
  }
  check(end===l.population&&domain===l.domains,"layout totals");
  let seed=20261204n;
  for(let i=0;i<4096;i++){seed=(seed*6364136223846793005n+1442695040888963407n)&((1n<<128n)-1n);const id=seed%l.population,p=location(l,id);check(inverse(l,p.domain,p.slot)===id,"sample round trip");checked++;}
  for(const id of [-1n,l.population]){let refused=false;try{location(l,id);}catch{refused=true;}check(refused,"invalid ID admitted");checked++;}
  return checked;
}

function simulateGroup(g,capacity,crossBP,distanceAU,mode,options={}){
  const service=capacity*MINUTE, linkPerTick=(options.linkBits??LINK)*MINUTE/(8n*(options.roundBytes??BYTES));
  const distanceMetres=options.distanceMetres??distanceAU*AU;
  const delay=ceil(2n*distanceMetres,C_LIGHT*MINUTE);
  const cap=service*(options.queueMinutes??6n);
  let waiting=0n,inflight=0n,carry=0n,peak=0n,offered=0n,localDone=0n,localRefused=0n,remoteOffered=0n,remoteAccepted=0n,remoteRefused=0n,remoteDone=0n,offlineLocal=0n;
  let queue=[],idx=0,checks=0,partitionTicks=0;
  for(let t=0;t<(options.horizonMinutes??TICKS);t++){
    const offline=mode==="permanent"?t>=60:mode==="stress"?t>=120&&t<240:false;
    const burst=mode==="stress"&&t>=125&&t<130?8n:1n;
    const arrivals=g.residents*g.perMinute*burst;
    const numerator=arrivals*crossBP+carry,remote=numerator/10000n;carry=numerator%10000n;
    const local=arrivals-remote;
    if(!offline){
      while(idx<queue.length&&queue[idx][0]<=BigInt(t)){const count=queue[idx++][1];inflight-=count;remoteDone+=count;}
    }else partitionTicks++;
    const l=min(local,service);
    const r=min(remote,service-l,cap-waiting-inflight);
    localDone+=l;localRefused+=local-l;remoteAccepted+=r;remoteRefused+=remote-r;
    remoteOffered+=remote;offered+=arrivals;waiting+=r;
    if(offline)offlineLocal+=l;
    else {
      const sent=min(waiting,linkPerTick);
      if(sent){waiting-=sent;inflight+=sent;queue.push([BigInt(t)+delay,sent]);}
    }
    const pending=waiting+inflight;peak=peak>pending?peak:pending;
    check(waiting>=0n&&inflight>=0n&&pending<=cap,"pending bound exceeded");
    check(offered===localDone+localRefused+remoteAccepted+remoteRefused,"lost offered intent");
    check(remoteOffered===remoteAccepted+remoteRefused&&remoteAccepted===remoteDone+pending,"lost/duplicated remote work");
    checks+=3;
  }
  const baseRate=g.residents*g.perMinute,remoteRateNumerator=baseRate*crossBP;
  return {kind:g.kind,copies:g.copies,residents:g.residents,perMinute:g.perMinute,offered,localDone,localRefused,remoteOffered,remoteAccepted,remoteRefused,remoteDone,pending:waiting+inflight,waiting,inflight,peakPending:peak,pendingCap:cap,offlineLocal,partitionTicks,delayMinutes:delay<=BigInt(Number.MAX_SAFE_INTEGER)?Number(delay):delay,linkPerTick,steadyWireHeadroom:remoteRateNumerator<linkPerTick*10000n,checks};
}

function scenario(pop,machinePct,rate,capacity,crossBP,distanceAU,mode,options={}){
  check(crossBP>=0n&&crossBP<=10000n&&(options.distanceMetres??distanceAU*AU)>=0n&&["steady","stress","permanent"].includes(mode),"invalid scenario");
  const l=layout(pop,machinePct,rate,capacity,options);
  const totals={offered:0n,localDone:0n,localRefused:0n,remoteOffered:0n,remoteAccepted:0n,remoteRefused:0n,remoteDone:0n,pending:0n,waiting:0n,inflight:0n,offlineLocal:0n,aggregatePendingCap:0n};
  let checks=0;const groups=[];
  for(const g of l.groups){
    const r=simulateGroup(g,capacity,crossBP,distanceAU,mode,options);groups.push(r);
    for(const k of Object.keys(totals)){totals[k]+=(k==="aggregatePendingCap"?r.pendingCap:r[k])*g.copies;}
    checks+=r.checks;
  }
  const basePerMinute=l.machine*rate*60n+l.slower;
  const horizon=options.horizonMinutes??TICKS;
  const burstMinutes=mode==="stress"?Math.max(0,Math.min(horizon,130)-125):0;
  check(totals.offered===basePerMinute*(BigInt(horizon)+BigInt(burstMinutes)*7n),"analytic workload disagreement");
  check(totals.remoteAccepted===totals.remoteDone+totals.pending&&totals.pending<=totals.aggregatePendingCap,"global flow disagreement");
  checks+=2;
  return {population:pop,machinePct,ratePerMachineSecond:rate,slowerRatePerMinute:1n,assumedDomainCapacityPerSecond:capacity,crossBasisPoints:crossBP,distanceAU:options.distanceMetres===undefined?distanceAU:undefined,mode,baseOfferedPerMinute:basePerMinute,baseOfferedPerDay:basePerMinute*1440n,domains:l.domains,sevenSeatRoleProjection:l.domains*7n,raw512ByteReceiptStoragePerDay:basePerMinute*1440n*512n,commitmentBatches65536PerDayLowerBound:ceil(basePerMinute*1440n,65536n),globalSigned63CounterSaturatesWithinDay:basePerMinute*1440n>LIMIT63,groups,totals,checks};
}

function intervalStep(ranges,N,a,b,action,{online=true,authorized=true,fresh=true}={}){
  check(typeof a==="bigint"&&typeof b==="bigint"&&a>=0n&&b>a&&b<=N,"invalid logical range");
  const t=Object.hasOwn(TRANS,action)?TRANS[action]:undefined;
  if(!t||authorized!==true||fresh!==true||(online!==true&&["grant","pay","refund"].includes(action)))return {ranges,accepted:false,changed:0n};
  const [from,to]=t;
  for(const r of ranges)if(r.a<b&&r.b>a&&r.state!==from&&r.state!==to)return {ranges,accepted:false,changed:0n};
  const out=[];let changed=0n;
  function add(x,y,state){if(y<=x)return;if(out.length&&out[out.length-1].b===x&&out[out.length-1].state===state)out[out.length-1].b=y;else out.push({a:x,b:y,state});}
  for(const r of ranges){
    if(r.b<=a||r.a>=b){add(r.a,r.b,r.state);continue;}
    const lo=r.a>a?r.a:a,hi=r.b<b?r.b:b;
    add(r.a,lo,r.state);add(lo,hi,to);add(hi,r.b,r.state);
    if(r.state===from)changed+=hi-lo;
  }
  return {ranges:out,accepted:true,changed};
}

function balances(ranges,N){
  const counts=Object.fromEntries(STATES.map(s=>[s,0n]));let end=0n;
  for(const r of ranges){check(r.a===end&&r.b>r.a&&STATES.includes(r.state),"noncanonical interval partition");counts[r.state]+=r.b-r.a;end=r.b;}
  const liquid=counts.unspent+counts.refunded,escrow=counts.funded+counts.granted+counts.use+counts.return,recipient=counts.paid;
  check(end===N&&liquid+escrow+recipient===N,"toy principal not conserved");
  return {counts,liquid,escrow,recipient,total:N,segments:ranges.length};
}

function crossModel(pop){
  check(pop%10n===0n,"population must divide into tenths for this scenario");
  let ranges=[{a:0n,b:pop,state:"unspent"}],checks=0;const trace=[];
  function go(action,a,b,opts,expected,changed){const r=intervalStep(ranges,pop,a,b,action,opts);check(r.accepted===expected&&r.changed===changed,"unexpected range disposition: "+action);ranges=r.ranges;const state=balances(ranges,pop);trace.push({action,start:a,end:b,...opts,accepted:r.accepted,changed:r.changed,state});checks+=2;}
  const six=pop*6n/10n,eight=pop*8n/10n,nine=pop*9n/10n;
  go("fund",0n,pop,{},true,pop);
  go("grant",0n,nine,{},true,nine);
  go("grant",nine,pop,{online:false},false,0n);
  go("use",0n,six,{online:false},true,six);
  go("return",six,eight,{online:false},true,eight-six);
  go("return",0n,six,{online:false},false,0n);
  go("pay",0n,six,{online:false},false,0n);
  go("timeout",eight,pop,{online:false},false,0n);
  go("refund",six,eight,{online:false},false,0n);
  go("pay",0n,six,{authorized:false},false,0n);
  go("pay",0n,six,{fresh:false},false,0n);
  go("pay",0n,six,{},true,six);
  go("pay",0n,six,{},true,0n);
  go("refund",six,eight,{},true,eight-six);
  go("refund",six,eight,{},true,0n);
  go("refund",0n,six,{},false,0n);
  go("timeout",eight,pop,{},false,0n);
  const final=balances(ranges,pop);
  check(final.recipient===six&&final.liquid===eight-six&&final.escrow===pop-eight,"final economics mismatch");
  return {scope:"range-compressed toy principal; one unit per logical ID; authorization and durable decisions abstracted; no native SOV or signatures",population:pop,trace,final,checks:checks+1};
}

function differential(){
  const count=1024,limit=BigInt(count);let ranges=[{a:0n,b:limit,state:"unspent"}],ref=Array(count).fill("unspent"),seed=20261204n,checks=0,accepted=0,refused=0,changed=0,retries=0,transitions=0;
  const seen=new Set(["unspent"]),successful=new Set();
  function rnd(n){seed=(seed*6364136223846793005n+1442695040888963407n)&((1n<<64n)-1n);return Number((seed>>32n)%BigInt(n));}
  const ops=[...Object.keys(TRANS),"timeout","invalid"];
  function trial(a,b,op,opts={}){
    const o={online:true,authorized:true,fresh:true,...opts};
    // Explicit per-ID oracle, separate from range partition/update algorithm.
    let from,to,needsLink=false;
    switch(op){case"fund":from="unspent";to="funded";break;case"grant":from="funded";to="granted";needsLink=true;break;case"use":from="granted";to="use";break;case"return":from="granted";to="return";break;case"pay":from="use";to="paid";needsLink=true;break;case"refund":from="return";to="refunded";needsLink=true;break;}
    let accept=Boolean(from&&o.authorized===true&&o.fresh===true&&(!needsLink||o.online===true));
    if(accept)for(let j=a;j<b;j++)if(ref[j]!==from&&ref[j]!==to)accept=false;
    let delta=0n;
    if(accept)for(let j=a;j<b;j++){if(ref[j]===from)delta++;ref[j]=to;}
    const r=intervalStep(ranges,limit,BigInt(a),BigInt(b),op,o);
    check(r.accepted===accept&&r.changed===delta,"explicit oracle mismatch");ranges=r.ranges;
    for(const x of ranges)for(let j=Number(x.a);j<Number(x.b);j++){check(ref[j]===x.state,"individual state differs");seen.add(x.state);}
    balances(ranges,limit);checks+=count+3;transitions++;
    if(accept){accepted++;if(delta){changed++;successful.add(op);}else retries++;}else refused++;
  }
  // Directed coverage of every state, actual transitions, retry and refusal.
  trial(0,800,"fund");trial(0,700,"grant");trial(0,300,"use");trial(300,500,"return");trial(0,200,"pay");trial(300,400,"refund");
  trial(0,200,"pay");trial(300,400,"refund");trial(0,100,"refund");trial(500,600,"timeout",{online:false});trial(200,300,"pay",{online:false});trial(400,500,"refund",{fresh:false});trial(200,300,"pay",{authorized:false});
  for(let i=0;i<3000;i++){
    const a=rnd(count),b=Math.min(count,a+1+(i%2?rnd(23):0)),op=ops[rnd(ops.length)];
    trial(a,b,op,{online:rnd(5)!==0,authorized:rnd(7)!==0,fresh:rnd(11)!==0});
  }
  check(seen.size===STATES.length&&successful.size===Object.keys(TRANS).length&&accepted>0&&refused>0&&changed>0&&retries>0,"vacuous differential coverage");
  return {individualIds:count,directedTransitions:13,randomizedTransitions:3000,transitions,accepted,refused,changedTransitions:changed,idempotentRetries:retries,statesCovered:[...seen].sort(),mutatingOperationsCovered:[...successful].sort(),individualAndControlChecks:checks+1,final:balances(ranges,limit)};
}

function run(){
  let layouts=[],scenarios=[];
  for(const pop of [10n**6n,10n**9n,10n**12n,10n**13n,N,10n**15n,10n**20n]){
    const l=layout(pop,80n,100n,100000n);
    layouts.push({population:pop,domains:l.domains,machine:l.machine,slower:l.slower,checked:verifyLayout(l),groups:l.groups});
    if(pop<=N)scenarios.push(scenario(pop,80n,100n,100000n,100n,1n,"stress"));
  }
  for(const share of [50n,80n,90n,99n])for(const rate of [1n,10n,100n,1000n])for(const cap of [10000n,100000n,1000000n])
    scenarios.push(scenario(N,share,rate,cap,100n,1n,"steady"));
  for(const bp of [10n,100n,1000n])for(const distance of [1n,30n])for(const mode of ["stress","permanent"])
    scenarios.push(scenario(N,80n,100n,100000n,bp,distance,mode));
  const settlements=crossModel(N),oracle=differential();
  return {schema:"sovereign.civilization-100t.population-model.v1",status:"PASS_MODEL_ONLY",scope:"Exact integer cohort workload and symbolic interval accounting. Not actual wallets, validators, consensus, physical deployment, or production capacity.",assumptions:{population:N,allParticipantsActive:true,machineFractionsPct:[50,80,90,99],machineActionsPerSecond:[1,10,100,1000],slowerActionsPerMinute:1,capacityScenariosPerDomain:[10000,100000,1000000],maxResidentsPerDomain:MAX_RESIDENT,normalHeadroom:"50% or greater under uniform demand",tickSeconds:60,horizonMinutes:TICKS,linkBitsPerSecond:LINK,combinedRoundBytes:BYTES,crossBasisPoints:[10,100,1000],oneWayDistanceAU:[1,30],stress:"8x demand for 5 minutes during 120-minute outage; no retry inflation; new work can be refused",permanent:"link down after first hour",model:"Each homogeneous domain uses the same exact recurrence, multiplied by its domain count. Local-first service; no local waiting; finite pending cross queue; combined request+ack bytes charged at launch; acknowledgments only while connected after propagation floor. No destination congestion, topology, retransmission cost, signature, or CPU model."},layoutChecks:layouts.reduce((a,x)=>a+x.checked,0),workloadChecks:scenarios.reduce((a,x)=>a+x.checks,0),layouts,scenarios,settlements,oracle};
}

export { check, dec, run, scenario };

export const WORKBENCH_DEFAULTS = Object.freeze({
  population: "100000000000000", machinePct: "80", rate: "100", capacity: "100000",
  maxResidents: "1000000", crossBP: "100", linkBits: "1000000000", roundBytes: "65536",
  queueMinutes: "6", distance: "1", horizonMinutes: "1440", distanceUnit: "AU", mode: "stress",
});

const INPUT_RANGES = {
  population: [1n], machinePct: [0n, 100n], rate: [1n], capacity: [1n], maxResidents: [1n],
  crossBP: [0n, 10000n], linkBits: [0n], roundBytes: [1n], queueMinutes: [0n], distance: [0n],
  horizonMinutes: [1n, 10080n],
};

export class WorkloadInputError extends Error {
  constructor(field) {
    super(`Invalid workload field: ${field}`);
    this.field = field;
  }
}

export function evaluateWorkload(settings) {
  const quantities = {};
  for (const [field, [minimum, maximum]] of Object.entries(INPUT_RANGES)) {
    const raw = settings[field];
    // Input and duration bounds are local workbench resource limits.
    if (typeof raw !== "string" || !/^(0|[1-9][0-9]{0,127})$/.test(raw)) throw new WorkloadInputError(field);
    const number = BigInt(raw);
    if (number < minimum || (maximum !== undefined && number > maximum)) throw new WorkloadInputError(field);
    quantities[field] = number;
  }
  const { mode, distanceUnit } = settings;
  if (!["AU", "km"].includes(distanceUnit)) throw new WorkloadInputError("distanceUnit");
  if (!["steady", "stress", "permanent"].includes(mode)) throw new WorkloadInputError("mode");
  const { population, machinePct, rate, capacity, maxResidents, crossBP,
    linkBits, roundBytes, queueMinutes, distance, horizonMinutes } = quantities;
  const distanceMetres = distance * (distanceUnit === "AU" ? AU : 1000n);
  const modeled = scenario(population, machinePct, rate, capacity, crossBP, 0n, mode, {
    distanceMetres, maxResidents, linkBits, roundBytes, queueMinutes,
    horizonMinutes: Number(horizonMinutes), allowOverload: true,
  });
  const totals = modeled.totals;
  const admitted = totals.localDone + totals.remoteAccepted;
  const completed = totals.localDone + totals.remoteDone;
  const refused = totals.localRefused + totals.remoteRefused;
  check(totals.offered === admitted + refused && admitted === completed + totals.pending, "workbench accounting disagreement");
  const wireOverload = modeled.groups.some(group =>
    group.residents * group.perMinute * crossBP > group.linkPerTick * 10000n,
  );
  return {
    schema: "sovereign.civilization-100t.workbench.v1",
    evidenceLevel: "PASS_MODEL_ONLY",
    parameters: { ...quantities, distanceUnit, distanceMetres, mode },
    roundTripMinutes: ceil(2n * distanceMetres, C_LIGHT * MINUTE),
    linkLaunchesPerMinutePerDomain: linkBits * MINUTE / (8n * roundBytes),
    offered: totals.offered, admitted, completed, refused, pending: totals.pending,
    declaredServiceComplete: totals.offered === completed,
    wireOverload,
    modeled,
  };
}
