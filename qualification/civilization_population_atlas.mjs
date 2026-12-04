// CIVILIZATION Ω population atlas: dependency-free exact deterministic research model.
import {readFileSync,writeFileSync,statSync} from "node:fs";
const POPS=[1000n,10000n,100000n,1000000n,3000000n,10000000n,100000000n,1000000000n,3000000000n,8000000000n,10000000000n,30000000000n,100000000000n,300000000000n,1000000000000n,3000000000000n,10000000000000n,30000000000000n,100000000000000n];
const STEP=600n,TICKS=288,AU=149597870700n,LIGHT=299792458n,REQ=65536n,ACK=32768n,BASE_CAP=100000n,BASE_LINK=1000000000n;
const FIELDS=["offered","local_done","local_refused","remote_offered","remote_admitted","remote_refused","remote_effects","remote_acknowledged","pending","effect_unacknowledged","offline_local_done","peak_pending","midpoint_pending"];
function need(x,msg){if(!x)throw Error(msg);}

function min(a,b){return a<b?a:b;}

function max(a,b){return a>b?a:b;}

function ceil(a,b){need(a>=0n&&b>0n,"ceil domain");return (a+b-1n)/b;}

function totals(){return Object.fromEntries(FIELDS.map(k=>[k,0n]));}

function spec(P,c){
  const regs=[40n,30n,20n,10n].map(w=>P*w/100n);
  need(regs.reduce((a,b)=>a+b,0n)===P,"population partition");
  const rows=regs.map(pop=>{
    const machines=pop*c.share/100n;
    const base=machines*c.rate*STEP+(pop-machines)*(STEP/60n);
    const floor=ceil(pop,100000n);
    const domains=c.provision==="adaptive"?max(floor,ceil(2n*base,c.cap*STEP)):floor;
    return {pop,machines,base,domains,service:domains*c.cap*STEP,pendingCap:domains*c.cap*3600n};
  });
  const oneWay=Number(max(1n,ceil(c.au*AU,LIGHT*STEP)));
  const links=rows.map((r,i)=>{
    const bytes=min(r.domains,rows[(i+1)%4].domains)*c.link*STEP/8n;
    return {requests:bytes/REQ,acks:bytes/ACK};
  });
  return {rows,links,oneWay};
}

function blocked(c,i,t){return i===0&&(c.mode==="permanent"?t>=6:c.mode==="burst"?t>=12&&t<24:false);}

function mult(c,i,t){return c.mode==="burst"&&i===0&&t>=13&&t<16?8n:1n;}

