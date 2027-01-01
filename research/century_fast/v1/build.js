'use strict';
const {run,csv,cases,base}=require('./model'),fs=require('node:fs'),crypto=require('node:crypto'),write=(p,s)=>fs.writeFileSync(__dirname+'/data/'+p,s);
fs.mkdirSync(__dirname+'/data',{recursive:true});
const sum=['addressable','collections','opex','capex','alphaNet','ecosystem','participants','net','chainNet','outsideNet','securityUSD','instructions','transactions','blocks','attempts','accepted','onchain','disputed','rejected','verifications','award','stored'];
const table=[];
for(const [key,inputs] of Object.entries(cases)){
 const rows=run(inputs),final=rows.at(-1),s=csv(rows);write(key+'.csv',s);
 const row={key,...Object.fromEntries(sum.map(k=>[k,String(rows.reduce((a,r)=>a+BigInt(r[k]),0n))])),
  traffic:String(rows.reduce((a,r)=>a+BigInt(r.traffic),0n)),cash:final.cash,escrow:final.escrow,agiNet:final.agiNet,asiRatio:final.asiRatio,
  peakOwners:Math.max(...rows.map(r=>r.owners)),peakN:Math.max(...rows.map(r=>r.n)),verified:rows.filter(r=>r.verified).length,sha256:crypto.createHash('sha256').update(s).digest('hex')};
 table.push(row);console.log(key,row.net,row.peakOwners,row.peakN,row.verified);
}
write('scorecard.csv',csv(table));write('inputs.json',JSON.stringify({base,cases},null,2)+'\n');
