// Trusted local TEST build only. No network services, no field data.
'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url'),{chromium}=require('playwright');
const sha=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const clock=()=>process.hrtime.bigint(), us=t=>Number((clock()-t)/1000n);
async function run(file,dir){
  fs.mkdirSync(dir);
  const url=pathToFileURL(path.resolve(file)).href;
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM||undefined,
    ignoreDefaultArgs:['--enable-unsafe-swiftshader'],headless:true,
    args:['--disable-gpu','--disable-software-rasterizer','--disable-background-networking',
      '--num-raster-threads=1','--single-process','--in-process-gpu','--no-zygote']});
  const summary={html_sha256:sha(fs.readFileSync(file)),browser:browser.version(),node:process.version,
    playwright:require('playwright/package.json').version,script_sha256:sha(fs.readFileSync(__filename))};
  try{
    const ctx=await browser.newContext({offline:true,serviceWorkers:'block',acceptDownloads:true,
      viewport:{width:1440,height:1024},locale:'en-CA'});
    const errors=[],remote=[];
    ctx.on('request',r=>{if(!r.url().startsWith('blob:')&&r.url()!==url)remote.push(r.url())});
    const page=await ctx.newPage();
    page.setDefaultTimeout(60000);
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
    page.on('websocket',s=>remote.push(s.url()));
    const el=s=>page.locator('#'+s), click=s=>el(s).click();
    const ready=async()=>{
      await page.waitForFunction(()=>!document.getElementById('traceSave').disabled &&
        document.getElementById('traceRisk') && document.getElementById('traceStop'));
      await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
      assert(await el('traceSchedule').isVisible() && await el('traceStress').isVisible());
    };
    const save=async id=>{
      const [f]=await Promise.all([page.waitForEvent('download'),click(id)]);
      const data=fs.readFileSync(await f.path());
      await f.delete();
      return data;
    };
    const upload=async (name,buffer)=>{
      const [f]=await Promise.all([page.waitForEvent('filechooser'),click('trace'+name+'Open')]);
      await f.setFiles({name:name+'.csv',mimeType:'text/csv',buffer});
      await page.waitForFunction(k=>!document.getElementById('trace'+k+'Open').disabled&&
        document.getElementById('traceSave').disabled&&document.getElementById('traceResults').childElementCount===0,name);
    };
    const snap=async name=>page.screenshot({path:path.join(dir,name+'.png'),fullPage:true});
    const start=clock();
    await page.goto(url,{timeout:90000});
    await ready();
    summary.open_us=us(start);
    assert(!await page.evaluate(()=>navigator.onLine));
    const primary=await save('traceSave');
    assert.equal(JSON.parse(primary).plan.method,'frontier');
    fs.writeFileSync(path.join(dir,'decision.json'),primary);
    summary.decision_sha256=sha(primary);
    const files={};
    for(const name of ['Meter','History','Jobs'])files[name]=await save('trace'+name+'Save');
    const imported=clock();
    for(const name of Object.keys(files))await upload(name,files[name]);
    await click('traceRun');
    await ready();
    summary.import_ready_us=us(imported);
    const reloaded=await save('traceSave');
    summary.import_through_download_us=us(imported);
    assert.deepEqual(reloaded,primary);
    assert.equal((await save('traceScheduleSave')).toString().trim().split('\n').length,25);
    await click('traceReset');await ready();
    await snap('desktop');
    await click('traceLocked');await ready();
    const locked=await save('traceSave');
    assert.equal(JSON.parse(locked).plan.method,'locked');
    assert.equal(JSON.parse(locked).plan.stop,JSON.parse(primary).plan.choices[0].stop);
    fs.writeFileSync(path.join(dir,'control.json'),locked);
    summary.control_sha256=sha(locked);
    await click('fr');await ready();
    assert.equal(await page.locator('html').getAttribute('lang'),'fr');
    assert.deepEqual(await save('traceSave'),locked);
    await page.setViewportSize({width:390,height:844});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await snap('mobile-fr');
    await page.setViewportSize({width:1440,height:1024});
    await page.emulateMedia({media:'print'});
    for(const id of ['traceRisk','traceEvidence','traceMethod','traceAudit','traceSchedule'])
      assert(await el(id).isVisible(),id);
    const pdf=await page.pdf({path:path.join(dir,'print-fr.pdf'),preferCSSPageSize:true,printBackground:true});
    assert.equal(pdf.subarray(0,5).toString(),'%PDF-');
    await page.emulateMedia({media:'screen'});
    await click('en');await click('traceFrontier');await ready();
    assert.deepEqual(await save('traceSave'),primary);
    await el('traceCap').fill('150');await click('traceRun');
    assert(await el('traceSave').isDisabled()&&await el('tracePrint').isDisabled());
    await el('traceCap').fill('2500');
    await upload('Meter',Buffer.from('date,time,watts\n'));
    await upload('Jobs',files.Jobs);
    await click('traceRun');
    assert(await el('traceSave').isDisabled()&&await el('traceJobsSave').isDisabled());
    await upload('Meter',files.Meter);
    await el('traceProposed').fill('13:40');
    await el('traceValue').fill('0');
    await click('traceRun');await ready();
    const idle=JSON.parse(await save('traceSave'));
    assert.equal(idle.plan.jobs.length,0);
    assert.equal(idle.request.proposed,820);
    await click('deskTab');
    assert(await el('result').isVisible()&&await el('tracePanel').isHidden());
    assert.equal(sha(await save('export')),'17c3b0c650971f6f2295e3c59bc34cce4f8adb93f83fc06e2b115f4236e12054');
    await click('traceTab');await ready();
    assert.deepEqual(remote,[]);assert.deepEqual(errors,[]);
    await ctx.close();
    return {...summary,external_requests:remote.length,errors:errors.length,offline:true,status:'PASS'};
  }finally{await browser.close()}
}
run(...process.argv.slice(2)).then(x=>console.log(JSON.stringify(x))).catch(e=>{console.error(e);process.exitCode=1});
