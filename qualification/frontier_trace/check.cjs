'use strict';
const {methods,plan,net,score}=require('./policy.js');
const assert=require('node:assert/strict');
const history='id,cores,limit,seconds,watts,status,allocated\n'+
  Array.from({length:16},(_,i)=>'h'+i+',4,60,3600,1000,1,4\n').join('');
const meter='date,time,watts\n'+Array.from({length:1008},(_,i)=>{
  const t=new Date(Date.UTC(2024,1,24,0,10*i)).toISOString();
  return t.slice(0,10)+','+t.slice(11,16)+',500\n';
}).join('');
const jobs='id,cores,limit\n'+Array.from({length:8},(_,i)=>'a'+i+',4,60\n').join('');
const q={history,meter,jobs,date:'2024-03-02',cap:2500,tariff:15,kW:50,value:100,penalty:20,proposed:735};
for(const key of methods) {
  const p=plan(q,key);
  assert.equal(p.stop,key==='proposal'?735:720);
  assert.equal(p.jobs.length,key==='proposal'?6:7);
  assert.deepEqual(plan(q,key),p);
  const result=score(p,Object.fromEntries(p.jobs.map(j=>[j.id,[3600,1000,1,4]])),Array(144).fill(500),2500);
  assert.equal(result.finished,p.jobs.length);
  assert.equal(net(result,q),(85*p.jobs.length-50)*3600000);
}
for (const bad of [{future:'outcome'}, {meter:meter.replace('2024-02-24','2024-03-05')},
  {date:'2024-03-03'}, {jobs:jobs+'h0,4,60\n'}, {jobs:jobs+'a1,4,60\n'}, {cap:150},
  {history:history.replace(',3600,',',0,')}, {jobs:jobs.replace('a2,4','a2,0')},
  {jobs:jobs.replace('a2,4','a2,4,1')}, {penalty:3.14}, {tariff:true}, {kW:-1}])
  assert.throws(()=>plan({...q,...bad},'frontier'));
assert.equal(plan({...q,jobs:'id,cores,limit\n'},'frontier').jobs.length,0);
assert.equal(plan({...q,cap:200},'frontier').jobs.length,0);
assert.equal(plan({...q,value:0},'frontier').jobs.length,0);
assert.equal(score({stop:720,jobs:[{id:'z',start:719,end:720}]},{z:[61,50,1,4]},
  Array(144).fill(10),60).interrupted,1);
console.log('PASS · six routes, deterministic ties, calendar, empty and unaffordable work, invalid inputs');
