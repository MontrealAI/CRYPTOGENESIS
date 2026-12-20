const fs=require('fs'),p=require('path'),assert=require('node:assert/strict'),{createHash}=require('crypto');
const hash=b=>createHash('sha256').update(b).digest('hex');
const modules=[
'0e413cfe590897f63df4969aeb977cd5fbcd9b2e70614566486caf577d3a47dd',
'4b646e675f83e44c2da24218f5090758b7bcaadef5c7e2a1f87521579c1c2bc2'];
globalThis.bCompile=(raw)=>{
 const v=Buffer.from(raw); if(!modules.includes(hash(v)))throw Error('unsupported reference module');
 const original=new WebAssembly.Module(v);
 const leb=n=>{const b=[]; do{const u=n&127;n>>>=7;b.push(u|(n?128:0));}while(n);return b;};
 const sized=b=>[...leb(b.length),...b]; const sect=(i,b)=>[i,...sized(b)];
 const pull=(b,q)=>{let x=0,n=0,d;do{d=b[q.i++];if(d===undefined||n>28)throw Error('uLEB');x|=(d&127)<<n;n+=7;}while(d&128);return x;};
 const take=(b,q)=>{const n=pull(b,q);if(n<0||q.i+n>b.length)throw Error('bad section'); const v=b.slice(q.i,q.i+n);q.i+=n;return v;};
 const q={i:8}, out=[...v.slice(0,8)], stats={};
 // Mutable i32 fuel starts at zero, set by the caller before first invocation. Neither input has a start or global section.
 const sub=[0x23,0,0x41,1,0x6b,0x24,0];
 const guard=[0x23,0,0x41,0,0x4c,0x04,0x40,0x00,0x0b];
 while(q.i<v.length){const id=v[q.i++],section=take(v,q);let s={i:0};
   if(id===0) continue;
   if(![1,2,3,7,10].includes(id))throw Error('unsupported section '+id);
   if(id===7){out.push(...sect(6,[1,0x7f,1,0x41,0,0x0b]));const n=pull(section,s);out.push(...sect(7,[...leb(n+1),...section.slice(s.i),...sized(Buffer.from('__fuel')),3,0]));continue;}
   if(id===10){const n=pull(section,s), dest=leb(n);for(let j=0;j<n;j++){
     const body=take(section,s), z={i:0}, locals=pull(body,z);
     for(let k=0;k<locals;k++){pull(body,z);if(body[z.i++]!==0x7e)throw Error('locals');}
     const b=[...body.slice(0,z.i),...guard,...sub]; // No call can start with empty budget.
     while(z.i<body.length){const a=z.i, c=body[z.i++]; stats[c]=(stats[c]??0)+1;
       if(c===0x04){if(body[z.i++]!==0x40)throw Error('block result');}
       else if([0x10,0x20,0x21,0x22].includes(c))pull(body,z);
       else if(c===0x42){let shift=0;while((body[z.i++]&128)!==0){shift+=7;if(z.i>=body.length||shift>63)throw Error('sLEB');}}
       else if(![0x05,0x0b,0x0f,0x45,0x46,0x47,0x50,0x51,0x52,0x53,0x55,0x57,0x59,0x6a,0x6b,0x71,0x72,0x7c,0x7d,0x7e].includes(c))throw Error('opcode '+c.toString(16));
       if(![0x05,0x0b,0x0f].includes(c))b.push(...sub);
       b.push(...body.slice(a,z.i));
     }
     dest.push(...sized(b));}out.push(...sect(10,dest));continue;}
   out.push(...sect(id,section));
 }
 return new WebAssembly.Module(Uint8Array.from(out));
};
globalThis.bInstantiate=(compiled,hosts)=>new WebAssembly.Instance(compiled,{sovereign:{read:(...xs)=>BigInt(hosts.read(...xs)),write:(...xs)=>{hosts.write(...xs);},emit:(...xs)=>{hosts.emit(...xs);},owner:(...xs)=>BigInt(hosts.owner(...xs)),account:(...xs)=>BigInt(hosts.account(...xs))}});
globalThis.bInvoke=(instance,entry,a,b,c,d,e)=>instance.exports[entry](...([a,b,c,d,e].map(BigInt)));

