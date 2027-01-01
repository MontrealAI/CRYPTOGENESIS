'use strict';
// Read-only re-execution. No downloaded code or CSV data is redistributed.
// Usage: node --max-old-space-size=700 replay.cjs PATH_TO_CENTURY_LIVING_KIT
const fs = require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const hash = data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const baseDir=path.resolve(process.argv[2]);
const read = name=>fs.readFileSync(path.join(baseDir,name));
const manifest = read('SHA256SUMS.txt');
assert.equal(hash(manifest),'4dcfc3cbdfddb4860f14c0b4671400ec307b8b9bba4496da4f2149b3c8a7bc0c');
const files = manifest.toString().trim().split('\n');
for(const line of files){
 const [expected,name]=line.split('  ');
 assert.equal(hash(read(name)),expected,name);
}
const inputs = name=>JSON.parse(read(name));
const C=require(path.join(baseDir,'calibrate.js'));
const {base,cases,runLong,csv,closeLong}=require(path.join(baseDir,'long.js'));
const review=C.contract(inputs('sources/register.json'),inputs('sources/map.json'));
const index=inputs('data/pairs.json');
const found = new Set(), paths={};
function replay(name){
 const {key,profile}=name, id=key+'-'+profile;
 assert.equal(name.name,id);assert(!found.has(id));found.add(id);
 const params=C.plan({...base,...cases[key]},profile,review);
 assert.deepEqual(params,{config:name.config,effects:name.effects});
 const short=runLong(params.config,params.effects,1200), long=runLong(params.config,params.effects,12000);
 assert.equal(short.length,1200);assert.equal(long.length,12000);
 const first=csv(short),whole=csv(long);
 assert.equal(first,csv(long.slice(0,1200)));
 assert.equal(hash(first),name.short);assert.equal(hash(whole),name.full);
 const copy=require('node:zlib').gunzipSync(read('data/'+id+'.csv.gz'));
 assert(Buffer.from(whole).equals(copy),id+' monthly CSV differs');
 const closing=closeLong(short);
 for(const k of Object.keys(closing))assert.equal(closing[k],name.century[k]);
 assert.deepEqual(closeLong(long),name.millennium);
 paths[id]={first1200:hash(first),full12000:hash(whole)};
 console.error(found.size+'/'+index.length,id);
}
for(const rec of index) replay(rec);
assert.equal(found.size,36);
assert.equal(paths['fast-v1'].full12000,paths['fast-screen'].full12000);
process.stdout.write(JSON.stringify({status:'PASS',source:'b5eaaa73ae66d8a4be88556f67571d004bcdb1aa',manifestSha256:hash(manifest),filesChecked:files.length,pairsSha256:hash(read('data/pairs.json')),profiles:found.size,firstCenturyRows:1200*found.size,fullRows:12000*found.size,paths},null,2)+'\n');
