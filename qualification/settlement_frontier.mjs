// Exact integer settlement-frontier transport and accounting models.
import {readFileSync,writeFileSync,statSync} from "node:fs";
const POPS=[1000n,10000n,100000n,1000000n,3000000n,10000000n,100000000n,1000000000n,3000000000n,8000000000n,10000000000n,30000000000n,100000000000n,300000000000n,1000000000000n,3000000000000n,10000000000000n,30000000000000n,100000000000000n];
const STEP=600n,AU=149597870700n,C=299792458n,CAP=100000n,LINK=100000000n;
const profiles=[{name:"individual",req:512n,ack:128n,batch:1n,header:24576n},{name:"batched",req:512n,ack:128n,batch:256n,header:24576n},{name:"compact-batch-control",req:128n,ack:32n,batch:1024n,header:4096n}];
const FIELDS=["offered","local","local_refused","remote_offered","admitted","remote_refused","effects","acknowledged","pending","effect_unacknowledged","request_wire","ack_wire","peak_pending","day1_pending","mid_pending","max_edge_util_bp"];
function need(x,m){if(!x)throw Error(m);}

function min(a,b){return a<b?a:b;}

function max(a,b){return a>b?a:b;}

function ceil(a,b){need(a>=0n&&b>0n,"invalid ceil");return (a+b-1n)/b;}

function bytes(n,payload,header,batch){return n*payload+ceil(n,batch)*header;}

function fit(wait,budget,payload,p){
  if(wait===0n||budget<payload+p.header)return 0n;
  const full=p.batch*payload+p.header;
  const q=budget/full,r=budget%full;
  const rest=r>p.header?min(p.batch,(r-p.header)/payload):0n;
  return min(wait,q*p.batch+rest);
}

function conditions(name){
  if(name==="zero")return {name,cross:0n,au:0n};
  return {name,cross:name==="correlated30au"?1000n:100n,au:name==="correlated30au"?30n:1n};
}

function outage(c,i,t){
  return c.name==="permanent"?i===0&&t>=6:c.name==="burst"?i===0&&t>=12&&t<24:c.name==="correlated30au"?(i===0||i===2)&&t>=12&&t<156:false;
}

function burst(c,i,t){
  return (c.name==="burst"&&i===0||c.name==="correlated30au"&&(i===0||i===2))&&t>=13&&t<16?8n:1n;
}

function config(P,share,rate,c){
  const rs=[40n,30n,20n,10n].map(w=>{
    const pop=P*w/100n,m=pop*share/100n;
    const d=m*rate*STEP+(pop-m)*10n,domains=max(ceil(pop,100000n),ceil(2n*d,CAP*STEP));
    return {pop,m,d,domains,service:domains*CAP*STEP,pending:domains*CAP*3600n};
  });
  need(rs.reduce((s,r)=>s+r.pop,0n)===P&&rs.reduce((s,r)=>s+r.m,0n)===P*share/100n,"participant partition");
  return {rs,links:rs.map((r,i)=>min(r.domains,rs[(i+1)%4].domains)*LINK*STEP/8n),delay:Number(max(1n,ceil(c.au*AU,C*STEP)))};
}