let harness=fs.readFileSync(p.join(__dirname,'exact-mixed-worker-replay.cjs'),'utf8');
harness=harness.replace("path.join(__dirname,'stage')","path.resolve(process.env.SOV_BOUNDED_BROWSER_STAGE || path.join(__dirname,'stage'))").replace('process.argv[2]','process.argv[2]').replace("py.runPython(port.toString());py.runPython(field.toString());",`py.runPython(${JSON.stringify("\nfrom types import SimpleNamespace,ModuleType\nimport sys\nfrom js import bCompile,bInstantiate,bInvoke\nfrom pyodide.ffi import create_proxy,to_js\nfrom js import Object\nclass UnsupportedBrowserModule(RuntimeError): pass\nclass WTrap(Exception): pass\nclass FuncType:\n def __init__(self,params,results):self.params=params;self.results=results\nclass Config:\n def ptr(self):return None\nclass Store:\n def __init__(self,engine):self.instance=None\n def set_limits(self,**kw):pass # finite exact-module no memory/table/start\n def set_fuel(self,value):\n  if self.instance:getattr(self.instance.exports,'__fuel').value=value\n  else:self._fuel=value\n def get_fuel(self):return int(getattr(self.instance.exports,'__fuel').value)\nclass Module:\n def __init__(self,engine,code):\n  try:self.compiled=bCompile(to_js(bytes(code)))\n  except Exception as exc:raise UnsupportedBrowserModule(str(exc)) from exc\n  sig={'read':(1,1),'write':(2,0),'emit':(3,0),'owner':(0,1),'account':(1,1)}\n  f=lambda p,r:FuncType(['i64']*p,['i64']*r)\n  self.imports=[SimpleNamespace(module='sovereign',name=n,type=f(*s)) for n,s in sig.items()] if len(code)==995 else []\n  self.exports=[SimpleNamespace(name=k,type=f(5,1)) for k in ('execute','query')]\nclass Linker:\n def __init__(self,engine):self.host={}\n def define_func(self,module,name,typ,fn):self.host[name]=fn\n def instantiate(self,store,mod):\n  # Real browser WebAssembly callbacks invoke original Executor host implementation.\n  proxies={k:create_proxy(lambda *args,fn=fn:fn(*map(int,args))) for k,fn in self.host.items()}\n  try:\n   instance=bInstantiate(mod.compiled,to_js(proxies,dict_converter=Object.fromEntries))\n  except Exception:\n   for h in proxies.values():h.destroy()\n   raise\n  store.instance=instance\n  store.set_fuel(store._fuel)\n  class I:\n   def exports(_,store):\n    def invoke(entry):\n     def wrapper(store,*args):\n      try:return int(bInvoke(instance,entry,*map(str,args)))\n      finally:\n       for h in proxies.values():h.destroy()\n     return wrapper\n    return {k:invoke(k) for k in ('query','execute')}\n  return I()\n# Unit-only API injection: native Executor code is unchanged, so host state, applied receipts\n# and consensus checks remain actual; the alternative engine is clearly not Wasmtime.\n# No package metadata is changed and the entry point is never run in a release.\nw=ModuleType('wasmtime')\nfor n in ['Config','FuncType','Store','Linker','Module']:setattr(w,n,globals()[n])\nw.Engine=lambda c:None\nw.ValType=SimpleNamespace(i64=lambda:'i64')\nw.Trap=WTrap\nw.WasmtimeError=type('WasmtimeError',(Exception,),{})\nw._ffi=SimpleNamespace(wasmtime_config_cranelift_nan_canonicalization_set=lambda *args:None)\nsys.modules['wasmtime']=w\nfrom sovereign_compute import runtime as original_runtime\n# Explicit alternate factory in this local test. Never forge Wasmtime package metadata.\ndef local_fixture_engine(native=False,isolated=False,fixed_memory=False):\n if not native or isolated or fixed_memory:\n  raise UnsupportedBrowserModule('this test covers only basic native Compute v1')\n return object()\noriginal_runtime._engine=local_fixture_engine\n")});py.runPython(port.toString().replaceAll('["fees"]','[current.genesis["native_fees"]["collector"]]'));py.runPython(field.toString());`).replace("out={}","out={}\nfrom base64 import b64decode,b64encode\nfrom sovereign_compute.native import engine\nm=bytearray(b64decode(f['seals'][0]['native_block']['body']['transactions'][0]['body']['payload']['input']['module']))\nassert m[-3]==66 and m[-2]==1\nm[-2]=2\ntry:\n engine()._code(b64encode(bytes(m)).decode())\nexcept UnsupportedBrowserModule:\n out['unsupported']='refused before replay'\nelse:\n raise AssertionError('unsupported valid module accepted')\ntry:\n startup=StandardNativeLedger(f['genesis'],c)\n out['height_zero']=startup.height\nexcept Exception as e:\n out['height_zero']=str(e)").replace("value=call()","value=call()").replace("scope='untouched release engine'","scope='experimental bounded meter', evidence=(dict(count=len(value), last=value[-1]['receipt']['block_hash']) if isinstance(value,list) else value)").replace("console.log('Attested browser engine on Node host, authentic mixed-history archive, no browser/Safari credit:');","console.log('Experimental meter on Pyodide/Node, bounded to two modules:');").split(" const r=JSON.parse(result);")[0]+" const r=JSON.parse(result); assert.equal(r.height_zero,0); assert.equal(r.unsupported,'refused before replay'); assert.equal(r.recover.result,'verified'); assert.equal(r.receipt.result,'verified'); })().catch(e=>{console.error(e);process.exitCode=1;});";
eval(harness);
