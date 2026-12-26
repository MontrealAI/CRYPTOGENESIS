// No clock, disk, future meter, execution labels or user IDs in the planning API.
'use strict';
const TracePolicy = (F => {
  const methods=['shortest','retained','learned','proposal','locked','frontier'];
  const check=(ok,why='schema')=>{if(!ok)throw new Error(why)};
  const fields=(o,names)=>o && Object.keys(o).sort().join(' ')===names.split(' ').sort().join(' ');
  const int=(v,l,h)=>Number.isSafeInteger(v)&&v>=l&&v<=h;
  const numeric=(s,l,h)=>{check(/^\d{1,9}$/.test(s)&&int(+s,l,h),'number');return +s};
  const shape={
    history:'id,cores,limit,seconds,watts,status,allocated',
    jobs:'id,cores,limit',meter:'date,time,watts'
  };
  function parse(text,kind){
    check(typeof text==='string' && text.length<524288,'size');
    const lines=text.replace(/^\uFEFF/,'').replace(/\r\n/g,'\n').replace(/\n$/,'').split('\n');
    check(lines.shift()===shape[kind],'header');
    if(kind==='meter')return lines;
    const train=kind==='history', seen=new Set();
    check(train?int(lines.length,8,5000):lines.length<=64,'count');
    return lines.map(line=>{
      const a=line.split(','),[id,c,t,s,w,f,p]=a;
      check(a.length===(train?7:3)&&/^[a-zA-Z0-9_][a-zA-Z0-9_-]{0,47}$/.test(id)&&!seen.has(id),'id');
      seen.add(id);
      const job={id,cores:numeric(c,1,32768),limit:numeric(t,1,1440)};
      if(train){
        job.actual=[numeric(s,1,604800),numeric(w,1,100000),numeric(f,0,5),numeric(p,1,65536)];
        check([0,1,5].includes(job.actual[2]),'status');
      }
      return job;
    });
  }
  function days(text,date){
    const rows=parse(text,'meter'), epoch=Date.parse(date+'T00:00:00Z');
    check(rows.length===1008 && /^\d{4}-\d\d-\d\d$/.test(date)&&Number.isFinite(epoch)&&
      new Date(epoch).toISOString().slice(0,10)===date,'week');
    return Array.from({length:7},(_,i)=>{
      const d=new Date(epoch-(7-i)*86400000).toISOString().slice(0,10);
      return rows.slice(i*144,i*144+144).map((line,j)=>{
        const a=line.split(',');
        check(a.length===3&&a[0]===d&&a[1]===F.clock(j*10),'week');
        return numeric(a[2],0,1000000);
      });
    });
  }
  const quant=(x,p)=>x.slice().sort((a,b)=>a-b)[Math.ceil(x.length*p/100)-1];
  const size=j=>Math.ceil(Math.log2(j.cores));
  const windowOf=j=>Math.min(3,Math.ceil(j.limit/60));
  function prepare(q){
    check(fields(q,'date meter jobs history cap tariff kW value penalty proposed'),'schema');
    check(int(q.cap,151,100000)&&int(q.proposed,600,840)&&
      [q.tariff,q.kW,q.value,q.penalty].every(n=>int(n,0,10000)),'settings');
    const hist=parse(q.history,'history'),jobs=parse(q.jobs,'jobs'),week=days(q.meter,q.date);
    const known=new Set(hist.map(j=>j.id));
    for(const j of jobs){
      check(!known.has(j.id),'overlap');
      const bucket=hist.filter(x=>size(x)===size(j));
      const match=bucket.filter(x=>windowOf(x)===windowOf(j));
      j.sample=(match.length>=8?match:bucket.length>=8?bucket:hist).map(x=>x.actual);
      j.completed=j.sample.filter(a=>a[2]===1).length;
    }
    return {jobs,week};
  }
  function project(j,percent,power){
    return {id:j.id,ready:480,deadline:960,
      duration:Math.min(480,Math.ceil(quant(j.sample.map(a=>a[0]),percent)/60)),
      load_watts:quant(j.sample.map(a=>a[1]),power)};
  }
  function background(week,p){
    return Array.from({length:144},(_,i)=>quant(week.map(row=>row[i]),p));
  }
  // Stop/shift are hard cutoffs. Execute appointments without future-aware rescue.
  function score(plan, actual, meter, cap){
    const base=meter.slice(48,96), highest=Math.max(...base);
    const r={accepted:plan.jobs.length,finished:0,failed:0,interrupted:0,late:0,delayed_s:0,
      core_s:0,job_ws:0,base_ws:base.reduce((t,v)=>t+600*v,0),base_peak:highest,peak:highest,
      active_peak:0,excess_s:0,base_over_s:base.filter(w=>w>cap).length*600,added_over_s:0,clean:0};
    let free=480*60;
    for(const j of plan.jobs){
      const [time,power,status,allocated]=actual[j.id],pre=j.start<plan.stop;
      const limit=(pre?plan.stop:960)*60, begin=Math.min(limit,Math.max(free,j.start*60));
      free=Math.min(limit,begin+Math.max(0,time));
      r.delayed_s+=begin-j.start*60;
      r.job_ws+=(free-begin)*power;
      let safe=true;
      for(let t=begin;t<free;){
        const slot=Math.floor(t/600),end=Math.min(free,(slot+1)*600);
        const w=meter[slot]+power;
        r.peak=Math.max(r.peak,w);
        r.active_peak=Math.max(r.active_peak,w);
        if(w>cap){
          safe=false;
          r.excess_s+=end-t;
          if(meter[slot]<=cap)r.added_over_s+=end-t;
        }
        t=end;
      }
      if(status!==1||time<=0||power<=0)r.failed++;
      if(free-begin<time)r[pre?'interrupted':'late']++;
      else if(status===1&&time>0&&power>0){
        r.finished++;r.core_s+=time*allocated;
        if(safe)r.clean++;
      }
    }
    return r;
  }
  const net=(m,q)=>(m.clean*q.value-(m.accepted-m.clean)*q.penalty)*3600000-
    m.job_ws*q.tariff-(m.peak-m.base_peak)*3600*q.kW;

  function plan(q,method){
    check(methods.includes(method));
    const {jobs,week}=prepare(q);
    const scenarios=Array.from({length:14},(_,i)=>({
      meter:week[i%7],
      actual:Object.fromEntries(jobs.map((j,k)=>{
        // Independent of method and held-out labels. Two draws per prior day.
        let v=(0x9e3779b9 ^ Math.imul(i+1,2654435761) ^ Math.imul(k+1,2246822519))>>>0;
        v=Math.imul(v^(v>>>16),0x7feb352d);v=Math.imul(v^(v>>>15),0x846ca68b);
        return [j.id,j.sample[((v^(v>>>16))>>>0)%j.sample.length]];
      }))
    }));
    const configs={retained:[65,50,50],shortest:[65,50,50],learned:[65,65,65],
                   buffer:[85,80,80],compact:[50,50,50]};
    const cache=new Map();
    function candidate(kind,lock=null){
      const key=kind+'@'+lock;
      if(cache.has(key))return cache.get(key);
      const [p,w,m]=configs[kind], meter=background(week,m);
      let items=jobs.map(j=>{
        const x=project(j,p,w), n=j.sample.length;
        const fee=(j.completed+1)/(n+2)*(q.value+q.penalty)-q.penalty-
          q.tariff*x.duration*x.load_watts/60000;
        const points=['retained','shortest'].includes(kind)?1:
          Math.min(100,Math.max(1,Math.round(100*fee/Math.max(1,q.value))));
        return {x,points,fee,n,completed:j.completed};
      });
      if(kind==='shortest')items.sort((a,b)=>a.x.duration-b.x.duration);
      if(!['retained','shortest'].includes(kind)){
        items=items.filter(j=>j.fee>0);
        items.sort((a,b)=>b.fee/b.x.duration-a.fee/a.x.duration);
      }
      const chosen={kind,stop:lock??q.proposed,jobs:[],peak:null,p,w,m};
      if(items.length){
        const ready=lock??600,deadline=lock===null?900:lock+60;
        const day={date:q.date,samples:meter.flatMap(v=>Array(10).fill(v))};
        const req={date:q.date,queue:{jobs:items.map(a=>a.x),import_limit_watts:q.cap},
          points:items.map(a=>a.points),minutes:60,reserve_watts:150,
          proposed_start:lock??q.proposed,window:{ready,deadline}};
        const result=F.decide(F.csv(day),req).recommended;
        Object.assign(chosen,{stop:result.start,jobs:result.jobs,peak:result.peak_watts});
      }
      cache.set(key,chosen);return chosen;
    }
    function estimate(c){
      if(c.estimate!==undefined)return c.estimate;
      c.estimate=scenarios.reduce((s,a)=>s+net(score(c,a.actual,a.meter,q.cap),q),0);
      return c.estimate;
    }
    const choices=[];
    function best(lock){
      const plans=Object.keys(configs).map(k=>candidate(k,lock));
      plans.push({kind:'idle',stop:lock??q.proposed,jobs:[],peak:null,p:65,w:50,m:50});
      let winner=plans[0];
      for(const c of plans)if(estimate(c)>estimate(winner))winner=c;
      choices.push({constraint:lock,kind:winner.kind,stop:winner.stop,estimate:estimate(winner)});
      return winner;
    }
    let picked;
    if(Object.hasOwn(configs,method))picked=candidate(method);
    else if(method==='proposal')picked=best(q.proposed);
    else{
      const locked=best(candidate('retained').stop);
      picked=locked;
      if(method==='frontier'){
        for(const alt of [best(q.proposed),best(null)])
          if(estimate(alt)>estimate(picked))picked=alt;
      }
    }
    estimate(picked);
    const forecast=jobs.map(j=>{
      const a=project(j,picked.p,picked.w),b=project(j,90,90);
      return {id:j.id,n:j.sample.length,completed:j.completed,minutes:a.duration,watts:a.load_watts,
        upperMinutes:b.duration,upperWatts:b.load_watts};
    });
    return {method,...picked,choices,forecast,scenarios:14,solves:cache.size};
  }
  return {methods,plan,net,score,shape};
})(typeof module!=='undefined'&&module.exports?require('../frontier_resilience/desk/engine.js'):Frontier);
if(typeof module!=='undefined'&&module.exports)module.exports=TracePolicy;