function scenario(P,share,rate,p,c,days){
  const ticks=days*144,{rs,links,delay}=config(P,share,rate,c);
  const a=Object.fromEntries(FIELDS.map(k=>[k,0n]));
  const es=rs.map(()=>({wait:0n,fwd:0n,ready:0n,ackwait:0n,ackflight:0n,overf:0n,overa:0n,fd:Array(ticks+delay+1).fill(0n),ad:Array(ticks+delay+1).fill(0n),admit:0n,done:0n,effect:0n,carry:0n}));
  const pend=e=>e.wait+e.fwd+e.ready+e.ackwait+e.ackflight;
  let checks=0;
  for(let t=0;t<ticks;t++){
    for(let i=0;i<4;i++){
      const e=es[i];e.overf+=e.fd[t];e.overa+=e.ad[t];
      if(!outage(c,i,t)){e.fwd-=e.overf;e.ready+=e.overf;e.overf=0n;e.ackflight-=e.overa;e.done+=e.overa;a.acknowledged+=e.overa;e.overa=0n;}
    }
    const spare=[],remote=[];
    for(let i=0;i<4;i++){
      const e=es[i],off=rs[i].d*burst(c,i,t),num=off*c.cross+e.carry,r=num/10000n;
      e.carry=num%10000n;const l=off-r,d=min(l,rs[i].service);
      a.offered+=off;a.local+=d;a.local_refused+=l-d;a.remote_offered+=r;remote[i]=r;spare[i]=rs[i].service-d;
    }
    // Incoming execution consumes destination service. New outgoing admissions
    // consume source service. Both profiles share the same endpoint semantics.
    for(let i=0;i<4;i++){
      const e=es[(i+3)%4],n=min(e.ready,spare[i]);e.ready-=n;e.ackwait+=n;e.effect+=n;a.effects+=n;spare[i]-=n;
    }
    for(let i=0;i<4;i++){
      const e=es[i],n=min(remote[i],min(spare[i],rs[i].pending-pend(e)));
      need(n>=0n,"negative admission");e.wait+=n;e.admit+=n;a.admitted+=n;a.remote_refused+=remote[i]-n;spare[i]-=n;
      let used=0n;
      if(!outage(c,i,t)){
        // One shared byte budget, acknowledgment priority; no free return path.
        const k=fit(e.ackwait,links[i],p.ack,p),kb=bytes(k,p.ack,p.header,p.batch);
        e.ackwait-=k;e.ackflight+=k;e.ad[t+delay]+=k;a.ack_wire+=kb;
        const s=fit(e.wait,links[i]-kb,p.req,p),sb=bytes(s,p.req,p.header,p.batch);
        e.wait-=s;e.fwd+=s;e.fd[t+delay]+=s;a.request_wire+=sb;used=kb+sb;
        need(s===0n||sb>0n,"uncharged request");need(k===0n||kb>0n,"uncharged acknowledgement");
        need(s===e.wait+s||bytes(s+1n,p.req,p.header,p.batch)>links[i]-kb,"request not maximal");
        need(k===e.ackwait+k||bytes(k+1n,p.ack,p.header,p.batch)>links[i],"ack not maximal");checks+=4;
      } else {need(used===0n,"blocked transmission");checks++;}
      a.max_edge_util_bp=max(a.max_edge_util_bp,used*10000n/links[i]);
      need(used<=links[i]&&spare[i]>=0n,"resource budget");
      need([e.wait,e.fwd,e.ready,e.ackwait,e.ackflight].every(x=>x>=0n)&&pend(e)<=rs[i].pending,"queue envelope");
      need(e.admit===e.done+pend(e)&&e.effect===e.done+e.ackwait+e.ackflight,"edge accounting");checks+=3;
    }
    const pending=es.reduce((s,e)=>s+pend(e),0n);a.peak_pending=max(a.peak_pending,pending);
    if(t===143)a.day1_pending=pending;if(t===Math.floor(ticks/2)-1)a.mid_pending=pending;
    need(a.offered===a.local+a.local_refused+a.admitted+a.remote_refused,"offered flow");
    need(a.remote_offered===a.admitted+a.remote_refused&&a.admitted===a.acknowledged+pending,"remote flow");checks+=2;
  }
  a.pending=es.reduce((s,e)=>s+pend(e),0n);a.effect_unacknowledged=es.reduce((s,e)=>s+e.ackwait+e.ackflight,0n);
  const expected=rs.reduce((s,r,i)=>s+r.d*(BigInt(ticks)+((c.name==="burst"&&i===0||c.name==="correlated30au"&&(i===0||i===2))?21n:0n)),0n);
  need(a.offered===expected,"analytic demand mismatch");checks++;
  if(c.cross===0n){need(a.local===rs.reduce((s,r)=>s+min(r.d,r.service)*BigInt(ticks),0n)&&a.admitted===0n&&a.pending===0n,"zero-cross closed form");checks++;}
  return {P,share,rate,profile:p.name,condition:c.name,days,domains:rs.reduce((s,r)=>s+r.domains,0n),normal_offered_per_tick:rs.reduce((s,r)=>s+r.d,0n),delay,...a,checks,verdict:a.local_refused+a.remote_refused>0n?"REFUSALS":a.pending>a.mid_pending?"GROWING_PENDING":"NO_REFUSAL_NO_SECOND_HALF_GROWTH"};
}