function scenario(P,c){
  const {rows,links,oneWay}=spec(P,c),acc=totals();
  const E=rows.map(()=>({wait:0n,fwd:0n,recv:0n,ackwait:0n,ackflight:0n,overf:0n,overa:0n,fd:Array(TICKS+oneWay+1).fill(0n),ad:Array(TICKS+oneWay+1).fill(0n),admitted:0n,done:0n,effects:0n}));
  const carry=rows.map(()=>0n);
  let checks=0;
  const pending=e=>e.wait+e.fwd+e.recv+e.ackwait+e.ackflight;
  for(let t=0;t<TICKS;t++){
    for(let i=0;i<4;i++){
      const e=E[i];e.overf+=e.fd[t];e.overa+=e.ad[t];
      if(!blocked(c,i,t)){
        e.fwd-=e.overf;e.recv+=e.overf;e.overf=0n;
        e.ackflight-=e.overa;e.done+=e.overa;acc.remote_acknowledged+=e.overa;e.overa=0n;
      }
    }
    const spare=[],remote=[];
    for(let i=0;i<4;i++){
      const row=rows[i],off=row.base*mult(c,i,t);
      const numerator=off*c.cross+carry[i];const r=numerator/10000n;carry[i]=numerator%10000n;
      const local=off-r,done=min(local,row.service);
      acc.offered+=off;acc.local_done+=done;acc.local_refused+=local-done;acc.remote_offered+=r;
      if(blocked(c,i,t)||blocked(c,(i+3)%4,t))acc.offline_local_done+=done;
      spare[i]=row.service-done;remote[i]=r;
    }
    // Destination work consumes the destination's budget, not the sender's.
    for(let i=0;i<4;i++){
      const e=E[(i+3)%4],n=min(e.recv,spare[i]);e.recv-=n;e.ackwait+=n;e.effects+=n;
      acc.remote_effects+=n;spare[i]-=n;
    }
    for(let i=0;i<4;i++){
      const e=E[i],n=min(remote[i],min(spare[i],rows[i].pendingCap-pending(e)));
      need(n>=0n,"negative admission");
      e.wait+=n;e.admitted+=n;acc.remote_admitted+=n;acc.remote_refused+=remote[i]-n;
      spare[i]-=n;need(spare[i]>=0n,"regional service exceeded");checks++;
      if(!blocked(c,i,t)){
        const send=min(e.wait,links[i].requests);e.wait-=send;e.fwd+=send;e.fd[t+oneWay]+=send;
        const ack=min(e.ackwait,links[i].acks);e.ackwait-=ack;e.ackflight+=ack;e.ad[t+oneWay]+=ack;
      }
      const p=pending(e);
      need([e.wait,e.fwd,e.recv,e.ackwait,e.ackflight].every(v=>v>=0n)&&p<=rows[i].pendingCap,"queue bound");
      need(e.admitted===e.done+p,"edge admission accounting");
      need(e.effects===e.done+e.ackwait+e.ackflight,"economic effect/ack accounting");
      checks+=3;
    }
    const p=E.reduce((s,e)=>s+pending(e),0n);
    acc.peak_pending=max(acc.peak_pending,p);
    if(t===TICKS/2-1)acc.midpoint_pending=p;
    need(acc.offered===acc.local_done+acc.local_refused+acc.remote_admitted+acc.remote_refused,"offered accounting");
    need(acc.remote_offered===acc.remote_admitted+acc.remote_refused&&acc.remote_admitted===acc.remote_acknowledged+p,"global flow");
    checks+=2;
  }
  acc.pending=E.reduce((s,e)=>s+pending(e),0n);
  acc.effect_unacknowledged=E.reduce((s,e)=>s+e.ackwait+e.ackflight,0n);
  const expected=rows.reduce((s,r,i)=>s+r.base*(BigInt(TICKS)+(c.mode==="burst"&&i===0?21n:0n)),0n);
  need(acc.offered===expected,"analytic demand mismatch");checks++;
  if(c.cross===0n){
    let closed=0n;for(let i=0;i<4;i++)for(let t=0;t<TICKS;t++)closed+=min(rows[i].base*mult(c,i,t),rows[i].service);
    need(acc.local_done===closed&&acc.remote_admitted===0n&&acc.pending===0n,"zero-cross closed form");checks++;
  }
  return {population:P,case:c.name,domains:rows.reduce((s,r)=>s+r.domains,0n),machine:rows.reduce((s,r)=>s+r.machines,0n),assumed_service_s:rows.reduce((s,r)=>s+r.domains*c.cap,0n),one_way_steps:oneWay,normal_offered_per_step:rows.reduce((s,r)=>s+r.base,0n),...acc,checks,service_verdict:acc.local_refused+acc.remote_refused?"REFUSALS":acc.pending>acc.midpoint_pending?"BACKLOG_GREW_SECOND_DAY":"NO_REFUSAL_NO_SECOND_DAY_GROWTH"};
}

function cases(){
  let a=[];
  function add(name,share,rate,provision,mode="steady",cross=100n,au=1n,cap=BASE_CAP,link=BASE_LINK){a.push({name,share,rate,provision,mode,cross,au,cap,link});}
  for(const share of [50n,80n,99n])for(const rate of [1n,10n,100n,1000n])for(const provision of ["fixed","adaptive"])add(`${share}pct-${rate}s-${provision}`,share,rate,provision);
  add("ref-burst",80n,100n,"adaptive","burst");
  add("ref-permanent",80n,100n,"adaptive","permanent");
  add("ref-30au-10pct",80n,100n,"adaptive","burst",1000n,30n);
  add("ref-30au-0.1pct",80n,100n,"adaptive","burst",10n,30n);
  add("ref-slow-link",80n,100n,"adaptive","steady",1000n,1n,BASE_CAP,10000000n);
  add("ref-1m-domain",80n,100n,"adaptive","steady",100n,1n,1000000n);
  add("ref-10k-domain",80n,100n,"adaptive","steady",100n,1n,10000n);
  add("extreme-burst",99n,1000n,"adaptive","burst");
  add("extreme-permanent-30au",99n,1000n,"adaptive","permanent",1000n,30n);
  add("extreme-fixed-burst",99n,1000n,"fixed","burst");
  add("zero-cross-fixed",80n,100n,"fixed","steady",0n,0n);
  add("zero-cross-adaptive",80n,100n,"adaptive","burst",0n,0n);
  return a;
}

