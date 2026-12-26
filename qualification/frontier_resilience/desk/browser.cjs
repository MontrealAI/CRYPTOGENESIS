// Optional local QA of the trusted generated HTML and the recorded public samples.
// node browser.cjs FRONTIER-Omega.html decisions.json [new-artifact-directory]
// Set CHROMIUM to a local executable to use it instead of Playwright's browser.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const {chromium} = require('playwright');

const hash = value => createHash('sha256').update(value).digest('hex');
const canonical = value => JSON.stringify(value, (_, item) =>
  item && typeof item === 'object' && !Array.isArray(item)
    ? Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]])) : item);
const clock = t => [Math.floor(t/60),t%60].map(n=>String(n).padStart(2,'0')).join(':');
const span = plan => clock(plan.start)+'–'+clock(plan.end);
const now = () => process.hrtime.bigint();
const elapsed = start => Number((now()-start)/1000n);

async function test(html, decisions, output) {
  assert(html && decisions, 'Expected generated HTML and decisions.json');
  const bytes = fs.readFileSync(decisions), samples = JSON.parse(bytes);
  const url = pathToFileURL(path.resolve(html)).href, htmlHash = hash(fs.readFileSync(html));
  assert.equal(samples.length,24);
  assert.equal(new Set(samples.map(s=>canonical(s.request))).size,24);
  if (output) fs.mkdirSync(output);
  const keep = (name, data) => {
    if (output) fs.writeFileSync(path.join(output,name),data,{flag:'wx'});
  };
  const browser = await chromium.launch({
    executablePath:process.env.CHROMIUM || undefined, headless:true,
    ignoreDefaultArgs:['--enable-unsafe-swiftshader'],
    args:['--disable-gpu','--disable-software-rasterizer','--disable-background-networking',
      '--num-raster-threads=1','--single-process','--in-process-gpu','--no-zygote']
  });
  try {
    const context = await browser.newContext({
      viewport:{width:1440,height:1024}, locale:'en-CA',
      offline:true, serviceWorkers:'block', acceptDownloads:true
    });
    const errors = [], external = [], timings = [];
    context.on('request', r=>{ if (r.url()!==url && !r.url().startsWith('blob:')) external.push(r.url()); });
    await context.route(/^https?:/,route=>route.abort());
    const page = await context.newPage();
    page.on('pageerror', error=>errors.push(error.message));
    page.on('console', msg=>{ if(msg.type()==='error') errors.push(msg.text()); });
    page.on('websocket', socket=>external.push(socket.url()));
    page.setDefaultTimeout(30000);
    const counts = {verified_exports:0, rendered_jobs:0, stale_states:0, layouts:0};
    const by = selector => page.locator(selector);
    const click = selector => by(selector).click();
    async function ready() {
      await by('#result .big').waitFor({state:'visible'});
      // Two animation frames allow a paint opportunity after the DOM update.
      return page.evaluate(async()=>{
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
        const one = sel=>document.querySelector(sel);
        const box = one('#result .big').getBoundingClientRect();
        if (one('#export').disabled || one('#print').disabled || one('#feedback').textContent ||
            !box.width || !box.height || !one('#result .chart') || !one('#schedule tbody tr'))
          throw new Error('Incomplete decision view');
        return {
          interval:one('#result .big').textContent, audit:one('#result .audit').textContent,
          metrics:Array.from(document.querySelectorAll('#result .metrics b'),e=>e.textContent),
          delay:one('#schedule .note').textContent,
          jobs:Array.from(document.querySelectorAll('#schedule tbody tr'),r=>r.cells[4].textContent),
          inViewport:box.top>=0 && box.bottom<=innerHeight
        };
      });
    }
    async function download(selector) {
      const [file] = await Promise.all([page.waitForEvent('download'),click(selector)]);
      assert.equal(await file.failure(),null);
      const data = fs.readFileSync(await file.path());
      await file.delete();
      return data;
    }
    function verify(data, view, sample) {
      const {sha256,...doc} = JSON.parse(data);
      assert.equal(doc.schema,'sovereign.frontier.desk.v1');
      assert.equal(sha256,hash(canonical(doc)));
      assert(view.audit.includes(sha256));
      assert.deepEqual(doc.request,sample.request);
      assert.deepEqual(doc.result,sample.result);
      const {recommended:plan} = sample.result;
      const {queue,points} = sample.request;
      assert.equal(view.interval,span(plan));
      assert.equal(view.metrics[0],plan.jobs.length+' / '+queue.jobs.length);
      assert.equal(view.metrics[1],plan.score+' / '+points.reduce((a,b)=>a+b,0));
      assert.equal(view.metrics[2].replace(/[,\s]/g,''),sample.metrics.final_margin+'W');
      const energy = Number(view.metrics[3].replace(/\s*kWh$/,'').replace(',','.'));
      assert(Math.abs(energy-sample.metrics.energy_wmin/60000)<=0.000500001);
      assert.deepEqual(view.jobs,queue.jobs.map(j=>{
        const admitted = plan.jobs.find(p=>p.id===j.id);
        return admitted ? span(admitted) : 'Declined';
      }));
      assert(view.delay.includes('Largest delay from retiming '+sample.metrics.delay_minutes+' min.'));
      counts.verified_exports++;
      counts.rendered_jobs+=view.jobs.length;
      return sha256;
    }
    async function upload(selector,name,data) {
      const [chooser] = await Promise.all([page.waitForEvent('filechooser'),click(selector)]);
      await chooser.setFiles({name,buffer:Buffer.from(data),
        mimeType:name.endsWith('.csv')?'text/csv':'application/json'});
    }
    async function stale(message) {
      await page.waitForFunction(pattern=> {
        const msg=document.getElementById('feedback').textContent;
        return new RegExp(pattern,'i').test(msg);
      },message.source);
      assert.match(await by('#feedback').innerText(),message);
      assert.equal(await by('#result > *').count(),0);
      assert(await by('#print').isDisabled() && await by('#export').isDisabled());
      counts.stale_states++;
    }
    const open = now();
    await page.goto(url);
    const first = await ready();
    const openUs = elapsed(open);
    assert(await page.evaluate(()=>!navigator.onLine && isSecureContext && !!crypto.subtle));
    assert.equal(await by('#samples option:enabled').count(),24);
    const defaultIndex = Number(await by('#samples').inputValue());
    const exported = await download('#export');
    verify(exported,first,samples[defaultIndex]);
    keep('decision.json',exported);
    for (const [i,sample] of samples.entries()) {
      const start = now();
      await by('#samples').selectOption(String(i));
      const view = await ready();
      const readyUs = elapsed(start);
      assert(view.inViewport);
      const data = await download('#export');
      const downloadedUs = elapsed(start);
      timings.push({index:i,ready_us:readyUs,downloaded_us:downloadedUs,decision_sha256:verify(data,view,sample)});
    }
    await page.reload();
    await ready();
    for (const [lang,width,name] of [['en',1440,'desktop'],['fr',1440,'fr'],['fr',390,'mobile-fr'],['en',390,'mobile']]) {
      await page.setViewportSize({width,height:width===390?844:1024});
      if (await by('html').getAttribute('lang')!==lang) await click('#'+lang);
      const view = await ready();
      assert.equal(view.interval,first.interval);
      assert.deepEqual(await download('#export'),exported);
      assert.equal(await by('html').getAttribute('lang'),lang);
      assert.equal(await by('#'+lang).getAttribute('aria-pressed'),'true');
      assert.match(await by('#heading').innerText(),lang==='fr'?/puissance/:/power/i);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      assert(await page.evaluate(()=>[...document.querySelectorAll('#schedule td:first-child')]
        .every(cell=>cell.getBoundingClientRect().width>=70)));
      counts.layouts++;
      if (output) keep(name+'.png',await page.screenshot({fullPage:true}));
    }
    await page.setViewportSize({width:1440,height:1024});
    await page.emulateMedia({media:'print'});
    assert(await by('#print').isHidden() && await by('aside').isHidden());
    for (const id of ['.status','#result .big','#schedule','#result .audit','#footer'])
      assert(await by(id).isVisible());
    assert.match(await by('#footer').innerText(),/No equipment control/i);
    const pdf = await page.pdf({printBackground:true,preferCSSPageSize:true});
    assert.equal(pdf.subarray(0,5).toString(),'%PDF-');
    assert(pdf.length>5000);
    keep('print.pdf',pdf);
    await page.emulateMedia({media:'screen'});

    const original = JSON.parse(exported);
    await by('#reserve').fill('-1');
    await stale(/changed/i);
    await click('#run');
    await stale(/capacity/i);
    await by('#reserve').fill('0');
    await click('#run');
    await ready();
    const changed = JSON.parse(await download('#export'));
    assert.equal(changed.request.reserve_watts,0);
    assert.notEqual(changed.sha256,original.sha256);
    await click('#edit');
    await by('#jobBody tr').first().locator('input').first().fill('');
    await stale(/changed/i);
    await click('#solve');
    await stale(/unique/i);
    await click('#close');
    await upload('#meterFile','partial.csv','date,time,watts\n2024-02-29,00:00,100\n');
    await stale(/row count/i);
    assert(await by('#meterSave').isDisabled() && await by('#saveJobs').isDisabled());
    await click('#run');
    await stale(/valid file/i);
    await click('#edit');
    const header = 'id,ready,deadline,duration,load_watts,points\n';
    await upload('#loadJobs','empty.csv',header);
    await stale(/job CSV/i);
    await upload('#loadJobs','one.csv',header+'one,00:00,24:00,10,10,8\n');
    await stale(/same kind/i);
    assert(await by('#meterSave').isDisabled() && await by('#saveJobs').isDisabled());
    await click('#solve');
    await stale(/same kind/i);
    await upload('#meterFile','complete.csv',original.csv);
    await stale(/changed/i);
    assert(await by('#meterSave').isEnabled() && await by('#saveJobs').isEnabled());
    await click('#solve');
    await ready();
    const single = JSON.parse(await download('#export'));
    assert.equal(single.request.queue.jobs.length,1);
    assert.equal(single.result.recommended.score,8);
    await upload('#import','noncanonical.json',JSON.stringify(original,null,2));
    await stale(/verification failed/i);
    assert(await by('#meterSave').isDisabled() && await by('#saveJobs').isDisabled());
    await upload('#import','invalid.json','{');
    await stale(/format/i);
    const {sha256,...modified} = original;
    modified.result.recommended.score++;
    await upload('#import','mismatch.json',canonical({...modified,sha256}));
    await stale(/verification failed/i);
    // Even with a fresh checksum, the recomputation must reject an incorrect answer.
    await upload('#import','wrong.json',canonical({...modified,sha256:hash(canonical(modified))}));
    await stale(/verification failed/i);
    await upload('#import','decision.json',exported);
    await ready();
    assert(await by('#meterSave').isEnabled() && await by('#saveJobs').isEnabled());
    assert.deepEqual(await download('#export'),exported);

    assert.match(await by('#meterSave').innerText(),/Save meter CSV/i);
    await click('#meterHelp');
    await by('#step').selectOption('60');
    const day = Array.from({length:24},(_,i)=>'2024-02-29,'+clock(i*60)+','+(i===10?'':'1'));
    await upload('#meterFile','hourly.csv',['date,time,watts',...day,''].join('\r\n'));
    await stale(/changed/i);
    await click('#run');
    await ready();
    const custom = JSON.parse(await download('#export'));
    assert.equal(custom.request.date,'2024-02-29');
    assert.match(await by('#source').innerText(),/60 min input/i);
    assert.equal((await download('#meterSave')).toString(),custom.csv);
    const rows = custom.csv.trimEnd().split('\n').slice(1);
    assert.equal(rows.length,1440);
    assert.equal(rows.filter(row=>row.endsWith(',')).length,60);
    assert(custom.result.recommended.jobs.every(j=>j.end<=600 || j.start>=660));
    assert.match(await by('#result .warning').innerText(),/Unknown for 60 min/i);
    await by('#reserve').fill(String(custom.request.queue.import_limit_watts-1));
    await stale(/changed/i);
    await click('#run');
    const empty = await ready();
    assert.equal(empty.metrics[2],'—');
    assert.match(await by('.kicker').innerText(),/no jobs fit/i);
    const emptyResult = JSON.parse(await download('#export')).result.recommended;
    assert.equal(emptyResult.peak_watts,null);
    assert.deepEqual(emptyResult.jobs,[]);
    assert.deepEqual(errors,[]);
    assert.deepEqual(external,[]);
    assert.equal(hash(fs.readFileSync(html)),htmlHash);
    await context.close();
    return {
      schema:'sovereign.frontier.desk-browser.v1',status:'PASS',assertion_counts:counts,
      html_sha256:htmlHash,decisions_sha256:hash(bytes),script_sha256:hash(fs.readFileSync(__filename)),
      engine:'Chromium',version:browser.version(),playwright:require('playwright/package.json').version,node:process.version,
      matched_cases:timings.length,offline:true,external_requests:external.length,page_errors:errors.length,
      viewports_px:[1440,390],languages:['en','fr'],default_export_sha256:hash(exported),
      checks:['visible schedule','canonical JSON exports','language switch','print media and PDF','edit invalidation',
        'invalid job','invalid reserve','incomplete day','empty queue file','cross-kind failed import','same-kind recovery',
        'stale meter and job CSV export lock',
        'no applicable jobs','noncanonical JSON','malformed JSON','checksum mismatch',
        'incorrect result with fresh checksum','reopen and recompute','hourly CSV with blocked blanks'],
      timing:'Host monotonic microseconds, one observation per case in file order. From Playwright sample selection through visible recommendation, export ready and two animation frames. Downloaded includes JSON download and local readback. Opening includes file navigation after browser launch.',
      open_ready_us:openUs,observations:timings
    };
  } finally { await browser.close(); }
}

test(...process.argv.slice(2)).then(report=>console.log(canonical(report))).catch(error=>{
  console.error(error); process.exitCode=1;
});
