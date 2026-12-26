'use strict';
// Only synthetic histories. Run with node qualification/frontier_uncertain/check-forecast.cjs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {predict} = require('./forecast.js');

function fixture(n = 18, row = i => i < 6 ? [60 + i, 100 + i, i < 4 ? 1 : i === 4 ? 0 : 5, 4]
  : [900, 500, 0, 4], demands = d => [10, 20, 30, 40, 50, 60, 100][d]) {
  const tags = {a: 't1', b: 't3', c: 't1'};
  let history = 'id,cores,limit,seconds,watts,status,allocated\n';
  for (let i = 0; i < n; i++) {
    tags['h' + i] = i < 6 ? 't1' : 't2';
    history += 'h' + i + ',3,60,' + row(i).join(',') + '\n';
  }
  const jobs = 'id,cores,limit\na,3,60\nb,3,60\nc,4,58\n';
  let meter = 'date,time,watts\n';
  for (let i = 0; i < 1008; i++) {
    const time = new Date(Date.UTC(2024, 1, 24, 0, i * 10)).toISOString();
    meter += time.slice(0, 10) + ',' + time.slice(11, 16) + ',' + demands(Math.floor(i / 144), i % 144) + '\n';
  }
  return {date: '2024-03-02', meter, history, jobs, tags, cap: 2500, tariff: 15,
    kW: 50, value: 100, penalty: 20, proposed: 720};
}

const q = fixture(), original = JSON.stringify(q);
const answer = predict(q), [a, b, c] = answer.jobs;
assert.equal(JSON.stringify(q), original);
assert.deepEqual(answer, predict(q));
assert.deepEqual(answer.jobs.map(j => j.id), ['a', 'b', 'c']);
assert.deepEqual(a.series, {seconds: 62, watts: 102, success: 667, upperSeconds: 65, upperWatts: 105});
assert.deepEqual(a.sample[5], [65, 105, 5, 4]);
assert.equal(a.sample.length, 6);
assert.equal(b.sample.length, 18); // No matching tag. Same exact request.
assert.equal(c.sample.length, 18); // No exact request. Same power-of-two / time bucket.
assert.deepEqual(a.simple, {seconds: 900, watts: 500, success: 222, upperSeconds: 900, upperWatts: 500});
assert.deepEqual(a.simple, b.series);
assert.ok(a.neighbor.seconds < b.neighbor.seconds);
assert.deepEqual(predict({...q, tags: {}}).jobs[0].series, b.series);
const renamed = Object.fromEntries(Object.entries(q.tags).map(([k, v]) => [k, v + '999']));
assert.deepEqual(predict({...q, tags: renamed}), answer);
assert.deepEqual(predict({...q, jobs: 'id,cores,limit\n', tags: {}}).jobs, []);
assert.deepEqual(predict({...q, meter: '\uFEFF' + q.meter.replaceAll('\n', '\r\n')}), answer);
assert.equal(answer.week.length, 7);
assert.ok(answer.week.every(day => day.length === 144));
assert.equal(answer.meter.length, 144);
assert.deepEqual(answer.meter[60], {
  simple: {watts: 40, upperWatts: 100}, series: {watts: 40, upperWatts: 100},
  calibrated: {watts: 30, upperWatts: 100}, neighbor: {watts: 60, upperWatts: 100}
});
const pulse = predict(fixture(8, undefined, (_, slot) => slot === 60 ? 300 : 0));
assert.deepEqual(pulse.meter[60].simple, {watts: 300, upperWatts: 300});
assert.deepEqual(pulse.meter[60].series, {watts: 0, upperWatts: 300});
assert.deepEqual(pulse.jobs[0].calibrated, pulse.jobs[0].series);

// The calibration tail must not move the fitted medians or success estimate.
const split = fixture(17, i => i < 8 ? [60, 100, 1, 1] :
  i === 16 ? [180, 300, 0, 2] : [120, 200, 0, 2]);
const fitted = predict({...split, tags: {}}).jobs[0];
assert.deepEqual(fitted.calibrated, {seconds: 60, watts: 100, success: 1000, upperSeconds: 180, upperWatts: 300});
assert.equal(fitted.series.seconds, 120);
const outlier = fixture(80, i => i < 60 ? [60, 100, 1, 1] :
  i === 79 ? [600, 500, 1, 1] : [120, 150, 1, 1]);
assert.equal(predict({...outlier, tags: {}}).jobs[0].calibrated.upperSeconds, 120); // rank 19 of 20
const recent = predict({...fixture(70, i => [i + 1, 200, 1, 4]), tags: {}}).jobs[0];
assert.equal(recent.sample.length, 64);
assert.equal(recent.sample[0][0], 7);
assert.equal(recent.series.seconds, 38);
assert.equal(recent.simple.seconds, 35);

for (const bad of [
  {future: []}, {date: '2024-02-30'}, {date: '2024-03-03'}, {proposed: 841}, {cap: 150},
  {value: -1}, {tariff: 1.5}, {kW: true}, {penalty: 10001}, {tags: null}, {tags: []},
  {tags: {a: 't1'}}, {tags: {...q.tags, a: 'name'}}, {tags: {...q.tags, extra: 't1'}},
  {meter: q.meter.replace('2024-02-24', q.date)}, {meter: q.meter.replace('00:10', '00:00')},
  {meter: q.meter.replace(',10\n', ',1000001\n')}, {meter: q.meter + '\n'},
  {jobs: q.jobs + 'h0,3,60\n'}, {jobs: q.jobs + 'a,3,60\n'}, {jobs: q.jobs + 'x,3,60,1\n'},
  {jobs: 'id,cores,limit\nx,0,1\n'}, {jobs: 'id,cores,limit\nx,1,1441\n'},
  {history: fixture(7).history}, {history: q.history.replace(',100,1,', ',0,1,')},
  {history: q.history.replace(',100,1,', ',100,3,')}, {history: 'x'.repeat(524288)}
]) assert.throws(() => predict({...q, ...bad}));

const full = fixture(5000, () => [604800, 100000, 5, 65536]);
full.tags = {};
full.jobs = 'id,cores,limit\n' + Array.from({length: 64}, (_, i) => 'q' + i + ',32768,1440\n').join('');
const large = predict(full);
assert.equal(large.jobs.length, 64);
for (const j of large.jobs) {
  for (const kind of ['simple', 'series', 'calibrated', 'neighbor']) {
    assert.deepEqual(j[kind], {seconds: 604800, watts: 100000, success: 0, upperSeconds: 604800, upperWatts: 100000});
  }
}
assert.throws(() => predict({...full, jobs: full.jobs + 'extra,1,1\n'}), /count/);
assert.throws(() => predict({...full, history: full.history + 'extra,1,1,1,1,1,1\n'}), /count/);

// Browser script execution with no Node imports in the forecast itself.
const js = fs.readFileSync(require.resolve('./forecast.js'), 'utf8');
const browser = vm.runInNewContext(js + '\nJSON.stringify(Forecast.predict(input))', {input: q});
assert.deepEqual(JSON.parse(browser), answer);
console.log('PASS · synthetic history, chronology, bounds, tags, meter, validation and browser parity');