function tokenOracle(P,c){
  // Explicit individual request objects on the micro network. Independent
  // per-token state transitions, rather than aggregate delay-calendar counts.
  const {rows,links,oneWay}=spec(P,c),a=totals(),all=rows.map(()=>[]);
  const cumulative=rows.map(()=>0n),crossPrior=rows.map(()=>0n);let id=0;
  for(let t=0;t<TICKS;t++){
    for(let i=0;i<4;i++)if(!blocked(c,i,t)){
      for(const k of all[i])if(k.due<=t){
        if(k.state==="F")k.state="R";
        else if(k.state==="A"){k.state="D";a.remote_acknowledged++;}
      }
      all[i]=all[i].filter(k=>k.state!=="D");
    }
    const free=[],rem=[];
    for(let i=0;i<4;i++){
      const count=rows[i].base*mult(c,i,t);cumulative[i]+=count;
      const now=cumulative[i]*c.cross/10000n;const r=now-crossPrior[i];crossPrior[i]=now;
      const local=count-r,done=min(local,rows[i].service);free[i]=rows[i].service-done;rem[i]=r;
      a.offered+=count;a.local_done+=done;a.local_refused+=local-done;a.remote_offered+=r;
      if(blocked(c,i,t)||blocked(c,(i+3)%4,t))a.offline_local_done+=done;
    }
    for(let i=0;i<4;i++)for(const k of all[(i+3)%4])if(k.state==="R"&&free[i]>0n){k.state="K";free[i]--;a.remote_effects++;}
    for(let i=0;i<4;i++){
      let n=min(rem[i],min(free[i],rows[i].pendingCap-BigInt(all[i].length)));
      a.remote_admitted+=n;a.remote_refused+=rem[i]-n;
      for(let j=0n;j<n;j++)all[i].push({id:id++,state:"W",due:0});
      if(!blocked(c,i,t)){
        let r=links[i].requests,k=links[i].acks;
        for(const e of all[i]){
          if(e.state==="W"&&r>0n){e.state="F";e.due=t+oneWay;r--;}
          else if(e.state==="K"&&k>0n){e.state="A";e.due=t+oneWay;k--;}
        }
      }
      need(new Set(all[i].map(k=>k.id)).size===all[i].length,"duplicate token");
    }
    const p=all.reduce((s,r)=>s+BigInt(r.length),0n);a.peak_pending=max(a.peak_pending,p);if(t===TICKS/2-1)a.midpoint_pending=p;
  }
  a.pending=all.reduce((s,r)=>s+BigInt(r.length),0n);a.effect_unacknowledged=all.reduce((s,r)=>s+BigInt(r.filter(k=>["K","A"].includes(k.state)).length),0n);
  const compressed=scenario(P,c);for(const k of FIELDS)need(a[k]===compressed[k],"token oracle mismatch "+c.mode+" "+k);
  return {mode:c.mode,logical_population:P,explicit_remote_requests:id,fields_compared:FIELDS.length,final_pending:a.pending,refused:a.local_refused+a.remote_refused};
}

function mix(x){x=(x^(x>>>16))>>>0;x=Math.imul(x,0x7feb352d)>>>0;x=(x^(x>>>15))>>>0;x=Math.imul(x,0x846ca68b)>>>0;return (x^(x>>>16))>>>0;}

