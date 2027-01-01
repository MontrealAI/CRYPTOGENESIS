'use strict';
/* Exploratory. A full-horizon intervention on the fast prefix challenged
   the small tournament. Reopen the comparison and keep all original scores. */
const {simulate}=require('./horizon'),{frozen}=require('./setup'),{csv}=require('./century/model');
const fs=require('node:fs'),path=require('node:path');
const data=p=>path.join(__dirname,'data',p),save=(name,x)=>fs.writeFileSync(data(name),x);
const first=frozen('fast'),{designs,training,held}=require(data('tournament.json'));
const extra={single:{batch:1},pair:{batch:2},eight:{batch:8},sixteen:{batch:16},thirtyTwo:{batch:32}};
const fresh={ration:{ore:7e11,trend:300,security:115,wait:2},bottleneck:{delay:4,contest:95,grid:80},
    thin:{purchase:65,trend:-30,security:150,domains:1,wait:1}};
save('challenge.json',JSON.stringify({extra,fresh},null,2)+'\n');
const [keys,...lines]=fs.readFileSync(data('tournament.csv'),'utf8').trim().split('\n');
const fields=keys.split(',');
const cache=lines.map(s=>Object.fromEntries(s.split(',').map((x,i)=>[fields[i],x])));
const results=[],ranks=[];
function run(set,label){
 const table=[];
 for(const [world,worldSettings] of Object.entries(set)){
  const candidates=[];
  for(const [design,settings] of Object.entries({...designs,...extra})){
    const entry=cache.find(x=>x.world===world&&x.design===design)||simulate(first,{...worldSettings,...settings},false).totals;
    let {net,securityUSD,accepted,goodMonths,transactions,rejected,verifications,chainNet,alphaNet}=entry;
    candidates.push({world,design,label,net,securityUSD,accepted,goodMonths,transactions,rejected,verifications,chainNet,alphaNet});
  }
  const best=Math.max(...candidates.map(x=>Number(x.net)));
  for(const x of candidates){
    const d=y=>[y.net-x.net,y.accepted-x.accepted,y.goodMonths-x.goodMonths,x.securityUSD-y.securityUSD];
    x.pareto=+!candidates.some(y=>d(y).every(k=>k>=0)&&d(y).some(k=>k>0));
    x.regretUSD=best-x.net;
    results.push(x);table.push(x);
  }
  console.log(world,candidates.filter(x=>!x.regretUSD).map(x=>x.design));
  save('challenge.csv',csv(results));
 }
 const rank=Object.keys({...designs,...extra}).map(design=>{
   const a=table.filter(x=>x.design===design);
   return {label,design,worstRegretUSD:Math.max(...a.map(x=>x.regretUSD)),wins:a.filter(x=>!x.regretUSD).length,frontier:a.filter(x=>x.pareto).length};
 }).sort((a,b)=>a.worstRegretUSD-b.worstRegretUSD);
 ranks.push(...rank);save('reopened.csv',csv(ranks));console.log(label,rank[0]);
}
run({...training,...held},'reused');
run(fresh,'fresh');
