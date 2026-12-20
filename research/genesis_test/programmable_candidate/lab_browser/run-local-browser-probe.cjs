'use strict';
const {spawn,execFileSync}=require('node:child_process');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{
 const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'sovereign-browser-proof.'));
 let server,browser;
 try {
  execFileSync(process.execPath,[path.join(__dirname,'make-local-browser-probe.cjs'), process.argv[2],tmp]);
  server=spawn('python3',['-u','-m','http.server','0','--bind','127.0.0.1','--directory',tmp],{stdio:['ignore','pipe','inherit']});
  const port=await new Promise((resolve,reject)=>{server.once('exit',x=>reject(Error('loopback exited '+x)));server.stdout.on('data',bytes=>{ const m=/port (\d+)/.exec(bytes.toString());if(m)resolve(m[1]);});});
  const start='http://127.0.0.1:'+port+'/';
  browser=await chromium.launch({executablePath:process.argv[3],headless:true,args:['--disable-gpu','--disable-dev-shm-usage']});
  const page=await browser.newPage();
  await page.route('**/*',route=>route.request().url().startsWith(start)?route.continue():route.abort());
  await page.goto(start,{waitUntil:'domcontentloaded'});
  const result=await (await page.waitForFunction(()=>window.probeResult,null,{timeout:60000})).jsonValue();
  console.log(JSON.stringify({chromium:browser.version(),result}));
  assert.equal(result.height_zero,0);
  assert.equal(result.unsupported,'refused before replay');
  assert.equal(result.recover.result,'verified');
  assert.equal(result.recover.evidence.count,Number(process.env.SOV_BOUNDED_FIXTURE_HEIGHT||10));
  assert.equal(result.receipt.result,'verified');
  assert.equal(result.receipt.evidence.amount,7);
  assert.equal(result.receipt.evidence.fee,Number(process.env.SOV_BOUNDED_FIXTURE_FEE||2));
  assert.equal(result.receipt.evidence.signed,3);
 }finally{
  if(browser) await browser.close();
  if(server)server.kill('SIGTERM');
  fs.rmSync(tmp,{recursive:true,force:true});
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