function explicitTrial(n,cross,seed){
  need(n%4===0&&n<=1000000,"explicit local allocation budget");
  const q=n/4,bal=new Uint32Array(n),nonce=new Uint8Array(n),state=new Uint8Array(n),esc=new Uint16Array(n),expected=new Uint8Array(n);
  const initial=i=>16+mix(i+seed*1009)%17;
  function intent(i){
    const h=mix(i+seed*65537),g=mix(i+seed*8191+17);
    return {amount:h%31===0?100:1+h%9,remote:g%100<cross,valid:h%113!==0&&h%127!==0,grant:g%10<8,returning:(g>>>8)%4===0,settle:(g>>>16)%10<6};
  }
  const destLocal=i=>Math.floor(i/q)*q+(i+1)%q;
  const prevLocal=i=>Math.floor(i/q)*q+(i+q-1)%q;
  const destRemote=i=>(i+q)%n;
  const prevRemote=i=>(i+n-q)%n;
  let supply=0,fee=0,controls=0,local=0,funded=0,refused=0,paid=0,returned=0;
  for(let i=0;i<n;i++){bal[i]=initial(i);supply+=bal[i];}
  function submit(i,z){
    if(state[i]!==0||nonce[i]!==0||!z.valid||bal[i]<z.amount+(z.remote?2:1))return false;
    bal[i]-=z.amount+(z.remote?2:1);fee++;nonce[i]++;
    if(z.remote){esc[i]=z.amount+1;state[i]=2;funded++;}
    else {bal[destLocal(i)]+=z.amount;state[i]=1;local++;}
    return true;
  }
  function grant(i){if(state[i]!==2)return false;state[i]=3;return true;}
  function decide(i,back){if(state[i]!==3)return false;state[i]=back?5:4;return true;}
  function close(i,back,online){
    if(!online||state[i]!== (back?5:4))return false;
    const amt=esc[i]-1;need(amt>0,"unbacked close");
    bal[back?i:destRemote(i)]+=amt;fee++;esc[i]=0;state[i]=back?7:6;if(back)returned++;else paid++;return true;
  }
  for(let i=0;i<n;i++){
    const z=intent(i);if(!submit(i,z)){state[i]=8;refused++;}
    if(i%257===0){need(!submit(i,z),"duplicate primary");controls++;}
  }
  let phaseSupply=fee;for(let i=0;i<n;i++)phaseSupply+=bal[i]+esc[i];need(phaseSupply===supply,"funding conservation");
  for(let i=0;i<n;i++)if(state[i]===2){
    const z=intent(i);
    if(z.grant){need(grant(i)&&decide(i,z.returning),"authorized simulated remote disposition");
      need(!close(i,z.returning,false),"settlement during partition");controls++;
      if(i%257===0){need(!decide(i,!z.returning),"conflicting decision");controls++;}
      if(z.settle){need(close(i,z.returning,true),"authorized close");if(i%257===0){need(!close(i,z.returning,true),"duplicate close");controls++;}}
    }else if(i%257===0){need(!close(i,true,true),"timeout-only refund");controls++;}
  }
  // Independent reference: each owner's pre-intent balance is initial plus
  // the earlier local predecessor's accepted credit. No remote effects occur
  // until every primary intent has been offered. Then gather terminal deltas.
  let refFee=0,refSupply=0,pending=0,explicitStates=0;const counts=Array(9).fill(0);
  for(let i=0;i<n;i++){
    const z=intent(i),prev=prevLocal(i);
    const available=initial(i)+(prev<i&&expected[prev]===1?intent(prev).amount:0);
    if(!z.valid||available<z.amount+(z.remote?2:1))expected[i]=8;
    else if(!z.remote)expected[i]=1;
    else if(!z.grant)expected[i]=2;
    else if(z.returning)expected[i]=z.settle?7:5;
    else expected[i]=z.settle?6:4;
  }
  for(let i=0;i<n;i++){
    const z=intent(i),s=expected[i],pl=prevLocal(i),pr=prevRemote(i);
    let b=initial(i)+(expected[pl]===1?intent(pl).amount:0)+(expected[pr]===6?intent(pr).amount:0),e=0,nn=0;
    if(s===1){b-=z.amount+1;refFee++;nn=1;}
    else if(s>=2&&s<=7){b-=z.amount+2;refFee++;nn=1;
      if(s===7)b+=z.amount;
      if(s===6||s===7)refFee++;else{e=z.amount+1;pending++;}
    }
    need(state[i]===s&&bal[i]===b&&nonce[i]===nn&&esc[i]===e,"explicit owner oracle mismatch "+n+" "+i);
    counts[s]++;refSupply+=b+e;explicitStates+=4;
  }
  need(refFee===fee&&refSupply+fee===supply&&local+funded+refused===n&&funded===paid+returned+pending,"explicit monetary/work accounting");
  need(local>0&&funded>0&&refused>0&&paid>0&&returned>0&&pending>0,"vacuous explicit case");
  return {population:n,remote_intents_percent:cross,seed,offered:n,local,funded,refused,paid,refunded:returned,pending,collector_fees:fee,initial_and_final_toy_supply:supply,individual_field_comparisons:explicitStates,negative_controls:controls,state_counts:counts};
}

