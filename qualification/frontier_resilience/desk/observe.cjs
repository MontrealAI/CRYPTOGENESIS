'use strict';
// The timer covers a received request, not process startup or pipe I/O.
const {decide} = require('./engine.js');
const rl = require('node:readline').createInterface({input: process.stdin, crlfDelay: Infinity});
rl.on('line', line => {
  const observations = [];
  let expected;
  for (let rep=0; rep<7; rep++) {
    const cpu=process.cpuUsage(), start=process.hrtime.bigint();
    const {csv,request}=JSON.parse(line);
    const serialized=JSON.stringify(decide(csv,request));
    const wall=Number(process.hrtime.bigint()-start), used=process.cpuUsage(cpu);
    if (rep && expected!==serialized) throw new Error('unstable decision');
    expected=serialized;
    observations.push([wall,(used.user+used.system)*1000]);
  }
  process.stdout.write(JSON.stringify({answer:JSON.parse(expected),observations,
    node:process.version,rss_kib:process.resourceUsage().maxRSS})+'\n');
});
