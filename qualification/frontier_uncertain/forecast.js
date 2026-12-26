// Offline TEST forecasts. The caller supplies completed history in chronological order.
'use strict';
const Forecast = (() => {
  const fields = 'date meter jobs history cap tariff kW value penalty proposed tags'.split(' ');
  const headers = {
    jobs: 'id,cores,limit',
    history: 'id,cores,limit,seconds,watts,status,allocated',
    meter: 'date,time,watts'
  };
  const check = (ok, reason) => { if (!ok) throw Error(reason); };
  const int = (n, lo, hi) => Number.isSafeInteger(n) && lo <= n && n <= hi;
  const object = x => x && typeof x === 'object' && !Array.isArray(x);
  function numeric(s, lo, hi) {
    check(/^\d{1,9}$/.test(s) && int(+s, lo, hi), 'number');
    return +s;
  }
  function lines(text, kind) {
    check(typeof text === 'string' && text.length < 524288, 'size');
    const rows = text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\n$/, '').split('\n');
    check(rows.shift() === headers[kind], 'header');
    return rows;
  }
  function parseJobs(text, kind, ids) {
    const rows = lines(text, kind), train = kind === 'history';
    check(train ? int(rows.length, 8, 5000) : rows.length <= 64, 'count');
    return rows.map(line => {
      const parts = line.split(','), [id, c, t, s, w, f, p] = parts;
      check(parts.length === (train ? 7 : 3), 'header');
      check(/^[a-zA-Z0-9_][a-zA-Z0-9_-]{0,47}$/.test(id) && !ids.has(id), 'id');
      ids.add(id);
      const row = {id, cores: numeric(c, 1, 32768), limit: numeric(t, 1, 1440)};
      if (train) {
        row.actual = [numeric(s, 1, 604800), numeric(w, 1, 100000),
          numeric(f, 0, 5), numeric(p, 1, 65536)];
        check([0, 1, 5].includes(row.actual[2]), 'status');
      }
      return row;
    });
  }
  function parseWeek(text, date) {
    check(typeof date === 'string' && /^\d{4}-\d\d-\d\d$/.test(date) && !date.startsWith('0000'), 'week');
    const rows = lines(text, 'meter'), stamp = Date.parse(date + 'T00:00:00Z');
    check(rows.length === 1008 && Number.isFinite(stamp) &&
      new Date(stamp).toISOString().slice(0, 10) === date, 'week');
    return Array.from({length: 7}, (_, d) => {
      const expected = new Date(stamp - (7 - d) * 86400000).toISOString().slice(0, 10);
      return Array.from({length: 144}, (_, slot) => {
        const parts = rows[144 * d + slot].split(',');
        const time = String(Math.floor(slot / 6)).padStart(2, '0') + ':' + (slot % 6) + '0';
        check(parts.length === 3 && parts[0] === expected && parts[1] === time, 'week');
        return numeric(parts[2], 0, 1000000);
      });
    });
  }
  function parse(q) {
    check(object(q) && Object.keys(q).length === fields.length &&
      fields.every(k => Object.hasOwn(q, k)), 'schema');
    check(int(q.cap, 151, 100000) && int(q.proposed, 600, 840) &&
      [q.tariff, q.kW, q.value, q.penalty].every(n => int(n, 0, 10000)), 'settings');
    const ids = new Set(), history = parseJobs(q.history, 'history', ids);
    const jobs = parseJobs(q.jobs, 'jobs', ids), week = parseWeek(q.meter, q.date);
    check(object(q.tags), 'tags');
    const n = Object.keys(q.tags).length;
    check(!n || n === ids.size, 'tags');
    for (const j of [...history, ...jobs]) {
      if (n) check(Object.hasOwn(q.tags, j.id) && typeof q.tags[j.id] === 'string' &&
        /^t[0-9]+$/.test(q.tags[j.id]), 'tags');
      j.tag = n ? q.tags[j.id] : '';
    }
    return {history, jobs, week};
  }

  // Inverted lists retain input order. Bucket keys reproduce the prior TEST grouping.
  function keys(j) {
    const core = String(32 - Math.clz32(j.cores - 1));
    const bucket = core + ':' + Math.min(3, Math.ceil(j.limit / 60));
    const exact = j.cores + '/' + j.limit;
    return [core, bucket, exact, j.tag + '/' + exact];
  }
  function groups(rows) {
    const index = new Map();
    for (const j of rows) {
      for (const key of keys(j)) {
        if (!index.has(key)) index.set(key, []);
        index.get(key).push(j.actual);
      }
    }
    const all = rows.map(j => j.actual), empirical = new Map(), recent = new Map();
    return (j, series) => {
      const [core, bucket, exact, tagged] = keys(j);
      const choices = series ? (j.tag ? [tagged, exact, bucket, core] : [exact, bucket, core]) : [bucket, core];
      let hits = all;
      for (const key of choices) {
        const group = index.get(key);
        if (group && group.length >= (series ? 6 : 8)) {
          hits = group;
          break;
        }
      }
      // Repeated requests often use the same fallback group. Sort once per
      // group and fit, keeping calibration and full-history caches separate.
      const cache = series ? recent : empirical;
      if (!cache.has(hits)) {
        const sample = series ? hits.slice(-64) : hits;
        cache.set(hits, {sample, prediction: estimate(sample)});
      }
      return cache.get(hits);
    };
  }
  const ascending = (a, b) => a - b;
  function quantiles(values) {
    values.sort(ascending);
    return [values[Math.ceil(values.length / 2) - 1], values[Math.ceil(9 * values.length / 10) - 1]];
  }
  function estimate(sample) {
    const [seconds, upperSeconds] = quantiles(sample.map(a => a[0]));
    const [watts, upperWatts] = quantiles(sample.map(a => a[1]));
    const success = Math.round(1000 * sample.filter(a => a[2] === 1).length / sample.length);
    return {seconds, watts, success, upperSeconds, upperWatts};
  }

  // Match the request, never its identifier or execution outcome. Keep only the
  // 24 closest rows. Traversal from newest to oldest resolves equal distances.
  function neighbors(history, query) {
    const nearest = [], n = history.length;
    const gap = (a, b) => Math.floor(1000 * Math.abs(a - b) / Math.max(a, b));
    for (let i = n - 1; i >= 0; i--) {
      const j = history[i];
      const distance = 4 * gap(j.cores, query.cores) + 2 * gap(j.limit, query.limit)
        + (j.tag === query.tag ? 0 : 1500) + Math.floor(400 * (n - 1 - i) / (n - 1));
      if (nearest.length === 24 && distance >= nearest[23].distance) continue;
      let pos = nearest.length;
      while (pos && nearest[pos - 1].distance > distance) pos--;
      nearest.splice(pos, 0, {distance, a: j.actual, weight: Math.ceil(1000000 / (100 + distance))});
      if (nearest.length > 24) nearest.pop();
    }
    const total = nearest.reduce((s, j) => s + j.weight, 0);
    const completed = nearest.reduce((s, j) => s + (j.a[2] === 1 ? j.weight : 0), 0);
    function rank(col, pct) {
      nearest.sort((a, b) => a.a[col] - b.a[col]);
      let count = 0;
      for (const j of nearest) {
        count += j.weight;
        if (100 * count >= pct * total) return j.a[col];
      }
    }
    return {seconds: rank(0, 50), watts: rank(1, 50), success: Math.round(1000 * completed / total),
      upperSeconds: rank(0, 90), upperWatts: rank(1, 90)};
  }

  // A one-sided residual in thousandths of the fitted upper half-width.
  // Round outward twice so discretization cannot shrink the predicted bound.
  const width = (point, upper, floor) => Math.max(floor, upper - point);
  function residual(actual, point, upper, floor) {
    return Math.ceil(1000 * (actual - point) / width(point, upper, floor));
  }
  function threshold(scores) {
    const rank = Math.ceil(9 * (scores.length + 1) / 10);
    return Math.max(0, scores.sort(ascending)[rank - 1]);
  }
  function bound(point, upper, floor, score, ceiling) {
    return Math.min(ceiling, point + Math.ceil(score * width(point, upper, floor) / 1000));
  }
  function calibration(history) {
    // At least eight fitting records and nine residuals for a finite 90% rank.
    if (history.length < 17) return (_, series) => ({...series});
    const cut = history.length - Math.max(9, Math.floor(history.length / 4));
    const fit = groups(history.slice(0, cut)), time = [], power = [];
    for (const row of history.slice(cut)) {
      const p = fit(row, true).prediction;
      time.push(residual(row.actual[0], p.seconds, p.upperSeconds, 60));
      power.push(residual(row.actual[1], p.watts, p.upperWatts, 50));
    }
    const t = threshold(time), w = threshold(power);
    return j => {
      const p = fit(j, true).prediction;
      return {...p, upperSeconds: bound(p.seconds, p.upperSeconds, 60, t, 604800),
        upperWatts: bound(p.watts, p.upperWatts, 50, w, 100000)};
    };
  }

  function local(days, slot, radius) {
    const lo = Math.max(0, slot - radius);
    const [watts, upperWatts] = quantiles(days.flatMap(d => d.slice(lo, slot + radius + 1)));
    return {watts, upperWatts};
  }
  function demand(week) {
    const prefix = week.slice(0, 5), errors = [];
    const fitted = week[0].map((_, slot) => local(prefix, slot, 3));
    for (const day of week.slice(5)) {
      fitted.forEach((p, t) => errors.push(residual(day[t], p.watts, p.upperWatts, 50)));
    }
    const correction = threshold(errors);
    // Analog days are successors of days resembling yesterday. All seven
    // profiles, including the most recent successor, predate the target.
    const analogs = week.slice(1).map((day, i) => ({
      day, i, distance: week[i].reduce((sum, v, t) => sum + Math.abs(v - week[6][t]), 0)
    })).sort((a, b) => a.distance - b.distance || b.i - a.i).slice(0, 3).map(x => x.day);
    return fitted.map((p, t) => ({
      simple: local(week, t, 0),
      series: local(week, t, 3),
      calibrated: {watts: p.watts, upperWatts: bound(p.watts, p.upperWatts, 50, correction, 1000000)},
      neighbor: local(analogs, t, 1)
    }));
  }
  function predict(q) {
    const {history, jobs, week} = parse(q);
    const fit = groups(history), calibrated = calibration(history), byRequest = new Map();
    return {
      jobs: jobs.map(j => {
        const {sample, prediction} = fit(j, true), key = keys(j)[3];
        if (!byRequest.has(key)) byRequest.set(key, neighbors(history, j));
        return {id: j.id, cores: j.cores, limit: j.limit, simple: {...fit(j, false).prediction},
          series: {...prediction}, calibrated: calibrated(j, prediction), neighbor: {...byRequest.get(key)},
          sample: sample.map(a => a.slice())};
      }),
      week, meter: demand(week)
    };
  }
  return {predict};
})();
if (typeof module !== 'undefined' && module.exports) module.exports = Forecast;
