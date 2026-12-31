'use strict';
// Finite marginal screen. Independently re-evaluated using #449's actual Python decide().
const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib');
const {simulate}=require('./horizon'),{frozen}=require('./setup'),{csv}=require('./century/model');
const save=(name,x)=>fs.writeFileSync(path.join(__dirname,'data',name),x);
const first=frozen('fast');
const worlds={reference:{},ration:{ore:7e11,trend:300,security:115,wait:2},shock:{delay:4,contest:95,grid:80}};
const results=[],log=[];
for(const [world,settings] of Object.entries(worlds))for(const rule of ['original','payback','trailing']){
 let history=[],months=0,count=0,ordered=0,proposed=0;
 function procure(t,quote,facts){
   let p={...facts};
   if(rule==='trailing')for(const k of ['energy','compute','orders','margin_floor'])
      p[k]=Math.min(p[k],...history.map(h=>h[k]));
   const pass=i=>!p.stop&&Math.min(p.earned-i*p.cost,p.cash-i*p.cost-p.protected)>=p.cost&&
    Math.min(p.cost,p.materials-i,p.staff-i,p.sites,p.life)>0&&
    Math.max(0,Math.min(10,Math.min(p.energy,p.compute,p.orders)-p.slots-10*i))*p.margin_floor*p.life>p.cost;
   let lo=0,hi=quote;
   while(lo<hi){const mid=Math.ceil((lo+hi)/2);if(pass(mid-1))lo=mid;else hi=mid-1}
   history.push(facts);if(history.length>2)history.shift();
   log.push({world,rule,t,quote,...facts,stop:+facts.stop,allowed:lo});
   proposed+=quote;count+=lo;
   return lo;
 }
 const x=simulate(first,settings,false,r=>{
   if(r.order_plants)months++;ordered+=r.order_plants;
   if(rule!=='original')log.at(-1).ordered=r.order_plants;
 },rule==='original'?null:procure).totals;
 results.push({world,rule,months,ordered,screened:rule==='original'?'':proposed,allowed:rule==='original'?'':count,
    net:x.net,alphaNet:x.alphaNet,onchain:x.onchain,accepted:x.accepted,capex:x.capex,securityUSD:x.securityUSD,peakW:x.peakW});
 console.log(results.at(-1));
}
save('capital.csv',csv(results));
save('capital-evidence.csv.gz',z.gzipSync(csv(log),{level:3}));
