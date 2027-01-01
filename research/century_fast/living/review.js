/*
 * This compiler accepts repository-reviewed, bundled records only. Its checks
 * constrain use after human source review. A field in a web response is never
 * a grant of authorship, corroboration, rights, authority or customer consent.
 */
const Review=(()=>{
const ok=x=>{if(!x)throw Error('unsupported transfer')};
const digest=/^[a-f0-9]{64}$/,integer=Number.isSafeInteger;
const allowed={training:'computeBps',inference:'costBps',invention:'reviewBps',energy:'energyBps',materials:'materialsBps',science:'reviewBps',manufacturing:'lagDelta',purchases:'demandBps'};
function compile(edition,c){
 ok(edition.schema==='frontier-calibration-1'&&digest.test(edition.ledger)&&Array.isArray(edition.reviewedTransfers));
 const ids=new Set(),slots=new Set(),pins=new Set(),effects=[];
 for(const a of edition.reviewedTransfers){
  ok(/^[a-z0-9][a-z0-9_.-]{0,70}$/.test(a.id)&&!ids.has(a.id)&&Object.hasOwn(allowed,a.sector));
  ids.add(a.id);
  const hashes=[a.precommit,a.primary,a.independent,a.comparator,a.costing,a.transfer,a.review];
  ok(hashes.every(x=>typeof x==='string'&&digest.test(x)&&!pins.has(x))&&new Set(hashes).size===hashes.length);
  hashes.forEach(x=>pins.add(x));
  ok(a.state==='reviewed-scenario'&&a.qualityPreserved===true&&a.licensed===true&&a.independentReplay===true&&a.negativeCasesIncluded===true);
  ok([a.shareBps,a.upperRatioBps,a.overheadBps,a.start,a.months,a.setupUSD,a.monthlyUSD].every(x=>integer(x)&&x>=0));
  ok(a.shareBps>0&&a.shareBps<=10000&&a.upperRatioBps>0&&a.upperRatioBps<=30000&&a.overheadBps<=10000&&a.months>0&&a.start+a.months<=12000);
  const date=Date.parse(a.reviewedAt),at=Date.UTC(2027,a.start,1);
  ok(Number.isFinite(date)&&date<=at&&Date.parse(a.observedAt)<=date&&date<=Date.parse(edition.published+'T23:59:59Z'));
  const k=allowed[a.sector],u=10000+Math.ceil((a.upperRatioBps-10000)*a.shareBps/10000)+a.overheadBps;
  ok(u>=1&&u<=40000);
  const e={id:a.id,start:a.start,months:a.months,setupUSD:a.setupUSD,monthlyUSD:a.monthlyUSD};
  for(let t=a.start;t<a.start+a.months;t++){const key=k+'/'+t;ok(!slots.has(key));slots.add(key)}
  if(k==='lagDelta')e[k]=Math.ceil(c.lag*u/10000)-c.lag;
  else if(k==='costBps')e[k]=u;
  else {e[k]=Math.floor(1e8/u);ok(e[k]<=20000)}
  if(k==='demandBps'){
   ok(digest.test(a.incrementalBuyerEvidence)&&a.incrementalBuyerEvidence!==a.primary&&a.externalCollected===true&&a.duplicationRemoved===true);
   ok(integer(a.maxSupportedDemandBps)&&a.maxSupportedDemandBps>=0&&a.maxSupportedDemandBps<=20000);
   e[k]=Math.min(a.maxSupportedDemandBps,e[k]);
  }
  if(a.shiftMilestones){
   ok(a.sector==='training'&&digest.test(a.criticalPath)&&!pins.has(a.criticalPath)&&a.start===0);
   const delta=t=>t>=12000?0:Math.ceil(Math.min(t,a.months)*u/10000)-Math.min(t,a.months);
   e.agiDelta=delta(c.agi); e.asiDelta=delta(c.asi);
  }
  effects.push(e);
 }
 return effects;
}
return {compile};
})();
if(typeof module!=='undefined')module.exports=Review;
