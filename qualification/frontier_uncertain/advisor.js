// Offline planning. All possible scenarios are constructed from the supplied history.
'use strict';
const Advisor = ((Model, T) => {
  const methods = ['direct', 'neighbor', 'cautious', 'guard'];
  const ascending = (a,b) => a-b;
  const quant = (v, pct) => v.slice().sort(ascending)[Math.ceil(pct*v.length/100)-1];
  function scenarios({jobs, week}) {
    return Array.from({length:14}, (_,i) => ({
      meter:week[i%7],
      actual:Object.fromEntries(jobs.map((j,k) => {
        // Stratify the fourteen draws over the conditional empirical sample.
        const slot=(5*i+11*k)%14, n=j.sample.length;
        return [j.id,j.sample[Math.floor((slot+0.5)*n/14)]];
      }))
    }));
  }
  function profile(q, model, kind) {
    const cautious=kind==='cautious', guarded=kind==='fixed'||kind==='moved';
    const baseline=kind==='neighbor'?'neighbor':'series';
    const background=model.meter.map(x=>cautious?x.series.upperWatts:x[baseline].watts);
    // Estimate risk at every ten-minute interval from adjacent observations in
    // the seven previous days. Keep the conditional median as the reported load.
    const costs=background.map((_,k) => {
      const v=model.week.flatMap(row=>row.slice(Math.max(0,k-1),k+2));
      return {upper:quant(v,80),mean:Math.ceil(v.reduce((s,w)=>s+w,0)/v.length)};
    });
    const items=model.jobs.map(j=>{
      const pred=j[baseline];
      let watts=cautious?pred.upperWatts:pred.watts;
      let seconds=cautious?pred.upperSeconds:pred.seconds;
      let success=pred.success;
      const n=j.sample.length;
      let tail=0;
      if(guarded){
        // Allow for overruns. Avoid reserving an entire long tail with low probability.
        seconds=quant(j.sample.map(a=>a[0]),72);
        watts=quant(j.sample.map(a=>a[1]),70);
        success=Math.round((3*pred.success+j.neighbor.success)/4);
        tail=j.sample.filter(a=>a[1]>q.cap-150).length/n;
      }
      const length=Math.max(1,Math.ceil(seconds/60));
      const fee=(q.value+q.penalty)*success/1000-q.penalty-q.tariff*watts*seconds/3600000
        -(guarded?tail*(q.value+q.penalty):0);
      return {id:j.id,seconds,watts,n,success,upperSeconds:Math.max(seconds,pred.upperSeconds),
        upperWatts:Math.max(watts,pred.upperWatts),length,fee,tail};
    });
    items.sort((a,b)=>b.fee/b.length-a.fee/a.length);
    return {items,background,costs,guarded};
  }
  function place(q, cfg, kind, stop) {
    const {items,background,costs,guarded}=cfg;
    const jobs=[], assess=[];
    let free=480;
    for(const x of items){
      let reason='space', best=Infinity, start=null, margin=null;
      if(x.fee<=0||q.value===0) reason='value';
      else if(x.watts+150>q.cap || (guarded && x.tail>=0.25)) reason='risk';
      else {
        // Only consecutive appointments and interval boundaries can improve
        // a constant-load placement. The stop end can be off the meter grid.
        let t=free;
        while(t+x.length<=960){
          if(t<stop+60 && t+x.length>stop){t=stop+60;continue;}
          let high=0, tail=0, mean=0;
          for(let k=Math.floor(t/10);k<Math.ceil((t+x.length)/10);k++){
            high=Math.max(high,background[k]);
            tail=Math.max(tail,costs[k].upper);
            mean=Math.max(mean,costs[k].mean);
          }
          const gap=q.cap-high-x.watts;
          if(gap>=150){
            const loss=guarded ? Math.max(0,tail+x.upperWatts-q.cap)*3+
              Math.max(0,mean+x.watts-q.cap+150)*2+mean+20*(t-free) : 0;
            if(loss<best){best=loss;start=t;margin=gap;}
            if(!guarded||t-free>=50)break;
          } else reason='risk';
          t=(Math.floor(t/10)+1)*10;
        }
      }
      let action='decline';
      if(start!==null){
        const later=start>free;
        action=later?'postpone':'admit';
        reason=later?'margin':'ready';
        free=start+x.length;
        jobs.push({id:x.id,start,end:free});
      }
      const {fee,length,tail,...details}=x;
      assess.push({...details,action,reason,margin});
    }
    return {kind,stop,jobs,assess,background};
  }
  function plan(q,method='guard') {
    if(!methods.includes(method))throw Error('method');
    const model=Model.predict(q), samples=scenarios(model);
    const profiles=new Map(), options=[];
    function add(kind,stop=q.proposed) {
      const key=kind==='moved'?'fixed':kind;
      if(!profiles.has(key))profiles.set(key,profile(q,model,key));
      const c=place(q,profiles.get(key),kind,stop);
      if(kind==='idle'){
        c.jobs=[];
        for(const a of c.assess)Object.assign(a,{action:'decline',reason:'idle',margin:null});
      }
      const results=samples.map(s=>T.score(c,s.actual,s.meter,q.cap));
      const cents=results.reduce((a,r)=>a+T.net(r,q)/3600000,0)/14-(stop===q.proposed?0:5);
      const excess=results.reduce((a,r)=>a+r.excess_s,0)/14;
      const over_s=Math.round(excess);
      // Penalize exposure in selection only. Historical scoring uses exactly
      // the same nominal economics for every method, without this risk term.
      const score=cents-(q.value+q.penalty)*excess/1800;
      options.push({c,score,summary:{kind,stop,accepted:c.jobs.length,cents:Math.round(cents),over_s}});
    }
    if(method==='guard'){
      add('idle');add('fixed');add('cautious');add('direct');
      for(let t=600;t<=840;t+=30)if(t!==q.proposed)add('moved',t);
    }else add(method);
    const winner=options.reduce((a,b)=>b.score>a.score?b:a);
    const c=winner.c;
    const stressActual=Object.fromEntries(c.assess.map(j=>[j.id,[j.upperSeconds,j.upperWatts,1,1]]));
    const stressed=T.score(c,stressActual,model.meter.map(x=>Math.max(x.series.upperWatts,x.calibrated.upperWatts)),q.cap);
    const {interrupted,late,excess_s,clean}=stressed;
    return {method,...c,stress:{interrupted,late,excess_s,clean},
      estimatedCents:winner.summary.cents,alternatives:options.map(x=>x.summary)};
  }
  return {methods,plan};
})(typeof module!=='undefined'&&module.exports?require('./forecast.js'):Forecast,
   typeof module!=='undefined'&&module.exports?require('../frontier_trace/policy.js'):TracePolicy);
if(typeof module!=='undefined'&&module.exports)module.exports=Advisor;
