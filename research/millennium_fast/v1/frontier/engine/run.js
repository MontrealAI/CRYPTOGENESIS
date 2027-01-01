'use strict';
const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib');
const {replay,delta,digest,anchors,pins,adapters,original,validate}=require('./engine');
const arg=process.argv.slice(2),option=(name,fallback)=>arg.includes(name)?arg[arg.indexOf(name)+1]:fallback;
const read=name=>JSON.parse(fs.readFileSync(name,'utf8'));
const live=read(option('--input',path.join(__dirname,'live.json')));
const approvals=read(option('--approvals',path.join(__dirname,'approvals.json')));
const filename=option('--output',path.join(__dirname,'results.json'));
const exportFolder=option('--export',null);
if(exportFolder)fs.mkdirSync(exportFolder,{recursive:true});
for(let i=0;i<arg.length;i+=2)if(!['--input','--approvals','--output','--export'].includes(arg[i])||!arg[i+1])throw Error('unknown or incomplete option');
validate(live,approvals);
const blank={version:'v1',mode:'live',asOf:'2026-12-31',changes:[]};
const baselineApproval={version:'v1',approved:[]};
const scenarios=require('./stress.json');
function compute(id,settings,pins=null,fixture=false,direct=false){
 let x=replay(settings,fixture?null:direct?baselineApproval:approvals,fixture,direct);
 const item={id,...x.result};
 if(pins&&(item.century.sha256!==pins.century||item.millennium.sha256!==pins.millennium))throw Error('reference drift '+id);
 if(exportFolder){
  for(const [name,raw] of [['century',x.prefix],['millennium',original.csv(x.out)]])
   fs.writeFileSync(path.join(exportFolder,id+'-'+name+'.csv.gz'),z.gzipSync(raw,{level:3}));
 }
 console.log(id,item.century.sha256,item.millennium.sha256,item.millennium.net);
 return item;
}
const baseline=compute('baseline',blank,anchors.fast,false,true);
delta(baseline,baseline);
const current=delta(compute('live',live,!live.changes.length&&(!live.frame||live.frame==='none')?anchors.fast:null),baseline);
const runFixture=({id,frame,changes},refs=null)=>delta(compute(id,{...blank,mode:'stress',frame,changes},refs,true),baseline);
const frames=['monthly','persistent'].map(frame=>runFixture({id:frame,frame,changes:[]},anchors[frame]));
const stress=scenarios.map(row=>runFixture(row));
for(const x of stress){
 const expected=x.id==='earlier'?anchors.earlier.century:null;
 if(expected&&x.century.sha256!==expected)throw Error('earlier prefix');
}
const paired=(a,b)=>Object.fromEntries(['century','millennium'].map(k=>[k,Object.fromEntries(Object.keys(a[k].delta).map(q=>[q,a[k][q]-b[k][q]]))]));
const pairedEffects={
 timingWithinMonthly:paired(stress.find(v=>v.id==='earlier-monthly'),frames[0]),
 monthlyWithinEarlier:paired(stress.find(v=>v.id==='earlier-monthly'),stress.find(v=>v.id==='earlier'))
};
const report={schema:1,asOf:live.asOf,version:live.version,seriesColumns:['year','cumNet','annualNet','annualAccepted','annualOnchain','annualCapex','annualSecurityUSD'],
 baseline,live:current,frames,stress,pairedEffects,inputs:{pins,adapters,referenceIdentities:anchors,synthetic:digest(scenarios)}};
fs.writeFileSync(filename,JSON.stringify(report,null,2)+'\n');

