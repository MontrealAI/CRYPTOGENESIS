/* Execute one independent process per trajectory. No network. */
const fs=require('fs'),path=require('path'),z=require('zlib'),crypto=require('crypto'),assert=require('assert/strict');
const {runLong,base,csv,closeLong,verifyPrefix}=require('./projection');
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const dir=process.argv[2], profile=process.argv[3];
assert(['framed','single','monthly'].includes(profile));
const config={...base,track:1,frame:profile};
const brief=runLong(config,[],1200),long=runLong(config,[],12000);
assert(verifyPrefix(brief,long));
const full=csv(long),short=csv(brief);
const summary=a=>({...closeLong(a),service:a.at(-1).activeMonths,at115:a.filter(x=>x.n==115&&x.verified).length,
 firstRefusal:a.find(x=>x.frameBlocked)?.date||null,first115:a.find(x=>x.n===115)?.date||null,
 maxSeats:Math.max(...a.map(x=>x.n)),risk:a.at(-1).riskBound,
 ...Object.fromEntries(['instructions','blocks','securityUSD','accepted','alphaNet','traffic','stored','verifications'].map(k=>[k,a.reduce((s,x)=>s+BigInt(x[k]),0n).toString()]))});
const row={name:'fast-'+profile,key:'fast',profile,config,effects:[],short:hash(short),full:hash(full),shared:1200,century:summary(brief),millennium:summary(long)};
if(profile==='monthly'){
 assert.equal(row.full,require('../living/data/pairs.json').find(a=>a.name==='fast-measured').full);
}else{
 const f=k=>path.join(dir,row.name+k);
 fs.writeFileSync(f('.csv.gz'),z.gzipSync(full,{level:8}));
 fs.writeFileSync(f('.json'),JSON.stringify(row,null,2)+'\n');
}
console.log(row.name,row.century,row.millennium);
