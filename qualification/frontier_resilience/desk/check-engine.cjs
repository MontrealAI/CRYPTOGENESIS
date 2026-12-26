'use strict';
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const lib=path.join(__dirname,'engine.js');
const engine=require(lib);
const digest=()=>require('node:crypto').createHash('sha256').update(fs.readFileSync(lib)).digest('hex');
const version=digest();
const date='2024-02-29', day=1440;
const pad=n=>('0'+n).slice(-2), clock=m=>pad((m-m%60)/60)+':'+pad(m%60);
const csv=(values,D=date,cadence=1)=>['date,time,watts',...values.map((v,i)=>D+','+clock(i*cadence)+','+(v===null?'':v))].join('\n')+'\n';
const makeMeter=(c=60,d=date)=>csv(Array.from({length:day/c},(_,i)=>i===1?null:i),d,c);
let rejected=0,testInputs=0,plans=0,checkedPeaks=0,checkedCuts=0;
function reject(f,code) { assert.throws(f,{message:code}); rejected++ }
for(let t=0;t<=day;t++){
 assert.equal(engine.minute(clock(t)),t);
 assert.equal(engine.clock(t),clock(t));
}
for (const s of ['', '24:01','25:00','23:60','23:61','00:60','2:02','00:1','00:00 ','01:00\n',0,null,'-1:00','٠٠:٠٠','２４:００']) reject(()=>engine.minute(s),'time');
for(const c of [1,5,10,15,20,30,60]){
 const text=makeMeter(c);
 const expanded=Array.from({length:day},(_,i)=>{const v=Math.floor(i/c);return v===1?null:v});
 for (const eol of [text,text.slice(0,-1),'\uFEFF'+text.replaceAll('\n','\r\n')]) {
  const m=engine.meter(eol,c);
  assert.deepEqual(m,{date,samples:expanded});
  assert.deepEqual(engine.meter(engine.csv(m)),m);
  testInputs++;
 }
 if(c!==1) reject(()=>engine.meter(text),'rows');
}
for(const d of ['0000-02-29','1900-02-29','2023-02-29','2024-04-31','2024-13-01','2024-01-00','2024-2-29','2024-03-32','2024-00-01'])reject(()=>engine.meter(makeMeter(60,d),60),'date');
for(const c of [0,'5',null,2,3.5,90,120,NaN])reject(()=>engine.meter(makeMeter(),c),'cadence');
const text=makeMeter();
for(const [from,to,error] of [
 ['watts','power','header'],['00:00','00:01','order'],['01:00','00:00','order'],['02:00','02:0','order'],['02:00','03:00','order'],['23:00','24:00','order'],[date+',01:', '2024-03-01,01:', 'order'], ['01:00,','01:00','order'], ['01:00,','01:00,,','order'],
 ['00:00,0','00:00,-1','watts'], ['00:00,0','00:00,NaN','watts'], ['00:00,0','00:00,=6+3','watts'], ['00:00,0','00:00,1e3','watts'], ['00:00,0','00:00,1.0','watts'],['00:00,0','00:00,1000000001','watts']])reject(()=>engine.meter(text.replace(from,to),60),error);
