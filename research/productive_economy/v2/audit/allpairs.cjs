const read = require('node:fs').readFileSync, recover = require('./recover.js'), assert=require('node:assert/strict');
async function check() {
  const output={};
  for(const [name,[src,s,p]] of Object.entries(JSON.parse(read(0,'utf8')))){
    const keys=Object.keys(s),n=keys.length;let pairs=0;
    for(let i=0;i<n;i++)for(let j=i+1;j<n;j++){
      const left={...s};delete left[keys[i]];delete left[keys[j]];
      const exact=await recover(src,left,p);
      assert.deepEqual(exact.map(e=>e.name),[keys[i],keys[j]]);
      pairs++;
    }
    const bad={...s};delete bad[keys[0]];delete bad[keys[1]];
    const alt=(p[0]==='A'?'B':'A')+p.slice(1);
    await assert.rejects(recover(src,bad,alt),/packet/);
    delete bad[keys[2]];await assert.rejects(recover(src,bad,p),/two erasures/);
    output[name]={pairs,packet:src.sha,refusals:2};
  }
  console.log(JSON.stringify(output,null,2));
}
check().catch(e=>{console.error(e);process.exitCode=1});
