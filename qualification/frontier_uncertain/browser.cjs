// Offline QA for the trusted local TEST build. Pass the HTML and a new output directory.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url'),{chromium}=require('playwright');
const sha=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const clock=()=>process.hrtime.bigint(), us=t=>Number((clock()-t)/1000n);
const canonical=x=>Array.isArray(x)?'['+x.map(canonical).join(',')+']':
  x&&typeof x==='object'?'{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}':JSON.stringify(x);
function verify(bytes,method){
  assert(bytes.length<=2*1024*1024);
  const obj=JSON.parse(bytes);
  assert.equal(canonical(obj)+'\n',bytes.toString('utf8'));
  const {sha256,...doc}=obj;
  assert.equal(sha(canonical(doc)),sha256);
  assert.equal(doc.schema,'frontier.advisor.v1');
  assert.equal(doc.plan.method,method);
  assert.equal(canonical(doc.plan),canonical(require('./advisor.js').plan(doc.request,method)));
  return doc;
}
async function run(file,dir){
  fs.mkdirSync(dir);
  const url=pathToFileURL(path.resolve(file)).href;
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM||undefined,
    ignoreDefaultArgs:['--enable-unsafe-swiftshader'],headless:true,
    args:['--disable-gpu','--disable-software-rasterizer','--disable-background-networking',
      '--js-flags=--max-old-space-size=96','--num-raster-threads=1','--single-process','--in-process-gpu','--no-zygote']});
  const summary={html_sha256:sha(fs.readFileSync(file)),browser:browser.version(),node:process.version,
    playwright:require('playwright/package.json').version,script_sha256:sha(fs.readFileSync(__filename))};
  try{
    const ctx=await browser.newContext({offline:true,serviceWorkers:'block',acceptDownloads:true,
      viewport:{width:1440,height:1024},locale:'en-CA'});
    const errors=[],remote=[];
    ctx.on('request',r=>{if(!r.url().startsWith('blob:')&&r.url()!==url)remote.push(r.url());});
    await ctx.route(/^https?:/,route=>route.abort('internetdisconnected'));
    const page=await ctx.newPage();
    // Older Chromium builds can require explicit disconnection on the page
    // in addition to Playwright's offline context. Enforce both before opening.
    const network=await ctx.newCDPSession(page);
    await network.send('Network.enable');
    const disconnect=()=>network.send('Network.emulateNetworkConditions',
      {offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await disconnect();
    assert(!await page.evaluate(()=>navigator.onLine));
    page.setDefaultTimeout(60000);
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
    page.on('websocket',s=>remote.push(s.url()));
    const el=id=>page.locator('#'+id), click=id=>el(id).click();
    const ready=async()=>{
      await page.waitForFunction(()=>!document.getElementById('advisorSave').disabled &&
        document.getElementById('advisorStress') && document.getElementById('advisorStop'));
      await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
      assert(await el('advisorSchedule').isVisible() && await el('advisorRisk').isVisible());
      assert.equal(await page.locator('main:visible').count(),1);
      assert.equal(await el('advisorTab').getAttribute('aria-pressed'),'true');
    };
    const stale=async()=>{
      for(const id of ['Save','Print','JobsSave','MeterSave'])assert(await el('advisor'+id).isDisabled());
      assert.equal(await el('advisorResults').textContent(),'');
    };
    const save=async id=>{
      const [f]=await Promise.all([page.waitForEvent('download'),click(id)]);
      const data=fs.readFileSync(await f.path());
      await f.delete();
      return data;
    };
    const upload=async(name,buffer)=>{
      const [f]=await Promise.all([page.waitForEvent('filechooser'),click('advisor'+name+'Open')]);
      await f.setFiles({name:name+'.csv',mimeType:'text/csv',buffer});
      await page.waitForFunction(k=>!document.getElementById('advisor'+k+'Open').disabled&&
        document.getElementById('advisorSave').disabled&&document.getElementById('advisorResults').childElementCount===0,name);
    };
    const snap=async name=>page.screenshot({path:path.join(dir,name+'.png'),fullPage:false});
    const start=clock();
    await page.goto(url,{timeout:90000});
    // On some builds, navigating from about:blank resets the page target.
    await disconnect();
    await ready();
    summary.open_us=us(start);
    assert(!await page.evaluate(()=>navigator.onLine));
    const primary=await save('advisorSave'), doc=verify(primary,'guard');
    assert(Object.keys(doc.request.tags).length>0);
    fs.writeFileSync(path.join(dir,'decision.json'),primary);
    summary.decision_sha256=sha(primary);
    const files={};
    for(const name of ['Meter','History','Jobs','Tags'])files[name]=await save('advisor'+name+'Save');
    const imported=clock();
    for(const name of Object.keys(files))await upload(name,files[name]);
    await click('advisorRun'); await ready();
    summary.import_ready_us=us(imported);
    const reloaded=await save('advisorSave');
    summary.import_through_download_us=us(imported);
    assert.deepEqual(reloaded,primary);
    const rows=(await save('advisorScheduleSave')).toString().trim().split('\n').slice(1);
    assert.equal(rows.length,doc.plan.assess.length);
    const times=new Map(doc.plan.jobs.map(j=>[j.id,j]));
    const minute=s=>Number(s.slice(0,2))*60+Number(s.slice(3));
    for(const row of rows){
      const [id,action,reason,a,b]=row.split(',');
      const entry=doc.plan.assess.find(j=>j.id===id);
      assert.equal(action,entry.action); assert.equal(reason,entry.reason);
      if(action==='decline')assert.deepEqual([a,b],['','']);
      else assert.deepEqual([minute(a),minute(b)],[times.get(id).start,times.get(id).end]);
    }
    await click('advisorReset'); await ready(); await snap('desktop');
    await click('advisorDirect'); await ready();
    const direct=await save('advisorSave'), control=verify(direct,'direct');
    assert.equal(control.plan.stop,doc.request.proposed);
    assert.deepEqual(control.request,doc.request);
    fs.writeFileSync(path.join(dir,'control.json'),direct);
    summary.control_sha256=sha(direct);
    await click('advisorNeighbor'); await ready();
    const neighbor=await save('advisorSave'), comparison=verify(neighbor,'neighbor');
    assert.equal(comparison.plan.stop,doc.request.proposed);
    assert.deepEqual(comparison.request,doc.request);
    assert.match(await el('advisorRisk').textContent(),/Guard failed/);
    assert.match(await el('advisorMethod').textContent(),/Benchmark only/);
    assert.match(await page.locator('#advisorCompare table').first().locator('tr.active').textContent(),/Neighbor/);
    fs.writeFileSync(path.join(dir,'neighbor.json'),neighbor);
    summary.neighbor_sha256=sha(neighbor);
    await click('fr'); await ready();
    assert.equal(await page.locator('html').getAttribute('lang'),'fr');
    assert.deepEqual(await save('advisorSave'),neighbor);
    assert.match(await el('advisorRisk').textContent(),/Garde a échoué/);
    assert.match(await el('advisorMethod').textContent(),/Référence seulement/);
    await click('advisorDirect'); await ready();
    assert.deepEqual(await save('advisorSave'),direct);
    await click('advisorNeighbor'); await ready();
    await page.setViewportSize({width:390,height:844});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await snap('mobile-fr');
    await click('advisorEdit'); assert(await el('advisorInputs').isVisible());
    await click('advisorEdit'); assert(await el('advisorInputs').isHidden());
    await page.setViewportSize({width:1440,height:1024});
    await page.emulateMedia({media:'print'});
    for(const id of ['Stress','Risk','Method','Audit','Schedule','Forecast'])
      assert(await el('advisor'+id).isVisible(),id);
    const pdf=await page.pdf({path:path.join(dir,'print-fr.pdf'),preferCSSPageSize:true,printBackground:true});
    assert.equal(pdf.subarray(0,5).toString(),'%PDF-');
    await page.emulateMedia({media:'screen'});
    await click('en'); await click('advisorGuard'); await ready();
    assert.deepEqual(await save('advisorSave'),primary);
    await el('advisorCap').fill('150'); await click('advisorRun'); await stale();
    await el('advisorCap').fill(String(doc.request.cap));
    await upload('Meter',Buffer.from('date,time,watts\n'));
    await upload('Jobs',files.Jobs);
    await click('advisorRun'); await stale();
    await upload('Meter',files.Meter);
    const first=files.Tags.toString().split('\n')[1];
    for(const bad of ['id,tag\n'+first+'\n',files.Tags.toString()+first+'\n',
      files.Tags.toString().replace(/,t\d+/,',invalid')]){
      await upload('Tags',Buffer.from(bad));
      await click('advisorRun'); await stale();
    }
    await click('advisorNoTags'); await click('advisorRun'); await ready();
    const untagged=await save('advisorSave');
    assert.deepEqual(verify(untagged,'guard').request.tags,{});
    summary.untagged_sha256=sha(untagged);
    await el('advisorProposed').fill('13:40'); await stale();
    await el('advisorValue').fill('0'); await click('advisorRun'); await ready();
    const idle=verify(await save('advisorSave'),'guard');
    assert.equal(idle.plan.jobs.length,0);
    assert.equal(idle.request.proposed,820);
    await click('deskTab');
    assert(await el('result').isVisible()&&await el('advisorPanel').isHidden());
    assert.equal(sha(await save('export')),'17c3b0c650971f6f2295e3c59bc34cce4f8adb93f83fc06e2b115f4236e12054');
    await click('traceTab'); await click('fr');
    assert(await el('traceRisk').isVisible()&&await el('advisorPanel').isHidden());
    assert.equal(JSON.parse(await save('traceSave')).plan.method,'frontier');
    await click('advisorTab'); await click('advisorReset'); await ready();
    assert.deepEqual(await save('advisorSave'),primary);
    await click('meterTab');
    const onlyMeter=async()=>{
      assert(await el('meterPanel').isVisible()&&await el('meterExport').isEnabled());
      assert.equal(await page.locator('main:visible').count(),1);
      assert.equal(await page.locator('#traceModes [aria-pressed=true]').count(),1);
      assert.equal(await el('meterTab').getAttribute('aria-pressed'),'true');
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    };
    const source=name=>fs.readFileSync(path.join(__dirname,'envelope',name));
    const weeks=[1,2,3,4,5,6].map(i=>source('week-0'+i+'.csv').toString('ascii'));
    const joined=Buffer.from(weeks.map((w,i)=>i?w.slice(w.indexOf('\n')+1):w).join(''));
    const envelope=source('envelope.csv'), reference=JSON.parse(source('result.json')).complete;
    assert.equal(sha(envelope),reference.envelope_sha256);
    const audit=require('./meter.js').analyze(joined);
    assert.deepEqual(Buffer.from(audit.csv),envelope);
    for(const limit of audit.caps)for(const key of ['full','mean','mean_rounded_w','max_only'])
      assert.deepEqual(audit.stats[limit][key],reference.caps_w[limit][key]);
    await onlyMeter();
    assert.deepEqual(await save('meterSample'),Buffer.from(weeks[0]));
    const exampleCSV=await save('meterExport');
    assert.equal(exampleCSV.toString(),envelope.toString().split('\n').slice(0,1009).join('\n')+'\n');
    await click('meterLimit1'); await el('meterDay').selectOption('1');
    assert.equal(await el('meterDay').inputValue(),'1');
    await page.setViewportSize({width:390,height:844}); await onlyMeter(); await snap('meter-fr');
    await click('en'); await onlyMeter();
    await page.setViewportSize({width:1440,height:1024});
    const minutes=async buffer=>{
      const [c]=await Promise.all([page.waitForEvent('filechooser'),click('meterOpen')]);
      await c.setFiles({name:'minutes.csv',mimeType:'text/csv',buffer});
      await page.waitForFunction(()=>!document.getElementById('meterOpen').disabled);
    };
    const rejected=async()=>{
      assert(await el('meterExport').isDisabled()&&await el('meterPrint').isDisabled());
      assert.equal(await el('meterResults').textContent(),'');
      assert((await el('meterFeedback').textContent()).length);
    };
    await minutes(Buffer.from(weeks[0].replace('00:01,','00:00,'))); await rejected();
    await minutes(Buffer.from(weeks[0].replace('118.716667','-1'))); await rejected();
    await minutes(Buffer.from('date,time,watts\n')); await rejected();
    const meterStart=clock();
    await minutes(joined); await onlyMeter();
    assert.equal((await el('meterMissed').textContent()).trim(),'174 / 361');
    const exported=await save('meterExport');
    summary.meter_import_through_download_us=us(meterStart);
    assert.deepEqual(exported,envelope);
    summary.meter_csv_sha256=sha(exported); summary.meter_blocks=reference.blocks;
    fs.writeFileSync(path.join(dir,'summary.csv'),exported);
    await click('meterLimit1');
    assert.equal((await el('meterMissed').textContent()).trim(),'222 / 451');
    await snap('meter-en');
    await el('meterFirst').fill('2200'); await rejected(); await click('meterRun'); await rejected();
    await el('meterSecond').fill(''); await click('meterRun'); await onlyMeter();
    assert.deepEqual(await save('meterExport'),Buffer.from(require('./meter.js').analyze(joined,[2200]).csv));
    await click('meterReset'); await onlyMeter();
    assert.deepEqual(await save('meterExport'),exampleCSV);
    await click('advisorTab'); await ready();
    assert.deepEqual(await save('advisorSave'),primary);
    assert.deepEqual(remote,[]);assert.deepEqual(errors,[]);
    await ctx.close();
    return {...summary,external_requests:remote.length,errors:errors.length,offline:true,status:'PASS'};
  }finally{await browser.close();}
}
run(...process.argv.slice(2)).then(x=>console.log(JSON.stringify(x))).catch(e=>{console.error(e);process.exitCode=1;});
