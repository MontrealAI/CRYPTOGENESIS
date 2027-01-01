'use strict';
const {simulate,scenarios}=require('./horizon'),m=require('./century/model');
const fs=require('node:fs'),z=require('node:zlib'),hash=x=>require('node:crypto').createHash('sha256').update(x).digest('hex');
const [kit,src,dest]=process.argv.slice(2);
const read=f=>z.gunzipSync(fs.readFileSync(f));
for(const [probe,mode] of ['v1','monthly','persistent'].entries()){
 const folder=dest+'/'+mode;
 if(probe)fs.mkdirSync(folder,{recursive:true});
 const summary=[];
 for(const [key,settings] of Object.entries(scenarios)){
  const source=settings.from||key;
  const rows=m.run({...m.cases[source],probe}),prefix=m.csv(rows);
  const pin=probe?src+'/constrained/'+source+'-'+mode+'.csv.gz':kit+'/research/century/data/'+source+'.csv.gz';
  if(!read(pin).equals(Buffer.from(prefix)))throw Error('predecessor '+key);
  const {out,totals}=simulate(rows,{...settings,probe});
  const raw=Buffer.from(m.csv(out));
  if(!probe){
    if(!read(kit+'/research/data/'+key+'.csv.gz').equals(raw))throw Error('published reference '+key);
    continue;
  }
  fs.writeFileSync(folder+'/'+key+'.csv.gz',z.gzipSync(raw,{level:5}));
  summary.push({key,source,...totals,prefix:hash(prefix),sha256:hash(raw)});
  console.log(mode,key,totals.goodMonths,totals.onchain,totals.net);
 }
 if(probe)fs.writeFileSync(folder+'/summary.csv',m.csv(summary));
}
