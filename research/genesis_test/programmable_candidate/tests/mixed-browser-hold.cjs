const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict'), {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
(async()=>{
 const input=fs.readFileSync(process.argv[2]);
 assert.equal(sha(input), '1aa1baed64d2eb7aec835db75a67e8246c9e3d1703252140489a70b02c5c615b');
 const dir=path.resolve(process.argv[3]), indexURL=path.join(dir,'py')+'/';
 const {loadPyodide}=require(path.join(indexURL,'pyodide.js'));
 require(path.join(dir,'pq.js'));
 const py=await loadPyodide({indexURL});
 await py.loadPackage(['sqlite3','hashlib','ssl','lzma']);
 const core=fs.readFileSync(path.join(dir,'core.zip'));
 assert.equal(sha(core),'4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380');
 py.unpackArchive(new Uint8Array(core),'zip');
 const port=fs.readFileSync(path.join(dir,'port.py')),field=fs.readFileSync(path.join(dir,'field.py'));
 assert.equal(sha(port),'d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658');
 assert.equal(sha(field),'7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19');
 py.runPython(port.toString());py.runPython(field.toString());
 py.globals.set('fixture',input.toString());
 const result=py.runPython(`
f=json.loads(fixture)
assert len(f['seals']) == len(f['checkpoints']) == len(f['receipts']) == 10
assert len(f['compute_ids']) == 9
assert f['seals'][-1]['native_block']['body']['transactions'][0]['body']['kind']=='transfer'
assert transaction_id(f['seals'][-1]['native_block']['body']['transactions'][0])==f['payment_id']
profile={k:f[k] for k in ('genesis','chain','policy','pin')}
parts=dict(profile=json.dumps(profile), **{k:[json.dumps(item,separators=(',',':')) for item in f[k]] for k in ('seals','checkpoints','receipts')})
p1=dict(chain=f['chain'],pin=f['pin'],height=1,head=digest(f['checkpoints'][0]),tip=f['checkpoints'][0]['statement']['block_id'])
p10=dict(chain=f['chain'],pin=f['pin'],height=10,head=digest(f['checkpoints'][-1]),tip=f['checkpoints'][-1]['statement']['block_id'])
out={}
for name,call in (('recover',lambda:Reader(decode_parts(parts),p10).rows),
                  ('receipt',lambda:payment_receipt(parts,p1,f['payment_id']))):
 try:
  value=call()
 except Exception as e:
  out[name]=dict(result='Unverified',exception=type(e).__name__,note=str(e))
 else:
  out[name]=dict(result='verified',scope='untouched release engine')
json.dumps(out)
 `);
 console.log('Attested browser engine on Node host, authentic mixed-history archive, no browser/Safari credit:');
 console.log(result);
 const r=JSON.parse(result);
 assert.equal(r.recover.result,'Unverified');
 assert.equal(r.receipt.result,'Unverified');
 assert.match(r.recover.note,/wasmtime/i);
 assert.match(r.receipt.note,/wasmtime/i);
 console.log('PASS known HOLD equivalent to browser worker Unverified, not a payment pass.');
})().catch(e=>{console.error(String(e));process.exitCode=1;});
