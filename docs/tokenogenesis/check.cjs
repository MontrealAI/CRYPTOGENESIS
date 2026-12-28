'use strict';
const fs=require('node:fs'), assert=require('node:assert/strict'), crypto=require('node:crypto');
const E=require('./engine.js');
const source=fs.readFileSync(__dirname+'/engine.js');
const blob=crypto.createHash('sha1').update('blob '+source.length+'\0').update(source).digest('hex');
assert.equal(blob,'1c0cc2348eca926b5a28580ca4de35abe1939f0b');
const seed=parseInt(blob.slice(0,8),16);
const raw=E.run(seed), trials=Array.from({length:96},(_,i)=>E.learning(E.market(seed,i,E.defaults),E.defaults));
const moves=trials.flat().filter(x=>x.gain>0);
const counter=[];
for(const result of raw){
  for(const [i,p] of result.paths.entries()){
    let cash=E.defaults.reserve;
    for(const row of p.rows){
      cash+=row.income-row.paid;
      assert.equal(cash,row.cash);
      if(row.reason==='ok'){
        assert(row.uni<0 && row.pair<0);
        assert.equal(new Set(row.owners).size,4);
        assert.equal(row.need,row.paid);
      }else{
        assert.equal(row.paid,0);
        if(!counter.some(x=>x.model===result.model && x.reason===row.reason))
          counter.push({model:result.model,i,...row});
      }
    }
  }
}
const digest=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex');
const summary={blob,seed,pathsSHA256:digest({raw,trials}),quoteGainPeriods:moves.length,
  maxQuoteGain:Math.max(0,...moves.map(x=>x.gain)),
  score:raw.map(({paths,...x})=>x),counter};
const target=__dirname+'/confirmation.json';
if(process.argv.includes('--record')) fs.writeFileSync(target,JSON.stringify(summary,null,2)+'\n');
assert.deepEqual(JSON.parse(JSON.stringify(summary)),JSON.parse(fs.readFileSync(target)));
if(process.argv.includes('--full')) console.log(JSON.stringify({raw,trials}));
else console.log(JSON.stringify({...summary,counter:undefined}));
const demo=E.choose(E.market(seed,0,E.defaults)[0],'adaptive',1060);
assert.equal(demo.reason,'ok');
assert.deepEqual(demo.group.map(x=>[x.p.i,x.pay]),[[0,53],[1,56],[2,51],[3,47]]);
