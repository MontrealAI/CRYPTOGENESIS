'use strict';
// Rebuild the ten unedited v1 cases. The two encoding controls use the frame-only adapter.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {root,sha}=require('./build');
const {replay,anchors,original}=require('./engine');
const {simulate,scenarios}=require(path.join(root(),'horizon'));
const report={};
for(const [id,settings] of Object.entries(scenarios)){
 const p=original.run(original.cases[settings.from||id]);
 const s=simulate(p,settings);
 report[id]={century:sha(original.csv(p)),millennium:sha(original.csv(s.out))};
 assert.deepEqual(report[id],anchors[id]);
}
for(const frame of ['monthly','persistent']){
 const x=replay({version:'v1',mode:'stress',changes:[],frame,asOf:'2026-12-31'},null,true).result;
 report[frame]={century:x.century.sha256,millennium:x.millennium.sha256};
 assert.deepEqual(report[frame],anchors[frame]);
}
assert.deepEqual(report,anchors);assert.equal(Object.keys(report).length,12);
console.log('PASS 12 references, 12 matching prefix hashes and 12 matching trajectory hashes');
