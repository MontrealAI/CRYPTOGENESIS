'use strict';
// Retrospective one-minute measurements only. No site or scheduling authority.
// Each ten-minute block is independent. All powers are integer microwatts.
const MICRO = 1_000_000;
const MAX_BYTES = 2_500_000;
const reject = (ok, reason) => { if (!ok) throw new Error(reason); };

function decimal(token, places, ceiling) {
  const m = /^(0|[1-9]\d{0,7})(?:\.(\d{1,7}))?$/.exec(token);
  reject(m && (m[2] || '').length <= places, 'invalid unsigned decimal');
  const x = Number(m[1]) * 10 ** places + Number((m[2] || '').padEnd(places, '0'));
  reject(Number.isSafeInteger(x) && x <= ceiling, 'measurement outside range');
  return x;
}

// For n integers in [lo,hi] summing to s, compute tight marginal bounds.
// The minute and energy extrema may come from different reconstructions.
function band(n, s, lo, hi, t) {
  if (!n) {
    reject(s === 0, 'nonzero power in an empty band');
    return [0, 0, 0, 0];
  }
  reject(n > 0 && lo <= hi && lo*n <= s && s <= hi*n, 'infeasible count, sum or peak');
  if (hi <= t) return [0, 0, 0, 0];
  if (lo > t) return [n, n, s - n*t, s - n*t];
  // A minute over t costs at least t+1-lo above the floor. Each such
  // minute can absorb at most hi-t over the all-at-t allocation.
  const spare = s - n*lo;
  const need = Math.max(0, s - n*t);
  const min = Math.ceil(need / (hi-t));
  const max = Math.min(n, Math.floor(spare / (t+1-lo)));
  // Convex excess is maximized by filling the highest readings first.
  const filled = Math.floor(spare / (hi-lo));
  const high = filled*(hi-t) + Math.max(0, lo + spare % (hi-lo) - t);
  return [min, max, need, high];
}

// Cuts are [limit, count strictly above it, total excess] in increasing order.
// The caller validates the raw numeric types, scales and input bounds.
function block(sum, peak, cuts, target) {
  let n = 10, s = sum, lo = 0, peakOwed = true;
  const out = [0, 0, 0, 0];
  function add(row) { for (let i = 0; i < 4; ++i) out[i] += row[i]; }
  for (const [cap, above, excess] of [...cuts, [MICRO*MICRO, 0, 0]]) {
    const remaining = above*cap + excess;
    let count = n - above, total = s - remaining;
    // The recorded maximum must actually occur, not just bound the data.
    if (peakOwed && peak <= cap) {
      reject(count > 0 && lo <= peak, 'recorded maximum is absent');
      add(band(1, peak, peak, peak, target));
      --count; total -= peak; peakOwed = false;
    }
    add(band(count, total, lo, Math.min(cap, peak), target));
    lo = cap + 1;
    n = above;
    s = remaining;
  }
  return out;
}

function wattsMinutes(x) {
  const str = x.toString().padStart(7, '0');
  return (str.slice(0, -6) + '.' + str.slice(-6)).replace(/0+$/, '').replace(/\.$/, '');
}

