'use strict';
const fs=require('fs'),p=require('path'),z=require('zlib'),crypto=require('crypto'),assert=require('assert/strict');
const {runLong,base,cases,csv,closeLong,verifyPrefix}=require('../long'),cal=require('../calibrate'),reg=require('../sources/register.json'),wire=require('../sources/map.json'),contract=cal.contract(reg,wire);
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const dir=process.argv[2], key=process.argv[3],profile=process.argv[4];
assert(Object.hasOwn(cases,key));
const {config,effects}=cal.plan({...base,...cases[key]},profile,contract);
const brief=runLong(config,effects,1200);
const short=hash(csv(brief));const long=runLong(config,effects,12000);
assert(verifyPrefix(brief,long));
const years=[];
const h=crypto.createHash('sha256');
const add=['accepted','collections','capex','opex','alphaNet','net','onchain','instructions','blocks','securityUSD','evidenceUSD','verified','addressable'];
let alls={},year={},lastAccepted=null,firstStop=null,firstBlock=null;
let fields=Object.keys(long[0]);h.update(fields.join(',')+'\n');
let lines=[];
const raw=true;
for(const r of long){
 const line=Object.values(r).join(',')+'\n';h.update(line);if(raw)lines.push(line);
 if(r.t%12===0)year={};
 if(r.accepted)lastAccepted=r.date;
 if(!r.verified&&!firstStop)firstStop=r.date;
 if(r.frameBlocked&&!firstBlock)firstBlock=r.date;
 for(const k of add){year[k]=(year[k]||0n)+BigInt(r[k]);alls[k]=(alls[k]||0n)+BigInt(r[k])}
 if(r.t%12===11)years.push([key,profile,r.date.slice(0,4),...Object.values(year),r.cum,r.cash,r.owners,r.n,r.escrow,r.buyers,r.knowledge,r.riskBound].join(','));
}
const name=key+'-'+profile, f=k=>p.join(dir,name+k);
if(raw)fs.writeFileSync(f('.csv.gz'),z.gzipSync(fields.join(',')+'\n'+lines.join(''),{level:8}));
fs.writeFileSync(f('.annual'),years.join('\n')+'\n');
const obj={name,key,profile,config,effects,short,full:h.digest('hex'),shared:1200,fastFirstBlock:firstBlock,firstStop,lastAccepted,
 century:{...closeLong(brief),accepted:brief.reduce((s,x)=>s+x.accepted,0),instructions:brief.reduce((s,x)=>s+x.onchain,0),alpha:brief.reduce((s,x)=>s+x.alphaNet,0),service:brief.at(-1).activeMonths,agi:brief[0].agiMonth,asi:brief[0].asiMonth},
 millennium:closeLong(long),totals:Object.fromEntries(Object.entries(alls).map(([k,v])=>[k,v.toString()]))};
if(key==='fast'&&profile==='v1'){
 const legacy=runLong(base,[],1200);assert.equal(hash(csv(legacy)),wire.fast_csv_sha256);
}
fs.writeFileSync(f('.json'),JSON.stringify(obj));console.log(name,obj.century.net,obj.millennium.net,obj.century.service,obj.lastAccepted);
