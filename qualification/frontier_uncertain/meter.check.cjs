// Offline Node regression checks for the same meter code embedded in the HTML.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {analyze,maxBytes}=require('./meter.js');
const sha=data=>createHash('sha256').update(data).digest('hex');
const read=name=>fs.readFileSync(path.join(__dirname,'envelope',name));
const header='date,time,watts\n';
const csv=(days,value)=>{
  const rows=[header];
  for(let i=0;i<days*1440;i++){
    const stamp=new Date(Date.UTC(2024,1,29,0,i)).toISOString().slice(0,16).replace('T',',');
    rows.push(stamp+','+value(i)+'\n');
  }
  return Buffer.from(rows.join(''));
};

// Compare JavaScript with all independent Decimal calculations and compact bytes.
const reference=JSON.parse(read('result.json')).complete;
const source=Buffer.concat([1,2,3,4,5,6].map(i=>{
  const part=read('week-0'+i+'.csv');
  assert.equal(part.subarray(0,header.length).toString(),header);
  return part.subarray(i===1?0:header.length);
}));
const full=analyze(source);
assert.equal(full.minutes,54720);
assert.equal(full.blocks.length,5472);
assert.equal(full.first,reference.first);
assert.equal(full.last,reference.last);
assert.deepEqual(Buffer.from(full.csv),read('envelope.csv'));
assert.equal(sha(full.csv),reference.envelope_sha256);
for(const cap of full.caps){
  for(const kind of ['full','mean','mean_rounded_w','max_only'])
    assert.deepEqual(full.stats[cap][kind],reference.caps_w[cap][kind]);
}

// One minute above the stated limit can vanish in an exactly equal mean.
const day=csv(1,i=>i===0?'2500.000001':i===1?'2499.999999':'2500');
const exact=analyze(day,[2500]);
assert.equal(exact.csv.split('\n')[1],'2024-02-29,00:00,2500,2500.000001,1,0.000001');
assert.deepEqual(exact.stats[2500].full,{blocks:1,minutes:1,excess_wmin:'0.000001'});
assert.equal(exact.stats[2500].mean.missed_blocks,1);
assert.equal(exact.stats[2500].mean.false_minutes,0);
assert.equal(exact.stats[2500].mean.missed_minutes,1);
const windows=Buffer.from('\ufeff'+day.toString().trimEnd().replaceAll('\n','\r\n'));
assert.equal(analyze(windows,[2500]).csv,exact.csv);
const half=analyze(csv(1,i=>i===0?'2505':'2500'),[2500]);
assert.equal(half.stats[2500].mean_rounded_w.excess_wmin,'10');
assert.equal(half.stats[2500].mean.false_minutes,9);

// This exceeds Number.MAX_SAFE_INTEGER in microwatt-minutes.
const long=analyze(csv(42,()=>'999999.999999'),[1,1000000]);
assert.equal(long.stats[1].full.excess_wmin,'60479939519.93952');
assert.equal(long.stats[1].full.minutes,60480);
assert.equal(long.stats[1000000].full.minutes,0);
assert.equal(long.last,'2024-04-10,23:59');

let invalid=0;
function rejected(bytes,code,caps){
  assert.throws(()=>analyze(bytes,caps),e=>e.message===code);
  invalid++;
}
for(const caps of [[],[0],[1,1],[1,2,3],[0.5],['2'],[1000001],[NaN],[Infinity]])
  rejected(day,'caps',caps);
rejected(Buffer.alloc(maxBytes+1),'size');
rejected(Buffer.from(header),'days');
rejected(Buffer.from(day.toString().replace('00:01','00:00')),'order');
rejected(Buffer.from(day.toString().replace('2024-02-29','2023-02-29')),'date');
rejected(Buffer.from(day.toString().replace('watts','kW')),'format');
rejected(read('partial.csv'),'days');
for(const w of ['','1e3','2500.0000001','-1','1000000.000001','1,2',' 1','NaN'])
  rejected(Buffer.from(day.toString().replace('2500.000001',w)),'watts');
process.stdout.write(JSON.stringify({status:'PASS',minutes:full.minutes,blocks:full.blocks.length,
  envelope_sha256:sha(full.csv),invalid_rejected:invalid,max_minutes:long.minutes})+'\n');