function audit(csv, watts) {
  reject(typeof csv === 'string' && csv.length <= MAX_BYTES && !/[^\x00-\x7f]/.test(csv),
    'expected an ASCII summary CSV up to 2500000 bytes');
  reject(Number.isInteger(watts) && watts >= 1 && watts <= 1000000, 'expected a whole-watt limit');
  const lines = csv.replace(/\r\n/g, '\n').replace(/\n$/, '').split('\n');
  const head = lines.shift().split(',');
  reject([6, 8].includes(head.length) && head.slice(0,4).join(',') === 'date,time,mean_w,max_w',
    'expected a one- or two-limit summary CSV');
  const caps = [];
  for (let j=4; j<head.length; j+=2) {
    const m = /^minutes_over_([1-9]\d{0,6})w$/.exec(head[j]);
    reject(m && head[j+1] === 'excess_' + m[1] + 'w_wmin' && Number(m[1]) <= 1000000 &&
      !caps.includes(Number(m[1])), 'inconsistent or duplicate limit columns');
    caps.push(Number(m[1]));
  }
  reject(lines.length > 0 && lines.length <= 42*144 && lines.length%144 === 0,
    'expected 1 to 42 complete days');
  const first = lines[0].slice(0,10);
  const start = Date.parse(first + 'T00:00:00Z');
  reject(/^\d{4}-\d\d-\d\d$/.test(first) && !first.startsWith('0000') && Number.isFinite(start) &&
    start + (lines.length-1)*600000 <= 253402300799999, 'invalid date range');
  let min = 0, max = 0, low = 0n, high = 0n, affected = 0, ambiguous = 0;
  for (const [i,line] of lines.entries()) {
    try {
      const stamp = new Date(start+i*600000).toISOString().slice(0,16).replace('T', ',');
      const fields = line.split(',');
      reject(line.startsWith(stamp+',') && fields.length === head.length, 'unexpected columns or interval');
      const sum = decimal(fields[2], 7, 10*MICRO*MICRO);
      const peak = decimal(fields[3], 6, MICRO*MICRO);
      const cuts = caps.map((cap,j) => {
        const count = fields[4+2*j];
        reject(/^(?:[0-9]|10)$/.test(count), 'invalid minute count');
        return [cap*MICRO, Number(count), decimal(fields[5+2*j], 6, 10*MICRO*MICRO)];
      }).sort((a,b) => a[0]-b[0]);
      const [a,b,c,d] = block(sum, peak, cuts, watts*MICRO);
      if (a !== b || c !== d) ++ambiguous;
      if (peak > watts*MICRO) ++affected;
      min += a; max += b; low += BigInt(c); high += BigInt(d);
    } catch (err) {
      throw new Error('line ' + (i+2) + ': ' + err.message);
    }
  }
  return {schema:'frontier.meter-bounds.v1', first, last:lines.at(-1).slice(0,10),
    blocks:lines.length, stored_watts:caps, query_watts:watts,
    affected_blocks:affected, ambiguous_blocks:ambiguous,
    minutes_over:{min, max}, excess_wmin:{min:wattsMinutes(low), max:wattsMinutes(high)},
    scope:'Feasibility and marginal bounds only. No proof of origin, subminute peaks or future capacity.'};
}
module.exports = {audit, block};

const usage = [
  'node scripts/frontier-meter/audit.cjs SUMMARY.csv WATTS',
  'Choose a whole-watt limit from 1 to 1000000. The CSV must be a Meter audit export.',
  'Choisissez un seuil entier de 1 à 1000000 W et le CSV exporté par Audit du compteur.',
  'Offline historical bounds only. / Bornes historiques hors ligne uniquement.'
].join('\n');

function readSummary(file) {
  const fs = require('node:fs');
  const fd = fs.openSync(file, 'r');
  try {
    const stat = fs.fstatSync(fd);
    reject(stat.isFile() && stat.size <= MAX_BYTES, 'expected a summary file up to 2500000 bytes');
    const bytes = Buffer.alloc(stat.size + 1);
    let used = 0;
    while (used < bytes.length) {
      const n = fs.readSync(fd, bytes, used, bytes.length-used, null);
      if (!n) break;
      used += n;
    }
    reject(used === stat.size, 'file size changed during read');
    // Preserve every byte before the ASCII check. ASCII decoding masks high bits.
    return bytes.toString('latin1', 0, used);
  } finally {
    fs.closeSync(fd);
  }
}

if (require.main === module) {
  const args = process.argv.slice(2);
  if (args.length === 1 && ['-h','--help'].includes(args[0])) {
    console.log(usage);
  } else {
    try {
      reject(args.length === 2 && /^[1-9]\d{0,6}$/.test(args[1]) && Number(args[1]) <= MICRO, usage);
      const result = audit(readSummary(args[0]), Number(args[1]));
      console.log(JSON.stringify(result, null, 2));
    } catch (error) {
      console.error('No result / Aucun résultat\n' +
        (error.code ? 'Cannot read file / Lecture impossible' : error.message));
      process.exitCode = 1;
    }
  }
}
