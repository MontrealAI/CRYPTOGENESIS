'use strict';
const T=require('../frontier_trace/policy.js'), A=require('./advisor.js'), F=require('./forecast.js');
const hash=s=>require('node:crypto').createHash('sha256').update(s).digest('hex');
const methods=T.methods.concat(A.methods);
const models=['simple','series','calibrated','neighbor'];
const lines=require('node:readline').createInterface({input:process.stdin,crlfDelay:Infinity});
const role=process.argv[2];
if(!['plan','score','replay'].includes(role))throw Error('role');
let n=0;
function call(line,method) {
  const q=JSON.parse(line);
  if(A.methods.includes(method))return A.plan(q,method);
  // Identical request and observations. The old API cannot use series tags.
  delete q.tags;
  return T.plan(q,method);
}
function run(line){
  const order=methods.map((_,i)=>methods[(i+n)%methods.length]);
  const results=order.map(method=>{
    const start=process.hrtime.bigint(),cpu=process.cpuUsage();
    const text=JSON.stringify(call(line,method));
    const spent=process.cpuUsage(cpu), wall_ns=Number(process.hrtime.bigint()-start);
    const p=JSON.parse(text);
    return {method,kind:p.kind,stop:p.stop,jobs:p.jobs,hash:hash(text),wall_ns,
      cpu_ns:1000*(spent.user+spent.system)};
  });
  n++;
  // Separate prediction audit, outside every policy timer.
  const f=F.predict(JSON.parse(line));
  const jobs=f.jobs.map(j=>[j.id,...models.map(k=>{
    const x=j[k];return [x.seconds,x.watts,x.success,x.upperSeconds,x.upperWatts];
  })]);
  const meter=f.meter.slice(48,96).map(m=>models.map(k=>[m[k].watts,m[k].upperWatts]));
  return {results,jobs,meter,node:process.version};
}
lines.on('line',line=>{
  if(role==='plan')console.log(JSON.stringify(run(line)));
  if(role==='replay'){
    const {q,method}=JSON.parse(line);
    console.log(JSON.stringify(call(JSON.stringify(q),method)));
  }
  if(role==='score'){
    const {plans,actual,meter,cap}=JSON.parse(line);
    console.log(JSON.stringify(plans.map(p=>{
      const metrics=T.score(p,actual,meter,cap);
      const net=T.net(metrics,{value:100,penalty:20,tariff:15,kW:50})-(p.stop===720?0:18000000);
      return {metrics,net};
    })));
  }
});
