'use strict';
// Regenerate frozen data anywhere, independent of local time or external services.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),z=require('node:zlib');
const century=require('./century/model');
const base=path.join(__dirname,'century'),read=p=>fs.readFileSync(path.join(base,p),'utf8');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const scores=read('data/scorecard.csv').trim().split('\n').slice(1).map(s=>s.split(','));
const input=JSON.parse(read('data/inputs.json'));
if(JSON.stringify(input)!==JSON.stringify({base:century.base,cases:century.cases})) throw Error('input mismatch');
function frozen(key){
 const rows=century.run(century.cases[key]),bytes=century.csv(rows);
 if(sha(bytes)!==scores.find(r=>r[0]===key).at(-1))throw Error('century mismatch '+key);
 return rows;
}
if(require.main===module){
 for (const key of Object.keys(century.cases)){
  const rows=frozen(key),bytes=century.csv(rows);
  fs.writeFileSync(path.join(base,'data',key+'.csv.gz'),z.gzipSync(bytes,{level:6}));
  console.log(key,rows.length,sha(bytes));
 }
}
module.exports={frozen,sha};
