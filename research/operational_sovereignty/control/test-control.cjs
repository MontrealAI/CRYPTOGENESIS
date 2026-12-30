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
   assert.equal(await page.evaluate(()=>Object.keys(evidence.starts).length),81);
   assert.equal(await page.evaluate(()=>Object.keys(evidence.exercises).length),14);
   const titleRoutes=await page.evaluate(()=>{
    const fields=[document.getElementById('taskFind')];
    let matched=0;
    for(const [id,item] of Object.entries(evidence.tasks))for(const title of item.task){
     fields[0].value=title;fields[0].dispatchEvent(new Event('input',{bubbles:true}));
     if(document.querySelector('#taskHits button')?.dataset.openwork===id)matched++;
    }
    return matched;
   });
   assert.equal(titleRoutes,38);result.exactTaskTitles=titleRoutes;
   result.linkedRecords=index.length;
   result.source=await page.evaluate(()=>evidence.source);
   result.q22Links=await page.evaluate(()=>evidence.trials.reduce((n,r)=>n+r.related_case_ids.split(',').filter(id=>id.trim().startsWith('R313-')).length,0));
   assert.equal(result.q22Links,43);
   assert.equal(index.length,434);
   const [q23,q24,q25,q26]=await page.evaluate(()=>['R314-','R315-','R316-','R317-'].map(p=>evidence.trials.reduce((n,r)=>n+r.related_case_ids.split(',').filter(id=>id.trim().startsWith(p)).length,0)));
   result.q26Links=q26;assert.equal(q26,5);result.q25Links=q25;assert.equal(q25,13);result.q23Links=q23;result.q24Links=q24;
   assert.equal(q23,32);assert.equal(q24,56);
   const uniqueCases=await page.evaluate(()=>new Set(evidence.trials.flatMap(r=>r.related_case_ids.split(',').map(x=>x.trim())).filter(id=>id.startsWith('R313-'))).size);
   assert.equal(uniqueCases,12);
   assert.equal(await page.evaluate(()=>Object.keys(evidence.routes).length),163);
   assert.equal(await page.evaluate(()=>Object.keys(evidence.tasks).length),19);
   const ids=await page.evaluate(()=>[...Object.keys(evidence.tasks),...Object.keys(evidence.index)]);
   await click('[data-view="sources"]');
   const badLookup=await page.evaluate(ids=>ids.filter(id=>{
    const control=document.getElementById('query');
    control.value=id;control.dispatchEvent(new Event('input',{bubbles:true}));
    const row=document.querySelector('#hits button')?.dataset;
    return (row?.ref||row?.openwork)!==id;
   }),ids);
   assert.deepEqual(badLookup,[]);result.exactSearches=ids.length;
   const titles=await page.evaluate(()=>{
    const input=document.getElementById('query');
    return Object.entries(evidence.tasks).flatMap(([id,item])=>item.task.filter(title=>{
     input.value=title;input.dispatchEvent(new Event('input',{bubbles:true}));
     return document.querySelector('#hits button')?.dataset.openwork!==id;
    }));
   });
   assert.deepEqual(titles,[]);
   const cases=await page.evaluate(()=>{
    const input=document.getElementById('query');
    return Array.from({length:20},(_,i)=>'T'+String(i+1).padStart(2,'0')).flatMap(id=>[id,id.toLowerCase()].map(q=>{
     input.value=q;input.dispatchEvent(new Event('input',{bubbles:true}));
     return [id,document.querySelector('#hits button')?.dataset.trial];
    }));
   });
   assert.ok(cases.every(([a,b])=>a===b));
   await nav('decisions');
   const taskTrials=await page.evaluate(()=>{
    const input=document.getElementById('taskFind');
    return Array.from({length:20},(_,i)=>'T'+String(i+1).padStart(2,'0')).flatMap(id=>[id,id.toLowerCase()].map(q=>{
     input.value=q;input.dispatchEvent(new Event('input',{bubbles:true}));
     return [id,document.querySelector('#taskHits button')?.dataset.trial];
    }));
   });
   assert.deepEqual(cases,taskTrials);result.trialSearches=cases.length*2;
   if(process.env.TEST_REVIEW_ROOT){
    // Read pinned comparison data as text. No external code runs.
    const study=(name,pin)=>{
     const data=fs.readFileSync(path.join(process.env.TEST_REVIEW_ROOT,name));
     assert.equal(createHash('sha256').update(data).digest('hex'),pin);
     return String(data);
    };
    const tests=study('guide_test.cjs','5777be2e3a2450e30225b7131df381196c7052728bb1564a85c5d1a81fd77aeb');
    const queries=JSON.parse(tests.match(/for\(const \[target,lang,q\] of (\[\[.*?\]\])\)/)[1]);
    const queryChecks=queries.map(([id,,q])=>[q,[id]]);
    const clarifications=tests.match(/for\(const \[q,expected\] of (\[\[.*?\]\])\)/)[1];
    const pairs=[...clarifications.matchAll(/\['([^']+)','([W0-9,]+)'\]/g)].map(([,q,ids])=>[q,ids.split(',')]);
    assert.equal(pairs.length,6);
    const earlier=JSON.parse(study('review/R3.18-guide-check.json','472d0d4e723d9c008ea3e80ca6cc5134849b7c24f56c2f2c911078cd8e48b00b'));
    const probes=[...queryChecks,...pairs,...earlier.audit.map(x=>[x.q,x.filter])];
    const checkQueries=async (id,pane)=>page.evaluate(([id,pane,cases])=>{
      const input=document.getElementById(id);
      return cases.flatMap(([q,expected])=>{
       input.value=q;input.dispatchEvent(new Event('input',{bubbles:true}));
       const ids=Array.from(document.querySelectorAll('#'+pane+' button[data-openwork]'),b=>b.dataset.openwork);
       return ids.join()===expected.join()?[]:[{q,ids,expected}];
      });
    },[id,pane,probes]);
    assert.deepEqual(await checkQueries('taskFind','taskHits'),[]);
    await nav('sources');assert.deepEqual(await checkQueries('query','hits'),[]);
    result.natural=queries.length;result.clarifications=pairs.length;result.additional=earlier.audit.length;
   }

   await page.reload();

  }
  await page.keyboard.press('Tab');assert.equal(await page.evaluate(()=>document.activeElement.id),'skip');
  await page.keyboard.press('Enter');assert.equal(await page.evaluate(()=>document.activeElement.id),'main');
  for(const lang of ['en','fr']){
   if(lang==='fr')await click('#lang');
   await nav('decisions');await choice('role','0');
   await page.setViewportSize({width:lang==='en'?1280:375,height:840});
   await scan(lang+'-founder');
   await click('#captureOptions summary');await choice('captureRole','1');
   assert.equal(await page.locator('[data-timer=export]').isDisabled(),true);
   await click('[data-timer=switch]');await nav('guide');await choice('captureRole','8');
   await scan(lang+'-timing');
   const times=await download('[data-timer=export]');
   assert.equal(times.schema,'R318-visible-v1');
   assert.deepEqual(times.observations.map(r=>[r.role,r.language,r.section]),[['1',lang,'W01'],['1',lang,'guide'],['8',lang,'guide']]);
   assert(times.observations.every((r,i)=>r.visible_ms>=0&&r.sequence===i+1));
   await click('[data-timer=clear]');
   await nav('workload');await choice('captureRole','3');
   await click('[data-timer=switch]');await choice('captureRole','7');
   await choice('worker','4');await choice('method','1');
   assert.equal(await page.locator('#captureRole').inputValue(),'7');
   await nav('trials');assert.equal(await page.locator('#captureRole').inputValue(),'7');
   const observedTrial=privateBuild?'trial-'+await page.locator('#trialSelect').inputValue():'guide';
   await choice('captureRole','2');await nav('workload');
   assert.equal(await page.locator('#captureRole').inputValue(),'2');
   assert.equal(await page.locator('#worker').inputValue(),'4');
   await choice('captureRole','6');
   const spans=(await download('[data-timer=export]')).observations;
   assert.deepEqual(spans.map(r=>r.role),['3','7','7','2','2','6']);
   assert.ok(spans.every((r,i)=>r.sequence===i+1&&r.language===lang));
   assert.equal(spans[0].section,'guide');
   assert.equal(spans[2].section,observedTrial);
   await click('[data-timer=clear]');await click('#captureOptions summary');
   await choice('worker','0');await choice('method','0');
   result.observedRoleChecks=(result.observedRoleChecks||0)+1;
   await nav('decisions');result.timerChecks=(result.timerChecks||0)+1;
   const routing=await page.evaluate(()=>{
    const failures=[],control=id=>document.getElementById(id);
    document.querySelector('[data-clear="taskFind"]').click();
    const use=role=>{
     const menu=control('role');menu.value=String(role);
     menu.dispatchEvent(new Event('change',{bubbles:true}));
    };
    const fallback=[0,0,0,0,1,3,0,1,0,2,1,7,2,5,5,6,4,2,2];
    for(let role=0;role<8;role++){
     use(role);
     const available=new Set(Array.from(control('workflow').options,x=>x.value));
     for(const {id} of OmegaRules.workflows){
      if(control('role').value!==String(role))use(role);
      const expected=available.has(id)?role:fallback[Number(id.slice(1))-1];
      const button=document.querySelector('#taskHits [data-openwork="'+id+'"]');
      button.click();
      if(control('role').value!==String(expected)||control('workflow').value!==id)failures.push([role,id,expected]);
     }
    }
    use(0);return failures;
   });
   assert.deepEqual(routing,[]);
   result.perspectiveRoutes=(result.perspectiveRoutes||0)+8*19;
   await click('#founderScope [data-openwork="W11"]');
   assert.equal(await page.locator('#workflow').inputValue(),'W11');
   assert.equal(await page.locator('#role').inputValue(),'0');
   await choice('role','0');
   await click('#founderScope [data-work="W12"]');
   assert.equal(await page.locator('#workflow').inputValue(),'W12');
   assert.equal(await page.locator('#role').inputValue(),'0');
   assert.equal((await download('[data-petition="protected"]')).authority,false);
   await choice('role','0');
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
     if(privateBuild){
      const detail=await page.evaluate(([id,i])=>{
       const item=evidence.tasks[id],node=document.getElementById('taskCard');
       const refs=Array.from(node.querySelectorAll('[data-ref]'),b=>b.dataset.ref);
       return ['task','action','evidence','role'].every(k=>node.textContent.includes(item[k][i]))&&
         JSON.stringify(refs)===JSON.stringify(item.refs);
      },[id,lang==='fr'?1:0]);
      assert.ok(detail,'wrong task or references '+id);
      result.taskCards=(result.taskCards||0)+1;
      await click('#practice');
      assert.equal(await page.locator('#answer').getAttribute('open'),null);
      await click('#answer summary');await click('[data-practice-lang]');
      assert.equal(await page.locator('html').getAttribute('lang'),lang==='fr'?'en':'fr');
      assert.ok(await page.locator('#answer p').isVisible());
      await click('[data-practice-lang]');await click('dialog [data-resume]');
      assert.equal(await page.locator('#workflow').inputValue(),id);
      assert.equal(await page.evaluate(()=>document.activeElement.id),'practice');
      result.practiceReturns=(result.practiceReturns||0)+1;
      await click('[data-parallel]');assert.ok(await page.locator('#otherGuide').isVisible());
      assert.equal(await page.locator('#otherGuide').getAttribute('lang'),lang==='fr'?'en':'fr');
      await click('[data-parallel]');assert.ok(await page.locator('#otherGuide').isHidden());
     }
     if(id==='W01'){
      await click('#founderScope summary');await inspect(lang+'-founder-scope');
      assert.equal(await page.locator('#founderScope [data-work="W12"]').count(),1);
     }
     if(id==='W11'){
      const read=async code=>assert.equal(await page.locator('#capacityResult code').textContent(),code);
      await read('EXAMINE_EXCEPTIONAL_ROUTE');
      await choice('phase','gap');await read('EXAMINE_EXCEPTIONAL_ROUTE');
      await choice('loss','short');await read('EXAMINE_EXCEPTIONAL_ROUTE');
      assert.match(await page.locator('#capacityResult').innerText(),/Two available|deux membres disponibles/);
      const variants=await page.evaluate(()=>Object.keys(evidence.variants||{}));
      if(privateBuild)assert.equal(variants.length,29);
      for(const name of variants){
       await choice('variant',name);
       const e=await page.evaluate(name=>{
        const {facts,expected}=evidence.variants[name],x=OmegaRules.illustration(facts);
        return [expected,[x.threshold,x.structural,x.shortfall,x.filled,x.availableNow,x.disposition,x.voteTest]];
       },name);
       assert.deepEqual(e[0],e[1]);
       assert.equal((await page.locator('#countResult dd').allTextContents())[3],e[0][2]+' / '+await page.evaluate(name=>evidence.variants[name].facts.requested,name)+' / '+e[0][3]);
       await inspect(lang+'-count-'+name);
       result.vectorViews=(result.vectorViews||0)+1;
      }
      await choice('variant','mixed');
      assert.doesNotMatch(await page.locator('#assessment').innerText(),/WRONG_PHASE/);
      for(const [loss,code] of [['mixed','DEPENDENT_DECISIONS_HELD'],['absent','DEPENDENT_DECISIONS_HELD'],
        ['dissent','THRESHOLD_POSSIBLE'],['never','NEVER_CONSTITUTED'],['two','EXAMINE_EXCEPTIONAL_ROUTE']]){
       await choice('loss',loss);await read(code);
      }
      for(const [condition,code] of [['alternate','CHECK_ALTERNATES'],['continuity','REVIEWER_PLAN_REQUIRED'],
       ['silent','CURRENT_ASSENT_REQUIRED'],['panel','SHARED_CONTROL'],['change','REFRESH_APPROVALS'],
       ['finality','NO_FINALITY'],['advance','EXAMINE_EXCEPTIONAL_ROUTE']]){
       await choice('condition',condition);await read(code);
      }
      await choice('affectedBody','governors');await read('NEVER_CONSTITUTED');
      await choice('affectedBody','reviewers');
      await click('[data-choice="defer"]');await click('[data-confirm]');
      const preference=await download('[data-save="draft"]');
      assert.equal(preference.restoration.available,2);assert.equal(preference.restoration.threshold,3);
      assert.equal(preference.restoration.condition,'advance');assert.equal(preference.restoration.authority,false);
      await choice('loss','mixed');assert.equal(await page.locator('[data-save="draft"]').count(),0);
      await choice('loss','two');await choice('condition','qualified');
      await scan(lang+'-restoration');
      if(await page.locator('#reviewStudy').count()){
       const reviews=await page.evaluate(()=>Object.keys(evidence.reviewers));
       assert.equal(reviews.length,20);
       for(const key of reviews){
        await choice('reviewKey',key);
        const frames=await page.evaluate(key=>evidence.reviewers[key].frames,key);
        for(const b of frames){
         await choice('reviewHeight',String(b.height));
         assert.equal(await page.locator('#reviewHeight').inputValue(),String(b.height));
         assert.ok((await page.locator('#reviewStudy details').first().textContent()).includes(b.receipt));
         const projected=await page.evaluate(row=>OmegaRules.counts(row),b);
         assert.deepEqual(projected,{threshold:b.threshold,structural:b.structural,shortfall:b.shortfall,available:b.available});
         if(b.action==='reviewinstall'){
          assert.deepEqual(b.panel,[3,3]);assert.equal(b.votes,0);
          assert.equal(b.structural,b.threshold);assert.equal(b.filled,b.requested);
          assert.equal(b.available,key.endsWith('/partial')?2:b.threshold);
          assert.ok((await page.locator('#reviewSummary').innerText()).includes(b.threshold+' / 0'));
         }
         if(b.action==='reviewrestart')assert.equal(b.votes,b.threshold);
         await inspect('reviewer-'+key+'-'+b.height);
         result.reviewerViews=(result.reviewerViews||0)+1;
        }
        if(key.startsWith('shortfall')){
         assert.ok(await page.locator('#denials li').count()>0);
         if(key.endsWith('/partial')){
          assert.deepEqual(frames.slice(10,14).map(b=>[b.available,b.votes,b.due]),[[2,0,65],[2,0,65],[3,0,65],[3,3,65]]);
          await click('[data-review-height="11"]');
          assert.match(await page.locator('#reviewSummary').innerText(),/Do not fill|Ne pourvoyez/);
         }
         if(key.endsWith('/permanent'))assert.equal(frames.at(-1).governors.permanent.length,2);
         if(key.endsWith('/strict'))assert.equal(frames[3].filled,2);
         if(key.endsWith('/alternate'))assert.equal(frames[3].alternates,1);
        }
        if(key.endsWith('/target')){
         assert.deepEqual(frames.filter(b=>b.action==='reviewinstall').map(b=>b.height),[13,23]);
         assert.deepEqual(frames.filter(b=>b.action==='reviewrestart').map(b=>b.height),[14,24]);
         assert.equal(frames[2].instrumentKind,'standing');
         assert.deepEqual(frames.slice(4,7).map(b=>[b.inactive,b.due]),[[0,65],[0,65],[1,65]]);
         assert.equal(frames[12].pending,'restart');assert.equal(frames[13].pending,null);
         assert.equal(frames[12].basis,'current');assert.equal(frames[22].basis,'prior');
         assert.equal(frames[22].due,65);assert.equal(frames[35].first,36);assert.equal(frames[36].due,0);
         await click('[data-review-height="23"]');
         const marker=await download('[data-save="review"]');
         assert.equal(marker.block.receipt,frames[22].receipt);
         assert.equal(marker.authority,false);
         if(process.env.TEST_REVIEWERS){
          await click('#reviewStudy summary');
          await page.locator('#reviewFile').setInputFiles(path.resolve(process.env.TEST_REVIEWERS,key,'23'));
          await page.locator('#match').getByText(/Exact file|Fichier identique/).waitFor();
         }
        }
        if(key.endsWith('/crossing')){
         assert.equal(frames[11].action,'reviewinstall');assert.equal(frames[11].pending,null);
         assert.equal(frames[11].retired,6);assert.equal(frames[12].first,13);
         await click('[data-review-height="12"]');
         assert.match(await page.locator('#reviewSummary').innerText(),/No pending report|Aucun rapport en attente/);
        }
        if(key.endsWith('/dependency'))assert.equal(frames.at(-1).eligible,2);
        if(key.endsWith('/drift'))assert.equal(frames.at(-1).first,frames.at(-1).height);
        await scan(lang+'-'+key);
       }
      }
     }
     if(id==='W06'||id==='W15'){
      const partial=await page.locator('#partialExample dd').allTextContents();
      assert.match(partial[0],/FEE_EXCEEDED/);assert.doesNotMatch(partial[0],/GROSS_EXCEEDED/);
      assert.match(partial[1],/FEE_EXCEEDED.*GROSS_EXCEEDED/);assert.doesNotMatch(partial[2],/EXCEEDED/);
     }
     if(id==='W04'){
      await choice('phase','ordinary');await fill('seats',4);await fill('yes',3);
      assert.match(await page.locator('#assessment').innerText(),/3 \/ 4/);
      assert.doesNotMatch(await page.locator('#assessment').innerText(),/WRONG_PHASE|INVALID_OPENING/);
      await fill('seats',2);assert.match(await page.locator('#assessment').innerText(),/INVALID_OPENING/);
      await choice('phase','founding');assert.doesNotMatch(await page.locator('#assessment').innerText(),/INVALID_OPENING/);
     }
     if(id==='W04'&&await page.locator('#openingMode').count()){
      for(const [mode,votes] of [['zero','0 / 0'],['partial','0 / 2'],['ordinary','3 / 4']]){
       await choice('openingMode',mode);
       assert.ok((await page.locator('#opening').innerText()).includes(votes));
       assert.match(await page.locator('#opening').innerText(),/5 \/ 5 \/ 5/);
       await page.locator('#opening summary').first().click();await inspect(lang+mode);
       assert.equal(await page.locator('#opening details').first().locator('dd').count(),6);
       result.openingViews=(result.openingViews||0)+1;
      }
      await scan(lang+'-opening');
     }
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
   await click('#taskSearch summary');await fill('taskFind','W06');
   if(privateBuild){
    const print=await page.evaluate(()=>{
     const old=window.print;
     let paper;
     window.print=()=>{
      const sheet=document.getElementById('guidePrint');
      paper=[sheet.querySelectorAll('article').length,sheet.querySelector('h2').textContent,
       sheet.querySelectorAll('article [lang]').length,!!sheet.querySelector('input,select,button')];
     };
     try{
      document.querySelector('[data-parallel]').click();
      document.getElementById('printGuide').click();
      document.querySelector('[data-parallel]').click();
      return [paper,!!document.getElementById('guidePrint'),document.getElementById('taskFind').value];
     }finally{window.print=old}
    });
    assert.deepEqual(print,[[1,'W06',2,false],false,'W06']);result.filteredPrintChecks=(result.filteredPrintChecks||0)+1;
   }
   await click('#taskHits [data-openwork="W06"]');
   await fill('fee',7);
   await nav('sources');
   if(privateBuild){
    for(const [term,expected] of [['paiement conteste',['W12']],['lost my device',['W14']],
      ['confirmation manquante',['W15']],['genèse',['W04']]]){
     await fill('query',term);
     for(const id of expected)assert.equal(await page.locator('#hits [data-openwork="'+id+'"]').count(),1);
    }
    for(const [type,n] of [['clauses',210],['schedules',34],['supplement',27],['cases',163],['tasks',19],['trials',20],['all',473]]){
     await choice('scopeFilter',type);await click('[data-clear="query"]');
     assert.equal(await page.locator('#hits button').count(),n);
    }
    await fill('query','§ 9.17');
    assert.equal(await page.locator('#hits button').first().getAttribute('data-ref'),'9.17');
    await fill('query','R316-02');await click('#hits [data-ref="R316-02"]');
    await click('dialog [data-localize]');
    assert.equal(await page.locator('#modalTitle').innerText(),'R316-02');
    await click('dialog [data-localize]');
    assert.equal(await page.locator('dialog [data-trial]').count(),8);
    await click('dialog [data-trial]');await click('[data-resume]');
    await page.evaluate(()=>{location.hash='W06';window.dispatchEvent(new HashChangeEvent('hashchange'))});
    assert.equal(await page.locator('#workflow').inputValue(),'W06');
   }else{
    await fill('query','W04');await click('[data-resume]');
   }
   assert.equal(await page.locator('#fee').inputValue(),'7');
   await fill('fee',9);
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
   assert.equal(await page.locator('#role').inputValue(),'5');
   assert.match(await page.locator('.remedy').innerText(),/Article 10/);
   const outline=await download('[data-petition="protected"]');assert.equal(outline.status,'UNSENT');
   if(await page.locator('[data-view="histories"]').count()){
    await nav('decisions');await choice('role','0');await click('[data-inspect="4"]');
    assert.ok((await page.locator('#claim').innerText()).includes('60 + 5 = 65'));
    await choice('readerRole','2');
    await click('#record [data-work="W12"]');
    assert.equal(await page.locator('#workflow').inputValue(),'W12');
    assert.equal(await page.locator('#role').inputValue(),'7');
    await nav('histories');
    result.operatingViews=result.operatingViews||0;
    const origins=new Set();
    await page.setViewportSize({width:lang==='fr'?320:1280,height:820});
    const profiles=await page.evaluate(()=>Object.keys(evidence.runs));
    for(const run of profiles){
     await click('[data-run="'+run+'"]');
     const heights=await page.locator('#runSelect option').evaluateAll(items=>items.map(n=>n.value));
     assert.equal(heights.length,run==='expiry'?35:run==='hold'?36:run.startsWith('dispute')?44:75);
     const handed=lang==='en'?'Appoint and hand over together':'Nommer et transférer en une seule opération';
     const captions=await page.locator('#runSelect option').allTextContents();
     assert.deepEqual(captions.filter(x=>x.includes(handed)).map(x=>x.split(' ')[0]),
       [run==='expiry'?'H34':run==='hold'?'H11':run.startsWith('dispute')?'H23':'H8']);
     const count=await page.locator('aside details').first().locator('dt').evaluateAll((nodes,label)=>
       nodes.find(n=>n.textContent===label)?.nextElementSibling.textContent,
       lang==='en'?'Governor appointments':'Nominations de gouverneurs');
     assert.equal(Number(count),captions.filter(x=>/Add a Governor|Ajouter un gouverneur/.test(x)).length+1);
     assert.ok(!(await page.locator('aside details').first().textContent()).includes(handed));
     const settlements=await page.evaluate(key=>evidence.runs[key].blocks.filter(b=>b.action==='discharge').map(b=>String(b.height)),run);
     assert.ok(settlements.length>0);
     if(run.startsWith('dispute'))assert.match(await page.locator('.hero').innerText(),/separate ground|chaque motif/);
     const first=run.startsWith('dispute')?'6':'4';
     await choice('lookup',first);
     assert.match(await page.locator('#record h2').innerText(),new RegExp('^H'+first+' '));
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
      if(settlements.includes(h)){
       assert.match(await page.locator('#basis').innerText(),/until settlement under fresh authority|jusqu’au règlement sous nouvelle autorisation/);
       assert.match(await page.locator('#claim').innerText(),/Fully settled|Règlement complet/);
       result.freshSettlements=(result.freshSettlements||0)+1;
      }
      await inspect(run+h);
      if(!['expiry','hold','dispute','dispute-inert'].includes(run)&&['28','29','30','34','37','38'].includes(h)){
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
      if(run.startsWith('dispute')){
       const n=Number(h),expected=({4:0,5:1,6:1,10:2,11:3,13:4,23:4,26:4,28:3,30:2,31:1,32:0,35:0,39:1,42:0,44:0})[n];
       if(expected!==undefined){
        const panels=page.locator('.dispute');
        assert.equal(await panels.locator('.grounds li').count(),expected,'aggregate H'+n);
        if(n===26){
         assert.equal(await panels.locator('.reviewCase').count(),4);
         await panels.last().locator('summary').last().click();await inspect(lang+'-four-grounds');
         await scan(lang+'-disputed');
        }
        if(n===35||n===44)assert.match(await panels.last().locator('strong').innerText(),/Paid|Réglé/);
        result.disputeChecks=(result.disputeChecks||0)+1;
       }
      }
      result.operatingViews++;
     }
     const marker=await download('[data-save="run"]');
     origins.add(marker.origin);
     assert.equal(marker.profile,run);
     assert.equal(marker.block.due,0);
     assert.equal(marker.block.first,run==='expiry'?34:run==='hold'?11:run.startsWith('dispute')?23:8);
     assert.equal(marker.block.bridge.effects.length,2);
     assert.equal(marker.block.bridge.paid+marker.block.bridge.consumed,109);
     assert.equal(marker.block.bridge.principal+marker.block.bridge.fees,0);
     assert.equal(marker.block.retired,run==='expiry'?25:run==='hold'?11:run.startsWith('dispute')?23:8);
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
     await click('#claim [data-runheight="'+first+'"]');assert.match(await page.locator('#record h2').innerText(),new RegExp('^H'+first+' '));
     if(!['expiry','hold','dispute','dispute-inert'].includes(run)){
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
    assert.equal(await page.locator('#scope').inputValue(),'unrun');
    await choice('scope','local');await choice('outcome','partial');await fill('errors',lang==='en'?1:2);
    const notes=await download('[data-save="observations"]');
    assert.equal(notes.schema,'genesis-control/observations/2');
    assert.equal(notes.rows.length,40);
    assert.equal(new Set(notes.rows.map(r=>r.id+'/'+r.language)).size,40);
    const attempts=notes.rows.filter(r=>r.id==='T20');
    assert.deepEqual(attempts.map(r=>r.language),['en','fr']);
    assert.deepEqual(attempts.map(r=>r.data.errors),['1',lang==='fr'?'2':undefined]);
    assert.ok(notes.rows.every(r=>r.independentReview===null&&r.acceptance===null));
    result.observationRows=notes.rows.length;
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
     await fill('svc-assigned',3);await fill('svc-attempted',2);await fill('svc-eligible',2);await fill('svc-intersection',2);await fill('svc-correct',i);
     await fill('svc-first',300);await fill('svc-repeat',200);
    }
    const costs=await download('[data-save="costs"]');
    assert.deepEqual(costs.methods.map(m=>m.totals.unit),[null,72,36]);
    assert.deepEqual(costs.methods.map(m=>m.totals.perSuccessCents),[null,500,250]);
    await fill('svc-correct',4);await click('[data-save="costs"]');assert.equal(await page.locator('dialog[open]').count(),1);await click('#close');await fill('svc-correct',2);
    assert.deepEqual(costs.methods.map(m=>m.totals.timelyShare),[0,0.5,1]);
    await fill('svc-correct',0);await fill('svc-intersection',0);
    await click('[data-save="costs"]');assert.equal(await page.locator('dialog[open]').count(),1);
    await click('#close');await fill('svc-intersection',2);await fill('svc-correct',2);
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
