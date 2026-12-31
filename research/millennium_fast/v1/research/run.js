'use strict';
const {simulate,base,scenarios}=require('./horizon'),{frozen,sha}=require('./setup'),{csv}=require('./century/model');
const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib');
const save=(name,data)=>fs.writeFileSync(path.join(__dirname,process.env.SAVE||'data',name),data);
const summary=[];
save('inputs.json',JSON.stringify({base,scenarios},null,2)+'\n');
for(const [key,settings] of Object.entries(scenarios)){
 const source=settings.from||key,prefix=frozen(source);
 const {out,totals}=simulate(prefix,settings);
 const header=Object.keys(out[0]).join(',');
 if(Object.keys(out.at(-1)).join(',')!==header)throw Error(Object.keys(out.at(-1))+'\n'+header);
 const raw=csv(out);
 save(key+'.csv.gz',z.gzipSync(raw,{level:3}));
 summary.push({key,source,...totals,prefix:sha(csv(prefix)),sha256:sha(raw)});
 console.log(key,JSON.stringify(totals));
}
save('summary.csv',csv(summary));
