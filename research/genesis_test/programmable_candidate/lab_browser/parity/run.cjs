'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{spawn}=require('node:child_process'),{chromium}=require('playwright');
(async()=>{
 const root=__dirname;
 const child=spawn('python3',['-u','-m','http.server','0','--bind','127.0.0.1','--directory',root],{stdio:['ignore','pipe','ignore']});
 let browser;
 try{
 const port=await new Promise((resolve,reject)=>{child.on('exit',reject);child.stdout.on('data',x=>{const m=/port (\d+)/.exec(String(x));if(m)resolve(m[1]);});});
 const url='http://127.0.0.1:'+port+'/';
 browser=await chromium.launch({executablePath:process.argv[2],headless:true,args:['--disable-gpu','--disable-dev-shm-usage']});
 const page=await browser.newPage();
 const outside=[];
 await page.route('**/*',r=>{if(r.request().url().startsWith(url))return r.continue();outside.push(r.request().url());return r.abort();});
 await page.goto(url);
 const result=await (await page.waitForFunction(()=>window.probe,null,{timeout:60000})).jsonValue();
 console.log(JSON.stringify({browser:browser.version(),result,outside}));
 assert.deepEqual(outside,[]);
 assert.equal(result.error,undefined);
 assert.deepEqual(result.map(r=>[r.height,r.status,r.fuel,r.signatures,r.root_equal]),
    [[1,'committed',0,3,true],[2,'reverted',null,3,true],[3,'committed',62,3,true],[4,'transfer',null,3,true]]);
 } finally {if(browser)await browser.close();child.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});
