'use strict';
// Optional DOM test using jsdom 27.4.0, network resources disabled.
const {JSDOM,VirtualConsole}=require('jsdom'), fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const errors=[],vc=new VirtualConsole();
vc.on('jsdomError',e=>errors.push(e.message));
const dom=new JSDOM(fs.readFileSync(path.join(__dirname,'Tokenogenesis-Omega.html'),'utf8'),{runScripts:'dangerously',virtualConsole:vc});
const w=dom.window,d=w.document,el=id=>d.getElementById(id);
let steps=0;
function check(){
 if(errors.length)throw Error(errors.join(' / '));
 assert(el('panel').textContent.length>60);
 assert(!/undefined|NaN|Infinity/.test(el('panel').textContent));
 steps++;
}
function choose(id,x){
 const n=el(id); n.value=String(x); n.dispatchEvent(new w.Event('input')); check();
}
for(let l=0;l<2;l++){
 for(let i=0;i<7;i++){
  el('nav').children[i].click();check();
  if(i===1)for(let j=0;j<10;j++){choose('sample',j);choose('point',619);choose('point',3)}
  if(i===2)for(let j=0;j<16;j++){choose('rev',j);choose('help',18-j);choose('ok',j%2)}
  if(i===3)for(let p of [1,5,10,15,20,30]){
    choose('pct',p);
    for(let v of [1,365,10000,1000000]){choose('h',v);choose('shared',0);choose('shared',1)}
    for(let n of [...el('n').options])choose('n',n.value);
  }
  if(i===4)for(let s of ['fast','slow','stalled','adverse']){
   choose('scenario',s);
   for(let p of ['screen','hindsight','static','expand']){choose('policy',p);for(let k=0;k<8;k++)choose('year',k)}
  }
  if(i===6){
    assert(el('out').textContent.includes('426'));
    for(let r of [2,14,144])for(let h of [0,13,39,144])for(let m of ['self','advance','cosign']){choose('opsR',r);choose('opsH',h);choose('opsMode',m)}
  }
  if(i===5){
    assert.equal(d.querySelectorAll('details').length,32);
    for(let k of ['PASS','FAIL','HOLD','NOT RUN','ALL'])choose('status',k);
    choose('search','J03');assert.equal(d.querySelectorAll('details').length,1);
  }
 }
 el('language').click();
}
console.log(JSON.stringify({steps,errors:errors.length,status:'PASS'}));
