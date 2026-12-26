/* FRONTIER Ω TEST. Pure decision code shared by the offline HTML and Node replay. */
'use strict';
const Frontier = (() => {
  const DAY = 1440, schema = 'sovereign.frontier.desk.v1';
  function requireThat(ok, code) { if (!ok) throw new Error(code); }
  const integer = (n, lo, hi) => Number.isSafeInteger(n) && lo <= n && n <= hi;
  const shape = (obj, names) => obj && typeof obj === 'object' && !Array.isArray(obj) &&
    Object.keys(obj).sort().join('|') === names.split(' ').sort().join('|') &&
    names.split(' ').every(k => Object.hasOwn(obj, k));
  const clock = t => String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(t % 60).padStart(2, '0');
  function minute(s) {
    requireThat(typeof s === 'string' && /^(?:[01]\d|2[0-3]):[0-5]\d$|^24:00$/.test(s), 'time');
    return Number(s.slice(0, 2)) * 60 + Number(s.slice(3));
  }

  // Cadence must be explicit. Missing rows never imply a longer interval.
  function meter(input, cadence = 1) {
    requireThat(typeof input === 'string' && input.length <= 131072, 'size');
    requireThat([1, 5, 10, 15, 20, 30, 60].includes(cadence), 'cadence');
    const lines = input.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\n$/, '').split('\n');
    requireThat(lines.shift() === 'date,time,watts', 'header');
    requireThat(lines.length === DAY / cadence, 'rows');
    const date = lines[0].split(',')[0];
    const d = new Date(date + 'T00:00:00Z');
    requireThat(/^\d{4}-\d\d-\d\d$/.test(date) && !date.startsWith('0000') &&
      Number.isFinite(d.getTime()) && d.toISOString().slice(0,10) === date, 'date');
    const samples = [];
    for (const line of lines) {
      const parts = line.split(',');
      requireThat(parts.length === 3 && parts[0] === date && parts[1] === clock(samples.length), 'order');
      const val = parts[2].trim();
      requireThat(/^\d{0,10}$/.test(val) && +val <= 1e9, 'watts');
      for (let k = 0; k < cadence; k++) samples.push(val ? Number(val) : null);
    }
    requireThat(samples.some(w => w !== null), 'empty');
    return {date, samples};
  }
  function csv({date, samples}) {
    return 'date,time,watts\n' + samples.map((v,i) => date+','+clock(i)+','+(v ?? '')+'\n').join('');
  }
  function validate(day, req) {
    requireThat(shape(req, 'date minutes points proposed_start queue reserve_watts window') &&
      shape(req.window, 'ready deadline') && shape(req.queue, 'import_limit_watts jobs'), 'schema');
    requireThat(day.date === req.date, 'date');
    const {queue, points, window, minutes, proposed_start: t, reserve_watts: r} = req;
    const {jobs, import_limit_watts: cap} = queue;
    requireThat(integer(cap,1,100000) && integer(r,0,cap-1), 'cap');
    requireThat(integer(minutes,1,DAY) && integer(t,0,DAY-minutes) &&
      integer(window.ready,0,t) && integer(window.deadline,t+minutes,DAY), 'window');
    requireThat(Array.isArray(jobs) && integer(jobs.length,1,64) &&
      Array.isArray(points) && jobs.length === points.length, 'count');
    const ids = new Set();
    for (const [i,j] of jobs.entries()) {
      requireThat(shape(j,'id ready deadline duration load_watts') && typeof j.id === 'string' &&
        /^[a-zA-Z0-9_-]{1,64}$/.test(j.id) && !ids.has(j.id), 'id');
      ids.add(j.id);
      requireThat(integer(j.ready,0,DAY-1) && integer(j.deadline,j.ready+1,DAY) &&
        integer(j.duration,1,j.deadline-j.ready) && integer(j.load_watts,1,100000) &&
        integer(points[i],1,100), 'job');
    }
  }

  // All prefixes finishing by t. Saturation is impossible (64 * 100 points).
  // A backwards row for the remaining jobs joins at every possible outage cut.
  function ranges(samples, jobs, limit, start = 0, length = 0) {
    return jobs.map(j => {
      const yes = new Uint8Array(DAY);
      let run = 0;
      for (let t = j.ready; t < j.deadline; t++) {
        const w = samples[t];
        run = w === null || w+j.load_watts > limit || (start <= t && t < start+length) ? 0 : run+1;
        if (run >= j.duration) yes[t+1-j.duration] = 1;
      }
      return yes;
    });
  }
  function prefixes(jobs, points, ok) {
    const rows = [new Uint16Array(DAY+1)];
    for (const [i,j] of jobs.entries()) {
      const prev = rows[i], row = prev.slice(), n = j.duration;
      for (let end = j.ready+n; end <= DAY; end++) {
        row[end] = Math.max(row[end], row[end-1], ok[i][end-n] ? prev[end-n]+points[i] : 0);
      }
      rows.push(row);
    }
    return rows;
  }
  function curve(samples, req, reserve) {
    const {queue: {jobs, import_limit_watts: cap}, points, window, minutes, proposed_start: proposed} = req;
    const ok = ranges(samples,jobs,cap-reserve), rows = prefixes(jobs,points,ok);
    let suffix = new Uint16Array(DAY+1);
    const last = window.deadline - minutes, scores = new Uint16Array(last+1);
    for (let i=jobs.length; i>=0; i--) {
      for (let t=window.ready; t<=last; t++)
        scores[t] = Math.max(scores[t], rows[i][t]+suffix[t+minutes]);
      if (!i) break;
      const j=jobs[i-1], next=suffix.slice();
      for (let t=j.deadline-j.duration; t>=0; t--)
        next[t]=Math.max(next[t],next[t+1],ok[i-1][t] ? points[i-1]+suffix[t+j.duration] : 0);
      suffix=next;
    }
    let best=window.ready;
    for (let t=best+1; t<=last; t++)
      if (scores[t]>scores[best] || (scores[t]===scores[best] && Math.abs(t-proposed)<Math.abs(best-proposed))) best=t;
    return {best, scores, base:rows.at(-1)[DAY]};
  }

  // Given fixed admissions, earliest placement at a trial peak maximizes
  // remaining room. Search integer watts, retaining the feasible placement.
  function placement(samples, jobs, start, length, limit) {
    const result=[];
    let free=0;
    for (const j of jobs) {
      let run=0;
      for (let t=Math.max(free,j.ready); t<j.deadline; t++) {
        const w=samples[t];
        run = w===null || w+j.load_watts>limit || (t>=start && t<start+length) ? 0 : run+1;
        if (run===j.duration) {
          free=t+1;
          result.push({id:j.id,start:free-run,end:free});
          break;
        }
      }
      if (run!==j.duration) return null;
    }
    return result;
  }
  function minimize(samples, admitted, start, length, cap) {
    if (!admitted.length) return {jobs:[],peak_watts:null};
    let low=0, high=cap;
    while (low+1<high) {
      const mid=Math.floor((low+high)/2);
      if (placement(samples, admitted, start, length, mid)) high=mid;
      else low=mid;
    }
    const jobs=placement(samples,admitted,start,length,high);
    requireThat(jobs && !placement(samples,admitted,start,length,high-1),'check');
    return {jobs,peak_watts:high};
  }
  function audit(samples, req, plan, score, start, length, limit) {
    const jobs=req.queue.jobs;
    let idx=0, free=0, total=0;
    for (const item of plan) {
      while (idx<jobs.length && item.id!==jobs[idx].id) idx++;
      const j=jobs[idx];
      requireThat(j && item.start>=Math.max(free,j.ready) && item.end<=j.deadline &&
        item.start+j.duration===item.end && (!length || item.end<=start || item.start>=start+length),'check');
      for (let t=item.start;t<item.end;t++)
        requireThat(samples[t]!==null && samples[t]+j.load_watts<=limit,'check');
      total+=req.points[idx++]; free=item.end;
    }
    requireThat(total===score,'check');
  }
  function scenario(samples,req,start,length,score) {
    const {queue:{jobs,import_limit_watts:cap},points,reserve_watts:r}=req, limit=cap-r;
    const rows=prefixes(jobs,points,ranges(samples,jobs,limit,start,length));
    let value=score, end=rows.at(-1).indexOf(value);
    requireThat(end!==-1 && rows.at(-1)[DAY]===score,'check');
    const initial_jobs=[], admitted=[];
    for (let i=jobs.length-1;i>=0;i--) {
      if (rows[i][end]===value) continue;
      const j=jobs[i];
      initial_jobs.unshift({id:j.id,start:end-j.duration,end});
      admitted.unshift(j);
      value-=points[i]; end=rows[i].indexOf(value);
    }
    audit(samples,req,initial_jobs,score,start,length,limit);
    const result=minimize(samples,admitted,start,length,limit);
    audit(samples,req,result.jobs,score,start,length,result.peak_watts);
    return {start:length?start:null,end:length?start+length:null,score,initial_jobs,...result};
  }
  function decide(input, req) {
    const day=meter(input);
    validate(day,req);
    const {minutes:m, proposed_start:p, window, reserve_watts:r, queue:{import_limit_watts:cap}}=req;
    const settings=[...new Set([0,r,Math.min(cap-1,r+Math.ceil(cap/10))])].sort((a,b)=>a-b);
    const sweep=new Map(settings.map(w=>[w,curve(day.samples,req,w)]));
    const {best,scores,base}=sweep.get(r);
    return {
      without_maintenance:scenario(day.samples,req,0,0,base),
      proposed:scenario(day.samples,req,p,m,scores[p]),
      recommended:scenario(day.samples,req,best,m,scores[best]),
      scores_by_start_from_ready:Array.from(scores.slice(window.ready)),
      sensitivity:settings.map(w=>{
        const c=sweep.get(w);
        return {reserve_watts:w,start:c.best,score:c.scores[c.best],score_at_selected_start:c.scores[best]};
      })
    };
  }
  function canonical(x) {
    if (Array.isArray(x)) return '['+x.map(canonical).join(',')+']';
    if (x && typeof x==='object') return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';
    return JSON.stringify(x);
  }
  async function sha(data) {
    const digest=await globalThis.crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(data)));
    return Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
  }
  function energy(req, plan) {
    const loads=new Map(req.queue.jobs.map(j=>[j.id,j.load_watts]));
    return plan.jobs.reduce((n,j)=>n+(j.end-j.start)*loads.get(j.id),0);
  }
  return {schema,minute,clock,meter,csv,decide,canonical,sha,energy};
})();
if (typeof module!=='undefined' && module.exports) module.exports=Frontier;
