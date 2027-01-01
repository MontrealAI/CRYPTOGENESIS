'use strict';
// Matched current-peer sensitivity. Writes only a local scenario into a scratch directory.
const {replay, original} = require('../engine/engine');
const path = require('node:path'), fs = require('node:fs'), z = require('node:zlib');
const folder = process.argv[2], id = 'xeon-current-peer';
if(!folder) throw Error('usage: node peer.js <directory>');
fs.mkdirSync(folder,{recursive:true});
const inputs = {version:'v1', asOf:'2026-12-31', mode:'stress', frame:'none',
  changes:[{id:'peer-compute',effective:'2027-01',until:'2028-01',parameter:'computeBps',
    value:Math.ceil(7500 + 2500 * 183397 / 191674), evidence:['mlperf-xeon-6-1']}]};
const {result,prefix,out} = replay(inputs,null,true);
for(const [key,src] of [['century',prefix],['millennium',original.csv(out)]])
  fs.writeFileSync(path.join(folder,id+'-'+key+'.csv.gz'), z.gzipSync(src,{level:3}));
fs.writeFileSync(path.join(folder,'peer.json'), JSON.stringify({id,...result},null,2)+'\n');
