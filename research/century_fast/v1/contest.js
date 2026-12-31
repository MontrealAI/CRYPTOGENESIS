'use strict';
// Predeclare alternatives before sweeping. Optimize net after all commitments.
// Scenario-specific opportunity sets are identical within each comparison.
const {run,csv,cases}=require('./model'), fs=require('fs');
const policies=[
 ['target',{}],['fixed65',cases.fixed65],['patient',{reinvest:25}],['rapid',{reinvest:100}],
 ['direct',{batch:1}],['pool',{batch:128}],['bilateral',{clear:2}],
 ['all',{mode:'all'}],['noBuild',{reinvest:0}]];
const worlds=[
 ['fast',{}],['late',cases.slow],['thin',{price:65,quality:93}],['long',{lag:24}],
 ['scarce',{wallet:200,power:50}],['shock',{stress:1,failure:'security',demand:30}],
 ['held1',{seed:8173,quality:96,demand:68,price:92,lag:11}],
 ['held2',{seed:5457,power:72,stress:1,lag:16,securityCost:185,tail:'decline'}],
 ['held3',{seed:80199,price:80,quality:98,capital:760000000,tail:'abundant',demand:120}],
 ['held4',{seed:9731,agi:44,asi:92,demand:75,failure:'verifier',securityCost:160}],
 ['held5',{seed:9951,lag:9,wallet:2800,failure:'corruption',tail:'flat'}]];
const table=[];
for (const [world,params] of worlds){
 const results=policies.map(([policy,x])=>{
 const r=run({...params,...x}),z=r.at(-1);
 return {world,policy,net:z.cum,alphaCash:z.cash,accepted:r.reduce((a,b)=>a+b.accepted,0),cost:r.reduce((a,b)=>a+b.securityUSD,0),unavailable:r.filter(x=>!x.verified).length}});
 const best=Math.max(...results.map(x=>x.net));
 for(const k of results)table.push({...k,loss:best-k.net,regret:(best-k.net)/Math.max(1,Math.abs(best))});
 console.log(world,best);
}
fs.writeFileSync(__dirname+'/data/contest.csv',csv(table));
let summary=policies.map(([policy])=>{
 const f=table.filter(r=>r.policy===policy),g=f.filter(r=>!r.world.startsWith('held')),h=f.filter(r=>r.world.startsWith('held'));
 const worst=g=>Math.max(...g.map(r=>r.regret)),mean=g=>g.reduce((a,r)=>a+r.regret,0)/g.length;
 return {policy,trainingMax:worst(g),trainingMean:mean(g),heldMax:worst(h),heldMean:mean(h)}});
fs.writeFileSync(__dirname+'/data/regret.csv',csv(summary));console.table(summary);
