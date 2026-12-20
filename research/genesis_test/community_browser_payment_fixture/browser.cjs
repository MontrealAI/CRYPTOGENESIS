'use strict';
const {readFileSync}=require('node:fs'), {join,resolve}=require('node:path'),{createHash}=require('node:crypto');
const assert=require('node:assert/strict'),{chromium}=require('playwright');
const [chrome,source,stock]=process.argv.slice(2);
const evidence=JSON.parse(readFileSync(join(__dirname,'test-evidence.json'),'utf8'));
const app='https://app.invalid',origins=['https://one.invalid','https://two.invalid'];
const profile={pins:evidence.pins,origins,submission:'founder-test-1',mode:'certified-history',room:'1'.repeat(64)};
const base=readFileSync(join(source,'community/verify.js'),'utf8');
assert.equal(createHash('sha256').update(base).digest('hex'),'cbe7f9f46f4f5d1060e971c5b3e07770a73a2bc58754cd63344af3032d59e7f3');
const js=base.replace('const PROFILE = null','const PROFILE = '+JSON.stringify(profile));
const sri=createHash('sha384').update(js).digest('base64');
const pages=['index.html','fr.html'].map(n=>readFileSync(join(source,'community',n),'utf8').replace("connect-src 'self';","connect-src 'self' "+origins.join(' ')+";").replace(/integrity="sha384-[^"]+"/,'integrity="sha384-'+sri+'"'));
const responseHeaders={'access-control-allow-origin':app,'access-control-allow-methods':'GET, POST, OPTIONS','access-control-allow-headers':'content-type'};
async function scenario(browser,lang,present){
 const context=await browser.newContext();const outside=[],posts=[];let atTip=false;
 try{
 await context.route('**/*',async route=>{
   const req=route.request(),url=new URL(req.url()),path=url.pathname;
   if(url.origin===app){
     if(path==='/index.html'||path==='/fr.html')return route.fulfill({status:200,contentType:'text/html',body:pages[path==='/fr.html'?1:0]});
     if(path==='/verify.js')return route.fulfill({status:200,contentType:'text/javascript',body:js});
     if(path.startsWith('/runtime/')){
       const name=path.slice('/runtime/'.length);
       assert(/^[\w./-]+$/.test(name)&&!name.includes('..'));
       const body=readFileSync(join(stock,'candidate/web',name));
       return route.fulfill({status:200,body});
     }
   } else if(origins.includes(url.origin)){
     if(req.method()==='OPTIONS')return route.fulfill({status:204,headers:responseHeaders});
     if(path.startsWith('/feed/'))return route.fulfill({status:200,headers:responseHeaders,body:JSON.stringify(evidence.feeds[atTip?1:0])});
     if(path.startsWith('/ipfs/')){const v=evidence.objects[path.slice('/ipfs/'.length)];
       return route.fulfill({status:v?200:404,headers:responseHeaders,body:v??''});}
     if(path==='/v1/transactions'&&req.method()==='POST'){
       posts.push(req.postData());assert.equal(posts[0],evidence.wire);
       atTip=true;
       return route.fulfill({status:503,headers:responseHeaders,body:'fixture intentionally denies gateway verdict'});
     }
   }
   outside.push(req.url());return route.abort();
 });
 const page=await context.newPage();
 await page.goto(app+'/'+(lang==='fr'?'fr.html':'index.html'));
 await page.locator('#watch').click({timeout:10000});
 await page.waitForFunction(()=>document.getElementById('height').textContent==='1',null,{timeout:30000});
 await page.locator('#signed').setInputFiles({name:'payment.json',mimeType:'application/json',buffer:Buffer.from(evidence.wire)});
 await page.waitForFunction(()=>!document.getElementById('send').hidden,null,{timeout:10000});
 if(present)atTip=true;
 await page.locator('#send').click({timeout:10000});
 const marker=lang==='fr'?'Finalité vérifiée sur cet appareil au bloc 2':'Finalized on this device at block 2';
 await page.waitForFunction(s=>document.getElementById('transferStatus').textContent===s,marker,{timeout:90000});
 const receipt=await page.locator('#result').textContent(), balances=await page.locator('#balances').textContent();
 assert(receipt.includes('7 TEST')&&receipt.includes('9 TEST')&&receipt.includes('alice → bob'),receipt);
 assert(balances.includes('84 TEST')&&balances.includes('107 TEST'),balances);
 assert.equal(await page.locator('#tx').inputValue(),evidence.id);
 assert.equal(posts.length,present?0:1);assert.deepEqual(outside,[]);
 console.log(JSON.stringify({lang,scenario:present?'already-certified/no-POST':'one-POST/gateway-503/native-finality',posts:posts.length,receipt,balances,outside}));
 } finally{await context.close();}
}
(async()=>{
 const b=await chromium.launch({executablePath:chrome,headless:true,args:['--disable-gpu','--disable-dev-shm-usage']});
 try{console.log(b.version());await scenario(b,'en',false);await scenario(b,'fr',true);}
 finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
