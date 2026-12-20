"use strict";
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm'), assert=require('node:assert/strict'), {createHash}=require('node:crypto');
const d=__dirname, output=process.argv[3],fixture=fs.readFileSync(process.argv[2]);
const sha=b=>createHash('sha256').update(b).digest('hex');
const fixturePin=process.env.SOV_BOUNDED_FIXTURE_SHA256||'1aa1baed64d2eb7aec835db75a67e8246c9e3d1703252140489a70b02c5c615b';
assert.match(fixturePin,/^[0-9a-f]{64}$/);
assert.equal(sha(fixture),fixturePin);
const heights=Number(process.env.SOV_BOUNDED_FIXTURE_HEIGHT||10);
assert([10,11].includes(heights));
const sample=JSON.parse(fixture);
assert.equal(sample.seals.length,heights);
assert.equal(sample.compute_ids.length,9);
const source=fs.readFileSync(path.join(d,'bounded-browser-wasm-experiment.cjs'),'utf8');
let generated;
vm.runInNewContext(source,{require,__dirname:d,eval:x=>generated=x});
const injection=/py\.runPython\(("(?:[^"\\]|\\.)*")\);py\.runPython\(port\./.exec(generated);
const check=/const result=py\.runPython\(`([\s\S]*?)`\);/.exec(generated);
assert(injection&&check);
const pinned=[...new Set(JSON.parse(fixture).seals.flatMap(s=>s.native_block.body.transactions).flatMap(t=> t.body.kind==='compute'&&t.body.payload.action==='deploy'?[t.body.payload.input.module]:[]))];
assert.deepEqual(pinned.map(b=>sha(Buffer.from(b,'base64'))).sort(),['0e413cfe590897f63df4969aeb977cd5fbcd9b2e70614566486caf577d3a47dd','4b646e675f83e44c2da24218f5090758b7bcaadef5c7e2a1f87521579c1c2bc2']);
const meter=source.slice(source.indexOf('globalThis.bCompile='),source.indexOf('let harness='))
.replace("const v=Buffer.from(raw); if(!modules.includes(hash(v)))","const v=Uint8Array.from(raw); if(!allowed.includes(btoa(String.fromCharCode(...v))))")
.replace("Buffer.from('__fuel')","new TextEncoder().encode('__fuel')");
const replayCheck=check[1].replaceAll('== 10','== '+heights).replace('height=10,','height='+heights+',');
const script=`// Local Chromium metering experiment only, not an operational engine.
importScripts("stage/py/pyodide.js","stage/pq.js");
const allowed=${JSON.stringify(pinned)};
${meter}
const expected={fixture:${JSON.stringify(fixturePin)},core:'4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380',port:'d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658',field:'7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19'};
async function read(file,kind) {
 const response=await fetch(file);if(!response.ok)throw Error(file+' '+response.status);
 const bytes=await response.arrayBuffer(),h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
 if(h!==expected[kind])throw Error(file+' digest mismatch');return bytes;
}
(async()=>{
 const py=await loadPyodide({indexURL:'stage/py/'});
 await py.loadPackage(['sqlite3','hashlib','ssl','lzma']);
 const get=k=>k==='core'?'stage/core.zip':k==='fixture'?'fixture.json':'stage/'+k+'.py';
 const parts=Object.fromEntries(await Promise.all(Object.keys(expected).map(async k=>[k,await read(get(k),k)])));
 const decoded=b=>new TextDecoder().decode(b);
 py.unpackArchive(new Uint8Array(parts.core),'zip');
 py.runPython(${injection[1]});
 py.runPython(decoded(parts.port).replaceAll('["fees"]','[current.genesis["native_fees"]["collector"]]'));
 py.runPython(decoded(parts.field));
 py.globals.set('fixture',decoded(parts.fixture));
 const r=JSON.parse(py.runPython(${JSON.stringify(replayCheck)}));
 postMessage(r);
})().catch(e=>postMessage({error:String(e)}));
`;
fs.mkdirSync(output,{recursive:true});
fs.writeFileSync(path.join(output,'probe.js'),script);
fs.writeFileSync(path.join(output,'index.html'),'<!doctype html><meta charset="utf-8"><title>Local bounded replay</title><pre>Running…</pre><script src="page.js"></script>');
fs.writeFileSync(path.join(output,'page.js'), `const worker = new Worker('probe.js');
worker.onmessage = ({data}) => { window.probeResult=data; document.querySelector('pre').textContent=JSON.stringify(data,null,2); worker.terminate(); };
worker.onerror = (event) => { window.probeResult={error:event.message}; worker.terminate(); };`);
fs.copyFileSync(process.argv[2],path.join(output,'fixture.json'));
fs.symlinkSync(path.resolve(process.env.SOV_BOUNDED_BROWSER_STAGE || path.join(d,'stage')),path.join(output,'stage'));
