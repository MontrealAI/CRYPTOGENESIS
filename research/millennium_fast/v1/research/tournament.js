'use strict';
const {simulate}=require('./horizon'),{frozen}=require('./setup'),{csv}=require('./century/model');
const fs=require('node:fs'),path=require('node:path');
const save=(name,data)=>fs.writeFileSync(path.join(__dirname,'data',name),data);
const prefix=frozen('fast');
const designs={reference:{},centuryJoint:{batch:512,reinvest:100},fixed65:{batch:128,reinvest:65},
 adaptive:{batch:512,reinvest:85,elastic:1},lean:{batch:256,reinvest:25,elastic:1},
 restraint:{batch:64,reinvest:10},legacy:{mode:'fixed49'},all:{mode:'all'}};
const training={base:{},delay:{delay:2,wait:1},cost:{security:300,scarcity:120,wait:0}};
const held={resource:{ore:5e11,grid:75,wait:3},price:{contest:80,purchase:85,wait:0},
 correlated:{domains:1,scarcity:120,delay:3,wait:2}};
const interventions={noBuild:{reinvest:0},noScience:{science:0},noOrbit:{orbit:0},noShock:{shock:0},
 noRepair:{repair:0},gridDisruption:{grid:45},noCashBid:{purchase:0},unbatched:{batch:1},
 shockCommon:{coalition:1},securityUnfunded:{security:20000000000},depleted:{ore:2e11}};
save('tournament.json',JSON.stringify({designs,training,held,interventions},null,2)+'\n');
const rows=[];
function result(world,design,params,subset){
 const x=simulate(prefix,params,false).totals;
 const row={world,design,subset,...x};
 console.log(world,design,x.net,x.goodMonths,x.accepted);
 return row;
}
function compete(set,subset){
 for(const [world,c] of Object.entries(set)){
  let a=Object.entries(designs).map(([name,p])=>result(world,name,{...c,...p},subset));
  const best=Math.max(...a.map(x=>Number(x.net)));
  for(const x of a){
   x.regretUSD=best-Number(x.net);
   const better=(y)=>[Number(y.net)-Number(x.net),Number(y.accepted)-Number(x.accepted),y.goodMonths-x.goodMonths,Number(x.securityUSD)-Number(y.securityUSD)];
   x.pareto=+!a.some(y=>better(y).every(d=>d>=0)&&better(y).some(d=>d>0));
   rows.push(x);
  }
  save('tournament.csv',csv(rows));
 }
}
function rank(subset){
 return Object.keys(designs).map(design=>{
  const a=rows.filter(r=>r.design===design&&r.subset===subset);
  return {subset,design,worstRegretUSD:Math.max(...a.map(r=>r.regretUSD)),wins:a.filter(r=>!r.regretUSD).length,frontier:a.filter(r=>r.pareto).length};
 }).sort((a,b)=>a.worstRegretUSD-b.worstRegretUSD);
}
compete(training,'training');
const trained=rank('training');
save('ranking.csv',csv(trained));
compete(held,'holdout');
save('ranking.csv',csv([...trained,...rank('holdout')]));
const baseline=rows[0];
const tests=[baseline,...Object.entries(interventions).map(([name,p])=>result('base',name,p,'intervention'))];
for(const x of tests){x.deltaNetUSD=Number(x.net)-Number(baseline.net);x.deltaAccepted=Number(x.accepted)-Number(baseline.accepted);delete x.pareto;delete x.regretUSD}
save('interventions.csv',csv(tests));