function run(){
  const cs=cases(),rows=[],explicit=[],micro=[];
  for(const pop of POPS)for(const c of cs)rows.push(scenario(pop,c));
  for(const n of [1000,10000,100000,1000000])for(const cross of [10,50,90])for(const seed of [11,29,71])explicit.push(explicitTrial(n,cross,seed));
  for(const mode of ["steady","burst","permanent"]){
    const c={name:"micro-"+mode,share:0n,rate:1n,provision:"fixed",mode,cross:1000n,au:1n,cap:1n,link:4096n};micro.push(tokenOracle(40n,c));
  }
  // compact rows with an explicit field inventory to retain every adverse result.
  const columns=Object.keys(rows[0]);
  need(rows.length===POPS.length*cs.length&&explicit.length===36&&micro.length===3,"campaign coverage");
  return {schema:"sovereign.population-atlas.v1",status:"PASS_MODEL_ONLY",scope:"Exact integer four-region pooled workload; explicit toy accounts and token oracle. No native signatures, consensus, real wallets, network, sentient minds, measured physical throughput or financial backing.",assumptions:{populations:POPS,region_population_percent:[40,30,20,10],step_seconds:STEP,horizon_steps:TICKS,slower_rate_per_minute:1,request_bytes:REQ,ack_bytes:ACK,one_way_delay:"ceil vacuum propagation to 10-minute ticks; minimum one tick",routing:"unidirectional ring, each edge charges request and reverse ack capacity separately; independent full-duplex assumed",service:"local first, then incoming execution, then new outgoing admission; one service unit for each; assumed identical service cost, regional pooling can hide hotspots",provision:"fixed ceil(residents/100000) or at least enough domains for 50% normal assumed local demand",pending:"one hour of local service per source region; acknowledged effects separated from effects awaiting acknowledgment",burst:"region 0 8x steps 13-15; edge 0 down steps 12-23",permanent:"edge 0 down from step 6; no timeout refunds or retry inflation in workload model",explicit:"every individual balance/nonce/escrow/state materialized through 1M; all primary intents deterministic, simulated authorization, grants before partition, decisions during partition, selective settlement after reconnect; distinct per-owner primary IDs; no actual signatures; no issue/mint of native SOV"},case_definitions:cs,columns,rows:rows.map(x=>columns.map(k=>x[k])),explicit_cases:explicit,micro_token_oracle:micro,summary:{population_count:POPS.length,scenarios:rows.length,explicit_cases:explicit.length,explicit_participant_intents:explicit.reduce((s,r)=>s+r.offered,0),explicit_field_comparisons:explicit.reduce((s,r)=>s+r.individual_field_comparisons,0),explicit_negative_controls:explicit.reduce((s,r)=>s+r.negative_controls,0),flow_checks:rows.reduce((s,r)=>s+r.checks,0),micro_field_comparisons:micro.reduce((s,r)=>s+r.fields_compared,0),cases_with_refusals:rows.filter(r=>r.local_refused+r.remote_refused>0n).length,cases_no_refusal_growing_backlog:rows.filter(r=>r.service_verdict==="BACKLOG_GREW_SECOND_DAY").length}};
}

function serialize(x){return JSON.stringify(x,(_,v)=>typeof v==="bigint"?v.toString():v)+"\n";}
const report=serialize(run());
need(Buffer.byteLength(report)<=1024*1024,"report budget");
const args=process.argv.slice(2);
if(args.length===2&&args[0]==="--verify"){need(statSync(args[1]).size<=1024*1024,"input budget");need(readFileSync(args[1],"utf8")===report,"deterministic report mismatch");console.log("PASS_MODEL_ONLY: population atlas exact replay");}
else if(args.length===2&&args[0]==="--output"){writeFileSync(args[1],report,{flag:"wx"});}
else if(args.length===0)process.stdout.write(report);
else throw Error("usage: node civilization_population_atlas.mjs [--verify FILE | --output NEWFILE]");
