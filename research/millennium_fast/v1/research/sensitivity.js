'use strict';
/* A deterministic grid of long-horizon departures from one common prefix.
   Ranges are extrema and medians over designs, not probability statements. */
const {simulate}=require('./horizon'),{frozen}=require('./setup'),{csv}=require('./century/model');
const fs=require('node:fs'),path=require('node:path');
const save=(name,data)=>fs.writeFileSync(path.join(__dirname,'data',name),data);
const prefix=frozen('fast');
const settings=[],annual=[];
for(const pace of [25,100,230])for(const trend of [-90,130,540])for(const ore of [5e11,1e12]){
 const id=settings.length+1;
 settings.push({id,pace,trend,ore});
 let accepted=0,annualService=0,orders=0;
 simulate(prefix,{pace,trend,ore},false,x=>{
  accepted+=x.accepted;annualService+=x.securityUSD;orders+=x.capex;
  if(x.t%12===11){
   annual.push({id,year:x.date.slice(0,4),net:x.annual,cum:x.cum,cash:x.cash,accepted,securityUSD:annualService,capex:orders,orbitW:x.orbitW,owners:x.owners});
   accepted=annualService=orders=0;
  }
 });
 console.log(id,annual.at(-1));
}
const bands=[];
for(let year=2127;year<=3026;year++){
 const s=annual.filter(x=>Number(x.year)===year);
 const row={year};
 for(const key of ['cum','net','accepted','securityUSD','capex','orbitW','owners']){
  const a=s.map(x=>x[key]).sort((a,b)=>a-b);
  row[key+'Min']=a[0];row[key+'Median']=(a[8]+a[9])/2;row[key+'Max']=a[17];
 }
 bands.push(row);
}
save('grid.csv',csv(settings));save('sensitivity.csv',csv(annual));save('bands.csv',csv(bands));
