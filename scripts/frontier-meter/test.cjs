'use strict';
// Run from the project root. These are historical or synthetic tests only.
const {readFileSync} = require('node:fs');
const {block, audit} = require('./audit.cjs');
const data = name => readFileSync('qualification/frontier_uncertain/envelope/' + name, 'latin1');
const csv = data('envelope.csv');
function check(ok, message) { if (!ok) throw new Error(message); }
function same(a,b) { check(JSON.stringify(a) === JSON.stringify(b), JSON.stringify({a,b})); }

// Independent oracle. Enumerate all unordered ten-minute samples, then group
// by what survives compression. No formulas for the expected bounds.
function histograms(high, visit) {
  const values = Array(10);
  function fill(i, floor) {
    if (i === values.length) return visit(values);
    for (let x=floor; x<=high; ++x) {
      values[i] = x;
      fill(i+1,x);
    }
  }
  fill(0,0);
}
function sum(v) { return v.reduce((a,b) => a+b,0); }
function measure(v,t) {
  let n=0, s=0;
  for (const x of v) if (x>t) { n++; s+=x-t; }
  return [t,n,s];
}
function exhaustive() {
  let cases = 0;
  for (const caps of [[2,5],[3],[4,8],[]]) {
    const groups = new Map();
    histograms(8, v => {
      const total=sum(v), peak=v[9], cuts=caps.map(t => measure(v,t));
      const key=[total,peak,...cuts.flat()].join(',');
      if (!groups.has(key)) {
        groups.set(key,{total,peak,cuts,range:Array.from({length:9},()=>[Infinity,0,Infinity,0])});
      }
      groups.get(key).range.forEach((r,t) => {
        const [,n,s]=measure(v,t);
        r[0]=Math.min(r[0],n); r[1]=Math.max(r[1],n);
        r[2]=Math.min(r[2],s); r[3]=Math.max(r[3],s);
      });
    });
    for (const {total,peak,cuts,range} of groups.values()) {
      range.forEach((r,t) => { same(block(total,peak,cuts,t),r); ++cases; });
    }
  }
  same(cases,238140);
  return cases;
}

// The maximum is part of the record, so every feasible reconstruction of a
// record with peak <=4 is represented in the complete 0..4 reference set.
function perturb() {
  const valid=new Map(), tried=new Set();
  histograms(4, v => {
    const fields=[sum(v),v[9],...measure(v,1).slice(1),...measure(v,3).slice(1)];
    valid.set(fields.join(','),fields);
  });
  let refused=0;
  for (const fields of valid.values()) {
    for (let i=0; i<6; ++i) for (const d of [-3,-1,1,3]) {
      const row=fields.slice();
      row[i]+=d;
      if (row.some((x,j)=>x<0 || x>[40,4,10,30,10,10][j])) continue;
      const key=row.join(',');
      if (tried.has(key)) continue;
      tried.add(key);
      const [s,p,n,x,m,y]=row;
      let accepted=true;
      try { block(s,p,[[1,n,x],[3,m,y]],2); }
      catch (err) { accepted=false; refused++; }
      check(accepted === valid.has(key),'feasibility mismatch for '+key);
    }
  }
  same([tried.size,refused],[13420,12442]);
  return {impossible_rejected:refused, possible_kept:tried.size-refused};
}

function micro(s) {
  const [whole,frac='']=s.split('.');
  return BigInt(whole)*1000000n + BigInt(frac.padEnd(6,'0'));
}