function mix(x){x=(x^(x>>>16))>>>0;x=Math.imul(x,0x7feb352d)>>>0;x=(x^(x>>>15))>>>0;x=Math.imul(x,0x846ca68b)>>>0;return (x^(x>>>16))>>>0;}

function intent(id,seed,cross){
  const a=mix(id+seed*65537),b=mix(id+seed*8191+19);
  return [a%31===0?100:1+a%9,b%100<cross,a%113!==0&&a%127!==0];
}

function explicit(n,cross,seed){
  need(n%4===0&&n<=1000000,"explicit budget");
  const epochs=3,q=n/4,slots=epochs*n;
  const make=()=>({b:new Uint32Array(n),nonce:new Uint8Array(n),state:new Uint8Array(slots),esc:new Uint16Array(slots),fees:0});
  const batch=make(),ref=make(),credits=new Uint32Array(n);
  let supply=0,checks=0,comparisons=0,controls=0,local=0,funded=0,refused=0,paid=0,returned=0;
  for(let i=0;i<n;i++){const x=16+mix(i+seed*1009)%17;batch.b[i]=ref.b[i]=x;supply+=x;}
  const dest=(i,r)=>r?(i+q)%n:Math.floor(i/q)*q+(i+1)%q;
  // State: 0 unused, 1 local done, 2 funded, 3 pay decision,
  // 4 return decision, 5 paid, 6 returned, 7 refused.
  function submit(id){
    const i=id%n,[a,r,valid]=intent(id,seed,cross),debit=a+(r?2:1);
    if(batch.state[id]!==0||!valid||batch.b[i]<debit)return false;
    batch.b[i]-=debit;batch.nonce[i]++;batch.fees++;
    if(r){batch.state[id]=2;batch.esc[id]=a+1;funded++;}
    else{batch.state[id]=1;credits[dest(i,false)]+=a;local++;}
    return true;
  }
  function decide(id,back){
    if(batch.state[id]!==2)return false;
    batch.state[id]=back?4:3;return true;
  }
  function close(id,back,online){
    if(!online||batch.state[id]!== (back?4:3))return false;
    const a=batch.esc[id]-1;need(a>0,"unbacked close");
    credits[back?id%n:dest(id%n,true)]+=a;batch.fees++;batch.esc[id]=0;batch.state[id]=back?6:5;
    if(back)returned++;else paid++;return true;
  }
  for(let e=0;e<epochs;e++){
    const start=e*n,end=start+n;
    credits.fill(0);
    // One new intent per owner/epoch. Freeze all debits before any credit.
    for(let id=start;id<end;id++){
      if(!submit(id)){batch.state[id]=7;refused++;}
      if(id%257===0){need(!submit(id),"duplicate intent");controls++;}
    }
    // Independent reference applies reserves first and individual credits later.
    for(let id=start;id<end;id++){
      const i=id%n,[amount,remote,authorized]=intent(id,seed,cross);
      const available=ref.b[i],cost=amount+(remote?2:1);
      if(!authorized||available<cost){ref.state[id]=7;continue;}
      ref.b[i]=available-cost;ref.nonce[i]+=1;ref.fees+=1;
      if(remote){ref.state[id]=2;ref.esc[id]=amount+1;}else ref.state[id]=1;
    }
    for(let id=start;id<end;id++)if(ref.state[id]===1){const [amount]=intent(id,seed,cross);ref.b[dest(id%n,false)]+=amount;}
    for(let i=0;i<n;i++)batch.b[i]+=credits[i];
    credits.fill(0);
    // Independently resolve old and new obligations. Deterministic eligibility
    // represents grant/decision delivery and link recovery, not real authority.
    for(let id=0;id<end;id++){
      const h=mix(id+seed*271+e*104729+313);
      if(batch.state[id]===2&&h%10<8){const back=(h>>>8)%4===0;need(decide(id,back),"decision");checks++;
        if(id%257===0){need(!decide(id,!back),"conflicting decision");controls++;}
      }
      if(batch.state[id]===3||batch.state[id]===4){
        const back=batch.state[id]===4;
        if(id%257===0){need(!close(id,back,false)&&!close(id,!back,true),"partition/opposite effect");controls+=2;}
        if((h>>>16)%10<6){need(close(id,back,true),"settlement");checks++;
          if(id%257===0){need(!close(id,back,true),"duplicate settlement");controls++;}
        }
      }else if(batch.state[id]===2&&id%257===0){need(!close(id,true,true),"timeout refund");controls++;}
    }
    // Reference has no grouped credits, no calls into producer lifecycle.
    for(let id=0;id<end;id++){
      const h=mix(id+seed*271+e*104729+313);let s=ref.state[id];
      if(s===2&&h%10<8){s=(h>>>8)%4===0?4:3;ref.state[id]=s;}
      if((s===3||s===4)&&(h>>>16)%10<6){
        const amount=ref.esc[id]-1,i=id%n,to=s===4?i:dest(i,true);
        need(amount>0,"reference unfunded");ref.b[to]+=amount;ref.fees++;ref.esc[id]=0;ref.state[id]=s===4?6:5;
      }
    }
    for(let i=0;i<n;i++)batch.b[i]+=credits[i];
    let observed=batch.fees,reference=ref.fees;
    for(let i=0;i<n;i++){need(batch.b[i]===ref.b[i]&&batch.nonce[i]===ref.nonce[i],"holder mismatch");observed+=batch.b[i];reference+=ref.b[i];comparisons+=2;}
    for(let id=0;id<end;id++){need(batch.state[id]===ref.state[id]&&batch.esc[id]===ref.esc[id],"obligation mismatch");observed+=batch.esc[id];reference+=ref.esc[id];comparisons+=2;}
    need(observed===supply&&reference===supply&&batch.fees===ref.fees,"supply/fee mismatch");checks++;
  }
  let pending=0,locked=0;const counts=Array(8).fill(0);
  for(let id=0;id<slots;id++){const s=batch.state[id];counts[s]++;if(s>=2&&s<=4){pending++;locked+=batch.esc[id];}else need(batch.esc[id]===0,"terminal escrow");}
  need(local+funded+refused===slots&&funded===paid+returned+pending&&counts[0]===0,"terminal flow");
  need(local>0&&refused>0&&paid>0&&returned>0&&pending>0,"vacuous trial");
  return {n,cross,seed,epochs,intents:slots,local,funded,refused,paid,returned,pending,locked,fees:batch.fees,supply,comparisons,controls,checks,state_counts:counts};
}

