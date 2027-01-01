/* Prospective, opt-in scenario rules. Online intake cannot enter this function. */
const Calibration=(()=>{
const must=v=>{if(!v)throw Error('invalid or unbound calibration')};
function contract(reg,proof){
 const map=new Map(reg.records.map(x=>[x.id,x]));
 const supply=map.get('alpha-1-availability'), task=map.get('qwen-harness-adapter'), step=map.get('2612.28558v1'), invention=map.get('2612.46850v1');
 must(map.size===reg.records.length&&supply.decision==='veto'&&supply.metrics.original===7&&supply.metrics.corrected===0&&supply.metrics.cases===24);
 must(task.decision==='veto'&&task.metrics.cases===12&&task.metrics.direct===12&&task.metrics.base===0&&task.metrics.adapter===0);
 must(step.decision==='watch'&&invention.decision==='watch'&&step.same_metadata_bytes&&invention.same_metadata_bytes);
 must(proof.native_limit===2097152&&proof.verified===154&&proof.modified_refused===154&&proof.rows.find(i=>i.q===77).bytes===2097626&&proof.rows.find(i=>i.q===76).bytes===2070384);
 return Object.freeze({routeGain:supply.metrics.corrected,reviewer:'direct',accepted:task.metrics.direct,
   timePermille:Math.max(630,760,510,790)+5,unsupportedHardware:true,realizedUSD:0,firstRefusal:77});
}
const profiles=['v1','screen','measured','slight','overlap','power','failure','lab'];
function plan(c,profile,review,share=10,overhead=1){
 must(profiles.includes(profile)&&Number.isInteger(share)&&share>=0&&share<=100&&Number.isInteger(overhead)&&overhead>=0&&overhead<=30);
 const config={...c,track:1,frame:['v1','screen'].includes(profile)?'v1':'monthly'};
 const edition=typeof module==='undefined'?calibrationHistory:require('./history/editions.json');
 const compiler=typeof module==='undefined'?Review:require('./review');
 const effects=profile==='measured'?compiler.compile(edition,c):[];
 if(profile==='failure')config.frame='persistent';
 if(profile!=='v1'){
  must(review.routeGain===0&&review.accepted===12&&review.reviewer==='direct'&&review.firstRefusal===77);
 }
 if(['slight','overlap','power','lab'].includes(profile)){
  // Isolate a transportable fraction. All amounts and end-to-end overlap are illustrative.
  if(profile!=='lab'){share=profile==='slight'?1:50;overhead=1}
  const duration=100000-share*(1000-review.timePermille)+1000*overhead;
  const computeBps=Math.floor(1e9/duration);
  const months=36;
  const adjust=k=>k>=12000?0:Math.ceil(Math.min(k,months)*duration/100000)-Math.min(k,months);
  effects.push({id:'ELSA-transfer-assumed',start:0,months,setupUSD:500000,monthlyUSD:20000,computeBps,
    agiDelta:adjust(c.agi),asiDelta:adjust(c.asi)});
  if(profile==='power')effects.push({id:'physical-delay-assumed',start:0,months:36,lagDelta:4,energyBps:7000,materialsBps:8500});
 }
 return {config,effects};
}
return {plan,profiles,contract};
})();
if(typeof module!=='undefined')module.exports=Calibration;