function historical() {
  const expected=JSON.parse(data('result.json')).complete;
  const minutes=Array.from({length:6},(_,i)=>
    data('week-0'+(i+1)+'.csv').trimEnd().split('\n').slice(1)
  ).flat().map(s=>Number(micro(s.slice(17))));
  same(minutes.length,54720);
  const queries=[1,200,500,1000,2000,2199,2200,2201,2250,2300,2350,2400,2450,
    2499,2500,2501,3000,4000,999999,1000000];
  let midpoint;
  for (const watts of queries) {
    const result=audit(csv,watts), t=watts*1e6;
    let lower=0, upper=0, real=0, hits=0, ambiguous=0, base=0;
    let realEnergy=0n, lowEnergy=0n, highEnergy=0n;
    for (let i=0; i<minutes.length; i+=10) {
      const v=minutes.slice(i,i+10), s=sum(v), p=Math.max(...v);
      const [,n,x]=measure(v,t);
      const [a,b,c,d]=block(s,p,[measure(v,2200e6),measure(v,2500e6)],t);
      const [a0,b0,c0,d0]=block(s,p,[],t);
      check(a<=n && b>=n && c<=x && d>=x,'outside interval at minute '+i);
      check(a>=a0 && b<=b0 && c>=c0 && d<=d0,'wider than mean and peak alone');
      base+=b0-a0; lower+=a; upper+=b; real+=n;
      lowEnergy+=BigInt(c); highEnergy+=BigInt(d); realEnergy+=BigInt(x);
      if (n) hits++;
      if (a!==b || c!==d) ambiguous++;
    }
    const m=result.minutes_over, e=result.excess_wmin;
    same([m.min,m.max,hits,ambiguous],[lower,upper,result.affected_blocks,result.ambiguous_blocks]);
    check(micro(e.min)===lowEnergy && micro(e.max)===highEnergy &&
      lowEnergy<=realEnergy && realEnergy<=highEnergy, 'wrong aggregate excess');
    if (expected.caps_w[watts]) {
      const pin=expected.caps_w[watts].full;
      same([m.min,m.max,e.min,e.max,ambiguous],[pin.minutes,pin.minutes,pin.excess_wmin,pin.excess_wmin,0]);
    }
    if (watts===2350) {
      same([base,lower,real,upper,ambiguous],[1897,2028,2069,2138,45]);
      midpoint={mean_peak_width:base, lower, real, upper, ambiguous};
    }
  }
  return {block_queries:queries.length*minutes.length/10, midpoint};
}

function files() {
  const lines=csv.trimEnd().split('\n').slice(0,145), day=lines.join('\n');
  let refused=0;
  function invalid(input,cap=2350) {
    try { audit(input,cap); } catch (err) { ++refused; return; }
    throw new Error('unexpected acceptance of inconsistent CSV or limit');
  }
  const row=fields=>[lines[0],'2016-11-07,00:00,'+fields,...lines.slice(2)].join('\n');
  // Impossible peak, threshold equality, inverted counts, inconsistent excess,
  // a missing observation implied by the peak, precision overflow, bad range.
  for (const r of ['0,1,0,0,0,0','2200,2200,0,0,1,0','2501,2501,10,10,9,2709',
    '2501,2501,10,10,10,3009','2200,2200,0,0,0,1','2200,2200.0000001,0,0,0,0',
    '1000000,1000000,10,9975000,10,9978001']) invalid(row(r));
  invalid(day.replaceAll('2200w','2500w'));
  invalid(day.replace(',00:00,',',00:10,'));
  invalid(lines.slice(0,-1).join('\n'));
  invalid(day.replaceAll('2016-11-07','2016-11-31'));
  invalid(day.replace('mean_w','méan_w'));
  for (const cap of [0,1.01,'1',1000001,NaN,Infinity]) invalid(day,cap);
  same(audit(day,2350),audit(day.replaceAll('\n','\r\n')+'\r\n',2350));
  // Forty-two days at the maximum exceed Number.MAX_SAFE_INTEGER in microW min.
  const long=['date,time,mean_w,max_w,minutes_over_1000000w,excess_1000000w_wmin'];
  for (let i=0; i<42*144; ++i) {
    const stamp=new Date(Date.UTC(2024,1,29,0,i*10)).toISOString().slice(0,16).replace('T',',');
    long.push(stamp+',999999.999999,999999.999999,0,0');
  }
  const high=audit(long.join('\n'),1);
  same([high.last,high.excess_wmin.min,high.excess_wmin.max,high.minutes_over.min],
    ['2024-04-10','60479939519.93952','60479939519.93952',60480]);
  return refused;
}

console.log(JSON.stringify({bound_vectors:exhaustive(), ...perturb(), ...historical(),
  invalid_files_or_limits_refused:files()},null,2));
