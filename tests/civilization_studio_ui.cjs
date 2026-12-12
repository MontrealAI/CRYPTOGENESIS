// Minimal DOM harness for Studio. This executes the actual client over loopback.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {join} = require('node:path');
const http = require('node:http');
const [base, token] = JSON.parse(fs.readFileSync(0, 'utf8'));
const nodes = {};
function element(tag){
  return {tag,children:[],append(e){this.children.push(e)},replaceChildren(){this.children=[]},
          setAttribute(k,v){this[k]=v}};
}
function request(path, options={}){
  return new Promise((resolve, reject)=>{
    const body=options.body || '';
    const headers={...options.headers,Origin:base,'Content-Length':Buffer.byteLength(body)};
    const req=http.request(base+path,{method:options.method||'GET',headers},res=>{
      let text='';
      res.on('data',chunk=>text+=chunk.toString());
      res.on('end',()=>resolve({ok:res.statusCode===200,json:()=>JSON.parse(text),text}));
    });
    req.on('error',reject);
    req.end(body);
  });
}
const page = {
    documentElement:{},getElementById(id){return nodes[id] ||= element('div')},
    createElement:element,querySelectorAll(){return []}
};
const context = {document:page,history:{replaceState(){}},sessionStorage:{
  setItem(k,v){this[k]=v},getItem(k){return this[k]}},location:{hash:'#'+token},
  navigator:{language:'en'},crypto:require('node:crypto').webcrypto,fetch:request};
async function click(label) {
  const found=[...nodes.nav.children,...nodes.panel.children].find(n=>n.textContent===label);
  assert.ok(found, label+' unavailable. '+nodes.notice.textContent);
  await found.onclick();
}
async function check(){
  const script=(await request('/studio.js')).text;
  await vm.runInNewContext(script,context);
  await nodes.lang.onclick();
  assert.equal(nodes.heading.textContent,'Studio souverain');
  await nodes.lang.onclick();
  await click('Run two linked missions');
  assert.match(nodes.summary.textContent,/280 TEST[\s\S]*35 TEST/);
  await click('Compare methods');
  assert.match(nodes.summary.textContent,/720 TEST/);
  await click('Review complete order');
  await click('Record TEST mission');
  assert.match(nodes.summary.textContent,/280 TEST/);
  await click('Check acceptance');
  assert.equal(nodes.summary.textContent,'Ready for review');
  await click('Discovery');
  await click('Save and rank');
  assert.match(nodes.summary.textContent,/experiment.*duplicate-rate/);
  await click('Load last revision');
  assert.match(nodes.summary.textContent,/Revision 1/);
  await click('Pioneers');
  await click('Enroll fixture');
  await click('Resume membership');
  assert.match(nodes.summary.textContent,/eligible/);
  await click('Enable TEST campaign');
  assert.match(nodes.notice.textContent,/TEST rehearsal/);
  await click('Genesis');
  await click('Rehearse · Arrival');
  assert.match(nodes.summary.textContent,/rehearsed/);
  await click('Experiments');
  await click('Autogenesis · Canary');
  assert.match(nodes.data.textContent,/rolled-back/);
  await click('100T · Model and comparison');
  assert.equal(nodes.notice.textContent,'');
  const source=fs.readFileSync(join(__dirname,'../qualification/genesis_web/control.js'),'utf8');
  const stage=vm.runInNewContext(source.slice(source.indexOf('const acts ='),source.indexOf('function render()'))+'\nceremonyStage');
  assert.equal(stage({milestone:'ready',step:'constitution_adoption'}),6);
  assert.equal(stage({milestone:'ready',step:'founder_activation'}),7);
  assert.equal(stage({milestone:'commissioned'}),null);
  assert.equal(stage({milestone:'commissioned',observation:{}}),10);
  assert.equal(stage({milestone:'commissioned',observation:{}},'held'),null);
}
check().catch(error=>{console.error(error);process.exitCode=1});