reject(()=>engine.meter(text+'\n',60),'rows');
reject(()=>engine.meter('x'.repeat(131073),60),'size');
reject(()=>engine.meter(csv(new Array(24).fill(null),date,60),60),'empty');
assert.equal(engine.meter(text.replace('01:00,','01:00,    '),60).samples[119],null);
assert.equal(engine.meter(text.replace('00:00,0','00:00,1000000000'),60).samples[59],1e9);
let state=0x38df4613;
const draw=n=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return Math.floor((state/2**32)*n)};
const range=(a,b)=>a+draw(b-a+1);
// Each enumerated solution is a vector of actual start minutes (null for skipped jobs).
function exhaustive(samples,req,limit){
 const valid=[], jobs=req.queue.jobs;
 function step(i,last,score,peak,plan) {
  if(i===jobs.length){valid.push({score,peak,plan});plans++;return}
  const job=jobs[i];
  step(i+1,last,score,peak,plan);
  for(let t=Math.max(last,job.ready);t+job.duration<=job.deadline;t++){
   const segment=samples.slice(t,t+job.duration);
   if(segment.includes(null))continue;
   const watts=Math.max(...segment)+job.load_watts;
   if(watts>limit)continue;
   step(i+1,t+job.duration,score+req.points[i],Math.max(peak,watts),plan.concat([{id:job.id,start:t,end:t+job.duration}]));
  }
 }
 step(0,0,0,0,[]);
 return valid;
}
const select=(ps,start,end)=>ps.filter(v=>v.plan.every(j=>j.end<=start||j.start>=end));
const highest=ps=>ps.reduce((score,p)=>Math.max(score,p.score),0);
function profiles(samples,req,w){
 const ps=exhaustive(samples,req,req.queue.import_limit_watts-w);
 const scores=[];
 for(let t=req.window.ready;t+req.minutes<=req.window.deadline;t++){
  scores.push({t,s:highest(select(ps,t,t+req.minutes))});checkedCuts++;
 }
 const gap=t=>Math.abs(t-req.proposed_start);
 const best=scores.slice().sort((a,b)=>b.s-a.s || gap(a.t)-gap(b.t) || a.t-b.t)[0];
 return {ps,scores,best};
}
const IDs=js=>js.map(v=>v.id).join('|');
function checkCase(samples,req){
 const input=csv(samples);
 const got=engine.decide(input,req);
 const cap=req.queue.import_limit_watts,r=req.reserve_watts;
 const {ps,scores,best}=profiles(samples,req,r);
 assert.deepEqual(got.scores_by_start_from_ready,scores.map(v=>v.s));
 const visit=(res,start)=>{
  const end=start===null?null:start+req.minutes;
  assert.equal(res.start,start);assert.equal(res.end,end);
  const allowed=start===null?ps:select(ps,start,end);
  assert.equal(res.score,highest(allowed));
  assert.equal(IDs(res.jobs),IDs(res.initial_jobs));
  const matching=allowed.filter(p=>p.score===res.score && IDs(p.plan)===IDs(res.initial_jobs));
  const peak=res.jobs.length?Math.min(...matching.map(v=>v.peak)):null;
  assert.equal(res.peak_watts,peak);
  for(const key of ['initial_jobs','jobs'])assert(matching.some(p=>JSON.stringify(p.plan)===JSON.stringify(res[key]) && (key==='initial_jobs'||p.peak===(peak??0))));
  if(peak!==null){ assert(!matching.some(p=>p.peak<=peak-1)); checkedPeaks++; }
  const energy=req.queue.jobs.reduce((v,job)=>v+(res.jobs.some(j=>j.id===job.id)?job.duration*job.load_watts:0),0);
  assert.equal(engine.energy(req,res),energy);
 };
 visit(got.without_maintenance,null);
 visit(got.proposed,req.proposed_start);
 visit(got.recommended,best.t);
 const sweep=[...new Set([0,r,Math.min(cap-1,r+Math.ceil(0.1*cap))])];
 assert.deepEqual(got.sensitivity,sweep.map(w=>{
  const p=w===r?{scores,best}:profiles(samples,req,w);
  return {reserve_watts:w,start:p.best.t,score:p.best.s,score_at_selected_start:p.scores.find(t=>t.t===best.t).s};
 }));
}
const N=Number(process.argv[2]||500);
for(let i=0;i<N;i++){
 const n=range(1,10),start=([0,day-n,range(0,day-n)])[i%3],end=start+n;
 const cap=range(1,32), r=range(0,i%8===0?cap-1:Math.floor(cap/3));
 const samples=new Array(day).fill(null);
 for(let t=start;t<end;t++) samples[t]=draw(7)?draw(cap+1):null;
 if(samples.slice(start,end).every(x=>x===null))samples[start]=0;
 const jobs=Array.from({length:range(1,6)},(_,i)=>{
  const ready=range(start,end-1),deadline=range(ready+1,end);
  return {id:'j'+i,ready,deadline,duration:range(1,deadline-ready),load_watts:range(1,Math.ceil(cap/2))};
 });
 const ready=range(start,end-1),deadline=range(ready+1,end),minutes=range(1,deadline-ready);
 const req={date,queue:{import_limit_watts:cap,jobs},points:jobs.map(j=>range(1,5)),window:{ready,deadline},minutes,proposed_start:range(ready,deadline-minutes),reserve_watts:r};
 try{checkCase(samples,req)}catch(err){console.error({i,start,samples:samples.slice(start,end),req:JSON.stringify(req)});throw err}
}
// Dense tied cases expose placement tie-breaks, suppressed admissions and cut joins.
for(let i=0;i<24;i++){
 const samples=new Array(day).fill(null);
 for(let t=0;t<10;t++)samples[t]=draw(4);
 const jobs=Array.from({length:5},(_,i)=>({id:'j'+i,ready:0,deadline:10,duration:range(1,2),load_watts:range(1,4)}));
 const req={date,queue:{import_limit_watts:8,jobs},points:jobs.map(j=>range(1,3)),window:{ready:0,deadline:10},minutes:3,proposed_start:i%8,reserve_watts:1};
 checkCase(samples,req);
}
const full=csv(new Array(day).fill(0));
const jobs=Array.from({length:64},(_,i)=>({id:'j'+i,ready:0,deadline:1440,duration:1,load_watts:1}));
const req={date,queue:{import_limit_watts:100000,jobs},points:jobs.map(()=>100),window:{ready:0,deadline:1440},minutes:1440,proposed_start:0,reserve_watts:99999};
const result=engine.decide(full,req);
assert.equal(result.without_maintenance.score,6400);
assert.equal(result.without_maintenance.peak_watts,1);
assert.equal(result.recommended.score,0);
assert.equal(result.recommended.peak_watts,null);
assert.equal(result.proposed.jobs.length,0);
for(const [key,v,code] of [['minutes',0,'window'],['date','2024-03-01','date'],['proposed_start',1,'window'],['reserve_watts',100000,'cap'],['points',[],'count'],['asset',true,'schema']])reject(()=>engine.decide(full,{...req,[key]:v}),code);
for(const [key,v,code] of [['ready',0.5,'job'],['id','j1','id'],['id','abc def','id'],['load_watts',0,'job'],['duration',-1,'job']]){
 const invalid=structuredClone(req);invalid.queue.jobs[0][key]=v;
 reject(()=>engine.decide(full,invalid),code)
}
assert.equal(version,digest());
console.log(JSON.stringify({passed:true,node:process.version,version,seed:'0x38df4613',randomDays:N,denseDays:24,clockRoundtrips:1441,csvRoundtrips:testInputs,rejected,plans,checkedPeaks,checkedCuts}));
