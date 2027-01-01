const R=require('../review'),assert=require('node:assert/strict'),{runLong,base}=require('../long'),ed=require('../history/editions.json');
assert.deepEqual(R.compile(ed,base),[]);
// Synthetic interface vectors only. No measured or authorized transfer.
const pin=i=>String(i).padStart(64,'0');
const a={id:'synthetic',precommit:pin(1),primary:pin(2),independent:pin(3),comparator:pin(4),costing:pin(5),transfer:pin(6),review:pin(7),criticalPath:pin(8),
 sector:'training',state:'reviewed-scenario',qualityPreserved:true,licensed:true,independentReplay:true,negativeCasesIncluded:true,
 shareBps:5000,upperRatioBps:8000,overheadBps:100,start:0,months:36,setupUSD:500000,monthlyUSD:20000,
 reviewedAt:'2026-12-30T00:00:00Z',observedAt:'2026-12-29T00:00:00Z',shiftMilestones:true};
const compile=(...x)=>R.compile({...ed,reviewedTransfers:x},base);
const examples=[{primary:pin(3)},{overheadBps:-1},{state:'watch'},{licensed:false},{start:13},{qualityPreserved:false},{independentReplay:false},{negativeCasesIncluded:false},{review:undefined},{observedAt:'2027-02-01'},{sector:'purchases',shiftMilestones:false},{sector:'inference'},{sector:'unknown'},{criticalPath:pin(6)}];
for(const k of examples)assert.throws(()=>compile({...a,...k}));
assert.throws(()=>compile(a,a));
const effects=compile(a),rows=runLong(base,effects,1200);
assert.equal(rows[0].asiMonth,33);assert.equal(rows[0].evidenceUSD,520000);assert.equal(rows[1].evidenceUSD,20000);assert.equal(rows[36].evidenceUSD,0);
assert.equal(runLong(base,compile({...a,setupUSD:8e15}),1200)[0].evidenceUSD,0);
for(const sector of ['training','manufacturing','energy','materials','inference','science','invention','purchases']){
 const plan=compile({...a,sector,shiftMilestones:false,incrementalBuyerEvidence:pin(9),externalCollected:true,duplicationRemoved:true,maxSupportedDemandBps:10300});
 if(sector==='purchases')assert.equal(plan[0].demandBps,10300)
}
console.log('No empirical promotion, 15 negative vectors refused, eight channels checked. Synthetic funded, deferred and expiry cases matched.');
