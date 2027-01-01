'use strict';
// JSON is input only. Each time path shares one first-century state.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {sha,root,bridge,pins}=require('./build');
const base=root(),adapters=bridge(base);
const original=require(path.join(base,'century/model')),horizon=require(path.join(base,'horizon'));
const century=require('./adapted/century/model'),millennium=require('./adapted/horizon');
const anchors=require('./anchors.json');
const fields=['accepted','onchain','collections','opex','net','chainNet','alphaNet','capex','securityUSD','transactions','blocks','disputed','rejected','beneficiaryUSD','participants','ecosystem','verified'];
const sides='frontier security ecosystem treasury founder buyer seller fees duty'.split(' ').map(x=>x+'Atoms');
const allowed=['computeBps','energyBps','costBps','manufacturingBps','demandBps','opportunityBps','agiMonth','asiMonth'];
function check(ok,why){if(!ok)throw Error(why)}
function sorted(x){return Array.isArray(x)?x.map(sorted):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,sorted(x[k])])):x}
const digest=x=>sha(JSON.stringify(sorted(x)));
function shape(x,fields,opt=[]){
 check(x&&Object.getPrototypeOf(x)===Object.prototype&&fields.every(k=>Object.hasOwn(x,k))&&Object.keys(x).every(k=>fields.includes(k)||opt.includes(k)),'schema');
}
function id(x){return typeof x==='string'&&/^[a-zA-Z0-9][a-zA-Z0-9.:_-]{0,119}$/.test(x)}
function date(x){return typeof x==='string'&&/^\d{4}-\d\d-\d\d$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x}
function month(x){check(typeof x==='string'&&/^\d{4}-(0[1-9]|1[0-2])$/.test(x),'month');return (+x.slice(0,4)-2027)*12+Number(x.slice(5))-1}
function validate(conf,approvals,fixture=false){
 shape(conf,['version','asOf','mode','changes'],['frame']);
 check(id(conf.version)&&date(conf.asOf)&&Array.isArray(conf.changes),'metadata');
 check((fixture?conf.mode==='stress':['live','conditional'].includes(conf.mode)),'mode');
 const frame=Object.hasOwn(conf,'frame')?conf.frame:'none';
 check(['none','monthly','persistent'].includes(frame)&&(conf.mode!=='live'||frame==='none'),'frame is a counterfactual');
 if(!fixture){
  shape(approvals,['version','approved']);
  check(approvals.version===conf.version&&Array.isArray(approvals.approved)&&approvals.approved.length===conf.changes.length,'approval set');
 }
 const used=new Set(),intervals={},dates={agi:6,asi:36};
 const schedule=[];
 for(const c of conf.changes){
  shape(c,['id','effective','parameter','value','evidence'],['until']);
  check(id(c.id)&&!used.has(c.id),'change identifier');used.add(c.id);
  check(Array.isArray(c.evidence)&&c.evidence.length&&c.evidence.every(id)&&new Set(c.evidence).size===c.evidence.length,'evidence IDs');
  const k=c.parameter,v=c.value,start=month(c.effective),end=Object.hasOwn(c,'until')?month(c.until):12000;
  check(allowed.includes(k)&&Number.isSafeInteger(v)&&start>=0&&start<end&&end<=12000,'parameter or time');
  if(!fixture){
   const matches=approvals.approved.filter(a=>a&&digest(a.change||null)===digest(c));
   check(matches.length===1,'not individually approved '+c.id);
   const a=matches[0];shape(a,['change','reviewed','scope','direct','independent','measured','authorized']);
   check(a.scope===k&&a.direct===true&&a.independent===true&&a.measured===true&&a.authorized===true,'measurement, independence or scope');
   check(date(a.reviewed)&&a.reviewed<=conf.asOf&&a.reviewed<=c.effective+'-01','date or hindsight');
  }
  (intervals[k]??=[]).forEach(([a,b])=>check(b<=start||end<=a,'overlapping evidence'));
  intervals[k].push([start,end]);
  if(k.endsWith('Month')){
   const term=k.slice(0,3);
   check(conf.mode!=='live'&&!Object.hasOwn(c,'until')&&start<=Math.min(dates[term],v)&&v<1200&&v>=0,'conditional timeline');
   dates[term]=v;
  }else{
   check(v>=1000&&v<=30000,'unsupported extrapolation');
   schedule.push({k,v,start,end});
  }
 }
 check(dates.agi<dates.asi,'event order');
 return {dates,schedule,frame};
}
function calibrated({frame,schedule}){
 let failed=false;
 const rate=(x,n,d,up=false)=>{
  if(n===d)return x;
  check(Number.isSafeInteger(x)&&x>=0,'noninteger exposure');
  const a=BigInt(x)*BigInt(n),b=BigInt(d);
  return Number((a+(up?b-1n:0n))/b);
 };
 const at=t=>{
  const x={computeBps:10000,energyBps:10000,manufacturingBps:10000,costBps:10000,demandBps:10000,opportunityBps:10000};
  for(const {k,v,start,end} of schedule)if(start<=t&&t<end)x[k]=v;
  return {
   opportunity(base){if(t===1199)at.unscaledOpportunity=base;return rate(base,x.opportunityBps,10000)},
   demand:base=>rate(base,x.demandBps,10000),
   cost:base=>rate(base,x.costBps,10000,true),
   compute:available=>Math.floor(available*5000/x.computeBps),
   computeNeeded:(target,intelligence)=>Math.ceil(target*x.computeBps/(5000*intelligence)),
   plant:available=>Math.floor(available*10000/x.manufacturingBps),
   plantsNeeded:target=>Math.ceil(target*x.manufacturingBps/100000),
   energy:available=>Math.floor(available*10000/x.energyBps),
   energyNeeded:target=>Math.ceil(target*x.energyBps/10000),
   frame(q){
    const exceeds=bytes(q)>2097152;failed ||= exceeds;
    return frame==='none'||(frame==='monthly'?!exceeds:!failed);
   }
  };
 };
 return at;
}
function bytes(q){return q===0?0:27240*q+1+Math.min(q,9)+2*Math.max(0,Math.min(q-9,90))+3*Math.max(0,q-99)}
function replay(conf,approvals,fixture=false,direct=false){
 const settings=validate(conf,approvals,fixture),at=calibrated(settings);
 if(direct)check(!conf.changes.length&&settings.frame==='none','direct path');
 const prefix=direct?original.run(original.cases.fast):century.run(settings.dates,at);
 const {out}=direct?horizon.simulate(prefix,{}):millennium.simulate(prefix,{},true,null,null,at);
 const col=Object.keys(prefix[0]),csv=original.csv;
 check(prefix.length===1200&&out.length===12000,'clock');
 const first=csv(prefix);
 const projected=[col.join(','),...out.slice(0,1200).map(r=>col.map(k=>r[k]).join(','))].join('\n')+'\n';
 check(first===projected,'forked first century');
 const initial=sha(first),extended=sha(csv(out));
 const sums=Object.fromEntries(fields.map(k=>[k,0]));
 const year=[],milestones={};let past=0,previousEscrow=0,priorCash=1000000000,orders=0,annualAccepted=0,annualOnchain=0,annualCapex=0,annualSecurity=0;
 let short,firstOversize=null,firstRefusal=null,blocked=0,agi=null,asi=null;
 for(const r of out){
  const t=r.t;
  if(r.phase===1&&agi===null)agi=r.date;
  if(r.phase===2&&asi===null)asi=r.date;
  const oversize=bytes(r.q)>2097152;
  if(firstOversize===null&&oversize)firstOversize=r.date;
  const veto=settings.frame==='monthly'?oversize:settings.frame==='persistent'&&firstOversize!==null;
  if(veto){blocked++;if(!firstRefusal)firstRefusal=r.date;check(!r.verified&&!r.securityUSD&&!r.onchain&&!r.award,'frame breach')}
  for(const k of fields){sums[k]+=r[k];check(Number.isSafeInteger(sums[k]),'unsafe quantity '+k)}
  check(r.net===r.collections-r.opex-r.capex&&r.net===r.chainNet+r.outsideNet&&r.alphaNet===r.net-r.ecosystem-r.participants&&r.cum===sums.net,'net');
  check(r.cash===priorCash+r.alphaNet&&r.opening===priorCash&&r.refund===previousEscrow&&r.disputed*r.price===r.escrow,'cash');
  check(r.cash+r.buyers+r.escrow+sums.opex+sums.capex+sums.ecosystem+sums.participants===6000001000000000,'USD total');
  check(sides.reduce((s,k)=>s+BigInt(r[k]),0n)===10n**18n&&sides.every(k=>BigInt(r[k])>=0n),'atom total');
  check(r.first===orders+1&&r.last===orders+r.attempts&&r.accepted===r.onchain+r.offchain&&r.attempts===r.accepted+r.disputed,'order identities');
  if(t>=1200)check(r.kWh<=r.gridKWh+r.orbit*1000&&r.oreLeft>=0,'physical');
  previousEscrow=r.escrow;priorCash=r.cash;orders=r.last;
  annualAccepted+=r.accepted;annualOnchain+=r.onchain;annualCapex+=r.capex;annualSecurity+=r.securityUSD;
  if(t%12===11){
   check(r.annual===r.cum-past&&r.annual===r.ttm,'annual');past=r.cum;
   if(t<1200||t%120===119)year.push([2027+Math.floor(t/12),r.cum,r.annual,annualAccepted,annualOnchain,annualCapex,annualSecurity]);
   annualAccepted=annualOnchain=annualCapex=annualSecurity=0;
  }
  if([11,35,47,119,1199,11999].includes(t))milestones[r.date]={net:r.cum,accepted:sums.accepted,onchain:sums.onchain,annual:r.annual,n:r.n,q:r.q};
  if(t===1199)short={sha256:initial,...sums,refund:r.escrow,cash:r.cash};
 }
 const result={version:conf.version,asOf:conf.asOf,mode:conf.mode,frame:settings.frame,changes:conf.changes,century:short,
   millennium:{sha256:extended,...sums,refund:previousEscrow,cash:priorCash},series:year,milestones,agi,asi,firstOversize,firstRefusal,blocked,
   identity:{calibration:digest(conf),approvals:fixture?null:digest(approvals),century:initial,millenniumPrefix:sha(projected),exact:true}};
 return {result,prefix: first,out};
}
function delta(item,against){
 for(const key of ['century','millennium']){
  const x=item[key],b=against[key];
  x.delta=Object.fromEntries([...fields,'refund','cash'].map(k=>[k,x[k]-b[k]]));
 }
 return item;
}
module.exports={replay,validate,delta,bytes,digest,fields,pins,adapters,anchors,original};
