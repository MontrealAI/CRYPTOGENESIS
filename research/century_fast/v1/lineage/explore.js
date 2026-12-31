'use strict';
// Independent post hoc comparison. No edits to the historical or first contest data.
const {run,csv} = require('../model.js');
const spec = require('./extension.json');
const table = [];
for (const group of ['reused','fresh']) {
  for (const [world,setting] of Object.entries(spec[group])) {
    const obs = Object.entries(spec.policies).map(([policy,choice])=>{
      const path = run({...setting,...choice});
      const total = k=>path.reduce((a,b)=>a+BigInt(b[k]),0n).toString();
      return {group,world,policy,net:path.at(-1).cum,alphaCash:path.at(-1).cash,
        accepted:total('accepted'),securityUSD:total('securityUSD'),capex:total('capex'),
        unavailable:path.filter(r=>!r.verified).length,rejected:total('rejected'),
        traffic:total('traffic'),transactions:total('transactions'),blocks:total('blocks')};
    });
    const best = Math.max(...obs.map(r=>r.net));
    for(const item of obs) table.push({...item,loss:best-item.net,regret:(best-item.net)/Math.max(1,Math.abs(best))});
  }
}
process.stdout.write(csv(table));
