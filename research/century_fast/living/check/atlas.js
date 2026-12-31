'use strict';
const fs=require('fs'),path=require('path'),a=require('../observe.js'),assert=require('assert/strict');
(async()=>{
 const p=process.argv[2], receipt=JSON.parse(fs.readFileSync(path.join(p,'atlas-release.json'))),bytes=fs.readFileSync(path.join(p,'atlas-ledger.json'));
 const snap=await a.inspect(receipt,bytes), reg=require('../sources/register.json');
 assert.equal(snap.ledger,reg.feed.ledger_sha256);
 for(const i of reg.records.filter(x=>x.primary_sha256)){
   const row=snap.rows.find(r=>r[1]===i.id);assert(row&&row[0]===i.stream&&row[3]===i.ledger_metadata_sha256&&row[2]===i.observed_at&&row[4]===i.first_public_commit&&(row[3]===i.primary_sha256)===i.same_metadata_bytes&&row[5]==='watch');
 }
 const changed=Buffer.from(bytes); changed[0]^=1;
 await assert.rejects(()=>a.inspect(receipt,changed));
 await assert.rejects(()=>a.inspect({...receipt,records:0},bytes));
 await assert.rejects(()=>a.inspect(receipt,bytes,{...receipt,content_updated_at:'2099-01-01T00:00:00Z'}));
 await assert.rejects(()=>a.inspect({...receipt,schema:'unknown'},bytes));
 const bad=async f=>{let doc=JSON.parse(bytes);f(doc);const b=Buffer.from(JSON.stringify(doc)),h=await a.sha(b);await assert.rejects(()=>a.inspect({...receipt,ledger_sha256:h},b))};
 await bad(doc=>doc.records[0]=doc.records[1]);
 await bad(doc=>{let r=doc.records.flatMap(x=>Object.values(x.sources).flat()).find(i=>i.stream==='possible-now'&&i.source==='arxiv');r.url='javascript:void(0)'});
 const s=JSON.stringify(snap,null,2)+'\n';
 if(process.argv[3]==='--save')fs.writeFileSync(path.join(__dirname,'../history/snapshot.json'),s);
 else assert.equal(s,fs.readFileSync(path.join(__dirname,'../history/snapshot.json'),'utf8'));
 console.log('Verified',snap.records,snap.rows.length,snap.vetoes,'six corruptions refused');
})().catch(e=>{console.error(e.message,e.stack.slice(0,320));process.exitCode=1});
