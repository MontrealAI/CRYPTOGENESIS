'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {sha,root}=require('./build');
const {validate,replay,anchors,original,bytes}=require('./engine');
const input=require('./live.json'), approval=require('./approvals.json');
const results=JSON.parse(fs.readFileSync(process.argv[2]||path.join(__dirname,'results.json')));
let refusals=0;
function refused(p,a){assert.throws(()=>validate(p,a));refusals++}
const sample={id:'test-contract-only',parameter:'computeBps',value:9500,effective:'2035-01',until:'2035-04',evidence:['test-contract-record']};
const adverse={id:'adverse-contract-only',parameter:'costBps',value:11500,effective:'2035-02',until:'2035-08',evidence:['test-contract-adverse']};
function toy(changes,mode='live'){
 const cfg={version:'synthetic-test',mode,asOf:'2026-12-31',changes};
 const approvals={version:cfg.version,approved:changes.map(c=>({change:c,scope:c.parameter,direct:true,independent:true,measured:true,authorized:true,reviewed:cfg.asOf}))};
 return [cfg,approvals];
}
validate(input,approval);
for(const patch of [{parameter:'archiveReadBps'},{parameter:'tokenSupply'},{parameter:'agiMonth',value:3},{effective:'2026-12'},
 {effective:'2027-14'},{until:'2035-01'},{value:999},{value:30001},{value:0.9},{value:'9000'},{value:null},
 {evidence:[]},{evidence:['same','same']},{extra:0}]){
 refused(...toy([{...sample,...patch}]));
}
for(const key of ['direct','independent','measured','authorized']){
 const [x,a]=toy([sample]);a.approved[0][key]=false;refused(x,a);
}
for(const change of [{scope:'costBps'},{reviewed:'2036-01-01'},{reviewed:'2026-02-29'},{change:{...sample,value:9700}}]){
 const [x,a]=toy([sample]);Object.assign(a.approved[0],change);refused(x,a);
}
for(const patch of [{version:'wrong'},{mode:'stress'},{frame:'monthly'},{frame:null},{asOf:'2026-02-30'}]){
 const [x,a]=toy([sample]);refused({...x,...patch},a);
}
refused(...toy([sample,{...sample,id:'overlap'}]));
refused(...toy([sample,sample]));
refused(...toy([{...sample,parameter:'asiMonth',value:5,effective:'2027-01',until:'2028-01'}],'conditional'));
const dated={id:'timing',parameter:'agiMonth',value:2,effective:'2027-01',evidence:['test-contract-record']};
refused(...toy([dated]));refused(...toy([{...dated,effective:'2027-05'}],'conditional'));
validate(...toy([dated],'conditional'));
assert.equal(bytes(76),2070384);assert.equal(bytes(77),2097626);
const y=replay(...toy([sample,adverse]));
const ref=original.run();
assert.deepEqual(y.prefix.split('\n').slice(0,97),original.csv(ref).split('\n').slice(0,97));
assert.notEqual(y.result.century.sha256,anchors.fast.century);
assert.equal(y.result.identity.century,y.result.identity.millenniumPrefix);
assert.equal(y.out[97].cost,Math.ceil(ref[97].cost*1.15));
assert.equal(y.out[103].cost,ref[103].cost);
for(const k of ['baseline','live']){
 const x=results[k];
 if(k==='baseline'||!x.changes.length&&x.frame==='none'){
  assert.equal(x.century.sha256,anchors.fast.century);
  assert.equal(x.millennium.sha256,anchors.fast.millennium);
 }
}
assert.equal(results.stress.length,4);assert.equal(results.frames.length,2);
for(const x of [results.baseline,results.live,...results.stress,...results.frames]){
 assert.equal(x.series.length,190);assert.equal(x.series[99][0],2126);
 assert.equal(x.series[99][1],x.century.net);assert.equal(x.series.at(-1)[1],x.millennium.net);
 assert.equal(x.identity.century,x.identity.millenniumPrefix);
 for(const period of ['century','millennium']){
  const row=x[period];assert.equal(row.collections-row.opex-row.capex,row.net);
  assert.equal(row.alphaNet+row.participants+row.ecosystem,row.net);
  for(const [k,d] of Object.entries(row.delta))assert.equal(d,row[k]-results.baseline[period][k]);
 }
}
for(const x of results.frames)for(const k of ['century','millennium'])assert.equal(x[k].sha256,anchors[x.id][k]);
console.log(JSON.stringify({invalidInputsRejected:refusals,preEffectiveMonthsIdentical:96,sharedPrefixes:8,attributedRows:8*190,syntheticOnly:true}));
