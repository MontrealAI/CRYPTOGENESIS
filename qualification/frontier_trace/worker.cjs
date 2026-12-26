'use strict';
// One isolated role per process. The planner never receives an execution label
// for a requested job or a single measurement from its evaluation day.
const {plan,score,net,methods}=require('./policy.js');
const crypto=require('node:crypto');
const lines=require('node:readline').createInterface({input:process.stdin,crlfDelay:Infinity});
const hash=s=>crypto.createHash('sha256').update(s,'utf8').digest('hex');
const role=process.argv[2];
if(!['plan','score','replay'].includes(role)) throw new Error('unknown worker');
lines.on('line',line=>{
  if(role==='score'){
    const {record,actual,meter}=JSON.parse(line);
    const terms={tariff:15,kW:50,value:100,penalty:20};
    const metrics=score(record,actual,meter,2500);
    console.log(JSON.stringify({metrics,net:net(metrics,terms)}));
    return;
  }
  if(role==='replay'){
    const x=JSON.parse(line);
    console.log(JSON.stringify(plan(x,'frontier')));
    return;
  }
  const order=methods.map((_,i)=>methods[(i+lines.n)%methods.length]);
  const results=[];
  for(const method of order){
    const t=process.hrtime.bigint(), c=process.cpuUsage();
    const report=JSON.stringify(plan(JSON.parse(line),method));
    const cpu=process.cpuUsage(c),wall=Number(process.hrtime.bigint()-t);
    const {stop,jobs,kind,estimate,solves}=JSON.parse(report);
    results.push({method,stop,jobs,kind,estimate,solves,plan_sha256:hash(report),
      wall_ns:wall,cpu_ns:1000*(cpu.user+cpu.system)});
  }
  lines.n++;
  console.log(JSON.stringify({results,node:process.version,peak_kib:process.resourceUsage().maxRSS}));
});
lines.n=0;