function fitOracle(){
  // Exhaustive small frame schedules, independent enumeration of affordable item counts.
  let comparisons=0;for(const b of [1n,3n,8n])for(const h of [0n,5n,17n])for(const p of [1n,2n,7n]){
    const profile={batch:b,header:h};
    for(let budget=0n;budget<=75n;budget++)for(let wait=0n;wait<=23n;wait++){
      let expected=0n;for(let n=0n;n<=wait;n++){let frames=0n;for(let i=0n;i<n;i+=b)frames++;if(n*p+frames*h<=budget)expected=n;}
      const got=fit(wait,budget,p,profile);need(got===expected,"frame-fit oracle mismatch");comparisons++;
    }
  }return comparisons;
}

function run(){
  const rows=[],controls=[],individual=[];
  for(const P of POPS){
    for(const [share,rate] of [[50n,10n],[80n,100n],[99n,1000n]]){
      for(const p of profiles)for(const name of ["normal","burst","correlated30au","permanent"]){
        rows.push(scenario(P,share,rate,p,conditions(name),7));
        if([1000000n,1000000000n,10000000000n,1000000000000n,100000000000000n].includes(P))rows.push(scenario(P,share,rate,p,conditions(name),30));
      }
      controls.push(scenario(P,share,rate,profiles[0],conditions("zero"),7));
    }
  }
  for(const n of [1000,10000,100000,1000000])for(const cross of [10,50])for(const seed of [11,29,71])individual.push(explicit(n,cross,seed));
  const columns=Object.keys(rows[0]);need(rows.length===864&&controls.length===57&&individual.length===24,"case coverage");
  const sum=(k)=>individual.reduce((s,r)=>s+r[k],0);
  return {schema:"sovereign.settlement-frontier.v1",status:"PASS_MODEL_ONLY",scope:"Matched hypothetical transport encodings, integer regional pooled workload and simulated individual accounting; no native consensus, comparable cryptographic security, measured throughput, actual wallets or financial authority.",assumptions:{populations:POPS,machine_profiles:[[50,10],[80,100],[99,1000]],regional_population_percent:[40,30,20,10],step_seconds:STEP,service_per_domain_s:CAP,link_per_paired_domain_bits_s:LINK,provision:"at least 50% nominal local headroom and ceil(residents/100000) domains",routing:"ring, per-edge shared request+ack byte budget, acknowledgment priority, both endpoint service charged",pending:"one hour of source service per region; effect and acknowledgement distinguished",delay:"ceil one-way vacuum time to 600s, at least one tick; frame overhead and item bytes are illustrative, not cryptographic security evidence",conditions:{normal:"1AU, 1% remote",burst:"1AU, 1% remote; 8x region0 steps 13–15, edge0 unavailable 12–23",correlated30au:"30AU, 10% remote; 8x regions0/2 steps 13–15, edges0/2 unavailable 12–155",permanent:"1AU, 1% remote; edge0 down from step6"},explicit:"four equal regions; three epochs, one intention per participant per epoch; freeze debits before credits; grouped credits vs independent individual-credit reference, same simulated authorization and eligible decisions; no native signatures"},profiles,columns,rows:rows.map(r=>columns.map(k=>r[k])),zero_cross_controls:controls.map(r=>columns.map(k=>r[k])),explicit:individual,summary:{populations:POPS.length,matched_workload_runs:rows.length,seven_day:rows.filter(r=>r.days===7).length,thirty_day:rows.filter(r=>r.days===30).length,zero_cross:controls.length,flow_checks:[...rows,...controls].reduce((s,r)=>s+r.checks,0),frame_fit_oracle_comparisons:fitOracle(),explicit_trials:individual.length,explicit_intents:sum("intents"),explicit_field_comparisons:sum("comparisons"),explicit_negative_controls:sum("controls"),cases_refusals:rows.filter(r=>r.verdict==="REFUSALS").length,cases_growing:rows.filter(r=>r.verdict==="GROWING_PENDING").length}};
}

function serialize(x){return JSON.stringify(x,(_,v)=>typeof v==="bigint"?v.toString():v)+"\n";}
const report=serialize(run());
need(Buffer.byteLength(report)<=1048576,"report budget");
const args=process.argv.slice(2);
if(args.length===2&&args[0]==="--verify"){need(statSync(args[1]).size<=1048576,"input budget");need(readFileSync(args[1],"utf8")===report,"report mismatch");console.log("PASS_MODEL_ONLY: settlement frontier replay");}
else if(args.length===2&&args[0]==="--output"){writeFileSync(args[1],report,{flag:"wx"});}
else if(!args.length)process.stdout.write(report);
else throw Error("usage: node settlement_frontier.mjs [--verify FILE | --output NEWFILE]");
