// Offline regression for a locally built HTML file. Requires Playwright and axe-core.
// Run from this directory with "node test-control.cjs ../Genesis-Control-Omega.html".
'use strict';
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const {createHash}=require('node:crypto');
const html=path.resolve(process.argv[2]);
const axe=process.env.AXE_PATH||require.resolve('axe-core/axe.min.js');
const options={headless:true,args:['--disable-gpu','--disable-dev-shm-usage']};
if(process.env.CHROMIUM_PATH)options.executablePath=path.resolve(process.env.CHROMIUM_PATH);
const result={schema:'genesis-control/regression/2',file:createHash('sha256').update(fs.readFileSync(html)).digest('hex'),
  browser:null,axe:null,errors:[],externalRequests:[],layouts:0,workflows:0,history:0,trials:0,scans:[],field:false};
async function run(){
 const browser=await chromium.launch(options); result.browser=browser.version();
 try{
  const page=await browser.newPage({offline:true,viewport:{width:1280,height:900}});
  page.setDefaultTimeout(3500);
  page.on('pageerror',e=>result.errors.push(String(e).slice(0,320)));
  page.on('request',r=>{if(!/^(file|blob):/.test(r.url()))result.externalRequests.push(r.resourceType())});
  page.on('console',m=>{if(m.type()==='error')result.errors.push(m.text().slice(0,320))});
  await page.addInitScript({path:axe});
  await page.goto(pathToFileURL(html).href);
  result.axe=await page.evaluate(()=>axe.version);
  const click=selector=>page.locator(selector).first().click();
  const choice=(id,value)=>page.locator('#'+id).selectOption(value);
  const fill=(id,n)=>page.locator('#'+id).fill(String(n));
  const nav=v=>click('nav [data-view="'+v+'"]');
  const inspect=async tag=>{
   const widths=await page.evaluate(()=>[document.documentElement.scrollWidth,window.innerWidth]);
   assert.equal(widths[0],widths[1],'overflow '+tag);result.layouts++;
  };
  const scan=async tag=>{
   const check=await page.evaluate(async()=>{
    const a=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});
    return {violations:a.violations.map(v=>[v.id,v.nodes.map(n=>n.target)]),incomplete:a.incomplete.map(v=>v.id),passes:a.passes.length};
   });
   result.scans.push({tag,...check});
  };
  const download=async selector=>{
   const [file]=await Promise.all([page.waitForEvent('download'),click(selector)]);
   return JSON.parse(fs.readFileSync(await file.path()));
  };
  const {privateBuild,index,refs,trials,linked}=await page.evaluate(()=>({
   privateBuild:!!evidence.history,index:Object.keys(evidence.index||{}),
   refs:OmegaRules.workflows.flatMap(w=>w.clauses),
   trials:evidence.trials?.map(t=>t.trial_id)||[],
   linked:OmegaRules.workflows.flatMap(w=>w.trials)
  }));
  if(privateBuild){
   assert.ok(refs.every(k=>index.includes(k)));
   assert.equal(trials.length,20);
   assert.ok(trials.every(id=>linked.includes(id)));
   const bad=await page.evaluate(()=>Object.entries(evidence.index).filter(([k,row])=>row[2].some(id=>!evidence.index[id]?.[2].includes(k))).length);
   assert.equal(bad,0);
   result.linkedRecords=index.length;
   result.source=await page.evaluate(()=>evidence.source);
   result.q22Links=await page.evaluate(()=>evidence.trials.reduce((n,r)=>n+r.related_case_ids.split(',').filter(id=>id.trim().startsWith('R313-')).length,0));
   assert.equal(result.q22Links,43);
   assert.equal(index.length,429);
   const [q23,q24]=await page.evaluate(()=>['R314-','R315-'].map(p=>evidence.trials.reduce((n,r)=>n+r.related_case_ids.split(',').filter(id=>id.trim().startsWith(p)).length,0)));
   result.q23Links=q23;result.q24Links=q24;
   assert.equal(q23,32);assert.equal(q24,56);
   const uniqueCases=await page.evaluate(()=>new Set(evidence.trials.flatMap(r=>r.related_case_ids.split(',').map(x=>x.trim())).filter(id=>id.startsWith('R313-'))).size);
   assert.equal(uniqueCases,12);
  }
  await page.keyboard.press('Tab');assert.equal(await page.evaluate(()=>document.activeElement.id),'skip');
  await page.keyboard.press('Enter');assert.equal(await page.evaluate(()=>document.activeElement.id),'main');
  for(const lang of ['en','fr']){
   if(lang==='fr')await click('#lang');
   await nav('decisions');await choice('role','0');
   await page.setViewportSize({width:lang==='en'?1280:375,height:840});
   await scan(lang+'-founder');
   const workflows=new Set();
   for(let i=0;i<8;i++){
    await choice('role',String(i));
    const ids=await page.locator('#workflow option').evaluateAll(items=>items.map(n=>n.value));
    for(const id of ids){
     if(workflows.has(id))continue;
     workflows.add(id);result.workflows++;
     if(lang==='en')await click('aside [data-work="'+id+'"]');
     else await choice('workflow',id);
     assert.match(await page.locator('main article').innerText(),new RegExp(id));
     await inspect(lang+id);
     if(id==='W13'){
      assert.match(await page.locator('#windowResult').innerText(),/LAST_ELIGIBLE/);
      await fill('observations','20,15,60');
      assert.match(await page.locator('#windowResult').innerText(),/TIME_UNPROVEN/);
      await fill('observations','20,45,60');
      await scan(lang+'-clock');
     }
    }
   }
   assert.equal(workflows.size,19);
   await choice('role','1');await fill('seats',4);await fill('yes',3);
   assert.match(await page.locator('#assessment').innerText(),/3 \/ 4/);
   await fill('seats',5);assert.equal(await page.locator('#yes').inputValue(),'0');
   assert.match(await page.locator('#assessment').innerText(),/4 \/ 5/);
   await fill('conflicted',2);await fill('yes',4);
   assert.match(await page.locator('#assessment').innerText(),/INVALID_ROSTER/);
   await choice('role','3');await choice('phase','gap');
   assert.match(await page.locator('#assessment').innerText(),/NO_AUTHORITY/);
   await choice('phase','lost');await choice('admission','prior');
   assert.match(await page.locator('#assessment').innerText(),/NO_AUTHORITY/);
   await choice('admission','independent');
   assert.doesNotMatch(await page.locator('#assessment').innerText(),/NO_AUTHORITY/);
   assert.match(await page.locator('#assessment').innerText(),/REVIEW_PRIOR_ONLY/);
   await choice('phase','ordinary');await fill('conflicted',0);await fill('yes',4);
   await fill('fee',9);await fill('limit',108);assert.match(await page.locator('#assessment').innerText(),/EXCEEDS_LIMIT/);
   await fill('limit',109);await fill('yes',4);await choice('conflict','clear');
   await choice('language','mismatch');assert.equal(await page.locator('[data-choice="support"]').count(),0);
   await choice('language','match');await click('[data-choice="support"]');await inspect('confirmation');
   await scan(lang+'-confirmation');await page.keyboard.press('Escape');
   assert.equal(await page.locator('dialog[open]').count(),0);
   await click('[data-choice="refuse"]');await click('[data-confirm]');
   const packet=await download('[data-save="draft"]');
   assert.equal(packet.exposure.total,'109');assert.equal(packet.signature,null);assert.equal(packet.authority,false);
   assert.equal(packet.approvals.length,0);assert.equal(packet.certifiedEffect,null);
   await fill('fee',11);assert.equal(await page.locator('[data-save="draft"]').count(),0);
   await click('#recover');await scan(lang+'-recovery');
   assert.match(await page.locator('.remedy').innerText(),/Article 10/);
   const outline=await download('[data-petition="protected"]');assert.equal(outline.status,'UNSENT');
   if(await page.locator('[data-view="histories"]').count()){
    await nav('decisions');await choice('role','0');await click('[data-inspect="4"]');
    assert.ok((await page.locator('#claim').innerText()).includes('60 + 5 = 65'));
    await nav('histories');
    result.operatingViews=result.operatingViews||0;
    const origins=new Set();
    await page.setViewportSize({width:lang==='fr'?320:1280,height:820});
    const profiles=await page.evaluate(()=>Object.keys(evidence.runs));
    for(const run of profiles){
     await click('[data-run="'+run+'"]');
     const heights=await page.locator('#runSelect option').evaluateAll(items=>items.map(n=>n.value));
     assert.equal(heights.length,run==='expiry'?35:run==='hold'?36:75);
     await choice('lookup','4');
     assert.match(await page.locator('#record h2').innerText(),/^H4 /);
     const advice=new Set();
     for(let i=0;i<8;i++){
      await choice('readerRole',String(i));
      advice.add(await page.locator('#perspective').innerText());
      const text=await page.locator('#claim').innerText();assert.ok(text.includes('40 + 4 = 44')&&text.includes('60 + 5 = 65'));
     }
     assert.equal(advice.size,8);
     const part=await download('[data-save="run"]');
     assert.equal(part.block.effectId,'bridge:1');
     assert.equal(part.block.bridge.effects.length,1);
     assert.equal(part.block.bridge.principal,60);
     await page.locator('#record details').first().locator('summary').click();
     await inspect(lang+'-'+run+'-evidence');
     for(const h of heights){
      await choice('runSelect',h);
      assert.match(await page.locator('#record h2').innerText(),new RegExp('^H'+h+' '));
      await inspect(run+h);
      if(run!=='expiry'&&run!=='hold'&&['28','29','30','34','37','38'].includes(h)){
       const label=await page.locator('#basis').innerText();
       assert.match(label,h==='28'?/Funding only|Financement seulement/:
        ['29','30','37'].includes(h)?/Exact advance order|Ordre préalable exact/:/Standing grant|Autorisation permanente/);
       assert.equal(/quorum loss|sans quorum/.test(label),h==='34');
       assert.match(await page.locator('.remedy').innerText(),/Article 10/);
       result.basisChecks=(result.basisChecks||0)+1;
       if(h==='34'&&run==='installed-constitutional-test')await scan(lang+'-retained');
      }
      if(run==='hold'&&['5','6','11','22','23','24','25'].includes(h)){
       const panel=page.locator('.dispute').first();
       const line=await panel.locator('strong').innerText();
       if(h==='25')assert.match(line,/Paid|Réglé/);
       else if(h==='5'||h==='24')assert.match(line,/No active|Aucun blocage/);
       else assert.match(line,/Held|Bloqué/);
       if(h==='11')await scan(lang+'-held');
       result.holdChecks=(result.holdChecks||0)+1;
      }
      result.operatingViews++;
     }
     const marker=await download('[data-save="run"]');
     origins.add(marker.origin);
     assert.equal(marker.profile,run);
     assert.equal(marker.block.due,0);
     assert.equal(marker.block.first,run==='expiry'?34:run==='hold'?11:8);
     assert.equal(marker.block.bridge.effects.length,2);
     assert.equal(marker.block.bridge.paid+marker.block.bridge.consumed,109);
     assert.equal(marker.block.bridge.principal+marker.block.bridge.fees,0);
     assert.equal(marker.block.retired,run==='expiry'?25:run==='hold'?11:8);
     await page.locator('#record summary').last().click();
     const upload=page.locator('#runProof');
     await upload.setInputFiles({name:'unrelated',mimeType:'application/json',buffer:Buffer.from('{}')});
     await page.locator('#match').getByText(/Different|différents/).waitFor();
     const root=run.startsWith('installed-')?process.env.TEST_INSTALLED:process.env.TEST_HISTORIES;
     if(root){
      await upload.setInputFiles(path.resolve(root,run.replace(/^installed-/,''),String(marker.block.height)));
      await page.locator('#match').getByText(/Exact file|Fichier identique/).waitFor();
     }
     await scan(lang+'-'+run);
     await click('#claim [data-runheight="4"]');assert.match(await page.locator('#record h2').innerText(),/^H4 /);
     if(run!=='expiry'&&run!=='hold'){
      const rows=await page.evaluate(run=>evidence.runs[run].blocks,run);
      assert.equal(rows[21].reused,rows[20].funding);
      assert.equal(rows[26].renewedFrom,'prior');
      assert.equal(rows[33].before,'lost');assert.ok(rows[33].permitted);
      assert.deepEqual(rows.filter(x=>x.action==='activate').map(x=>x.height),[68,72]);assert.equal(rows.at(-1).action,'ratify');
     }
    }
    assert.equal(origins.size,profiles.length);result.originCount=origins.size;
   }


   await nav('handoff');
   if(privateBuild){
    for(const h of [11,12,18,19,40,41,42,43,44,45,46,48,49]){
     const stage=h<18?12:h<40?19:h<48?46:49;
     await click('.rail [data-height="'+stage+'"]');
     await click('.tabs [data-height="'+h+'"]');
     await inspect(lang+'-H'+h);result.history++;
     assert.match(await page.locator('.hero').innerText(),new RegExp('H'+h+' '));
    }
    const locator=await download('[data-save="locator"]');
    assert.equal(locator.block.unpaid,4);assert.equal(locator.block.claim,'paid');
    await scan(lang+'-history');
    await nav('sources');await fill('query','9.16');await scan(lang+'-sources');await click('#hits [data-ref="9.16"]');
    await choice('relationship','exact');assert.ok(await page.locator('#linked button').count()>0);
    await click('dialog [data-ref]');await click('dialog [data-back]');
    assert.equal(await page.locator('#modalTitle').innerText(),'9.16');await click('#close');
    await nav('trials');
    for(const id of trials){
     await choice('trialSelect',id);
     const instructions=await page.evaluate(([id,lang])=>evidence.trials.find(x=>x.trial_id===id).prompt[lang==='en'?0:1],[id,lang]);
     assert.ok((await page.locator('#prompt').textContent()).includes(instructions));
     await inspect(lang+'-'+id);result.trials++;
    }
    await choice('scope','local');await choice('outcome','partial');await fill('errors',1);
    const notes=await download('[data-save="observations"]');
    assert.equal(notes.rows.length,20);assert.equal(notes.rows[19].data.errors,'1');
    assert.equal(notes.rows[0].data.scope,'unrun');await scan(lang+'-trials');
   }
   await nav('workload');await inspect(lang+'-workload');await scan(lang+'-workload');
   if(lang==='en'){
    const start=await download('[data-save="costs"]');
    assert.ok(start.methods.every(s=>s.totals.minutes===null&&s.totals.unit===null));
    for(let i=0;i<3;i++){
     await choice('method',String(i));
     for(let j=0;j<8;j++){
      await choice('worker',String(j));
      await page.locator('[id^="mins-"]').evaluateAll(items=>items.forEach(e=>{e.value='1';e.dispatchEvent(new Event('input',{bubbles:true}))}));
     }
     await page.locator('[id^="svc-"]').evaluateAll(items=>items.forEach(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}))}));
     await fill('svc-assigned',3);await fill('svc-eligible',2);await fill('svc-correct',i);
     await fill('svc-first',300);await fill('svc-repeat',200);
    }
    const costs=await download('[data-save="costs"]');
    assert.deepEqual(costs.methods.map(m=>m.totals.unit),[null,72,36]);
    assert.deepEqual(costs.methods.map(m=>m.totals.perSuccessCents),[null,500,250]);
    await fill('svc-correct',4);await click('[data-save="costs"]');assert.equal(await page.locator('dialog[open]').count(),1);await click('#close');await fill('svc-correct',2);
    result.workloadMethods=3;
   }
   await nav('guide');assert.match(await page.locator('.remedy').innerText(),/Article 10/);await inspect('guide');await scan(lang+'-guide');
   await nav('decisions');await choice('role','0');
   for(const width of [320,390,768,1280]){await page.setViewportSize({width,height:800});await inspect(lang+'-'+width)}
  }
  assert.deepEqual(result.errors,[]);assert.deepEqual(result.externalRequests,[]);
  assert.equal(result.scans.reduce((n,s)=>n+s.violations.length,0),0,'axe findings');
 }finally{await browser.close()}
}
run().then(()=>{result.status='PASS'}).catch(e=>{result.status='FAIL';console.error(e);process.exitCode=1})
 .finally(()=>console.log(JSON.stringify(result,null,2)));
