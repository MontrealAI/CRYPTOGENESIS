/* Test-only bounded integer/control/linear-memory execution. No production engine or broad Wasmtime equivalence. */
"use strict";
const meterABI={ read:[1,1], write:[2,0], emit:[3,0], owner:[0,1], account:[1,1] };
const meterText=new TextEncoder(), meterDecode=new TextDecoder("utf-8",{fatal:true});
class MeterRefusal extends Error {}
function meterCompileChecked(raw) {
  const src=Uint8Array.from(raw);
  const refuse=()=>{throw new MeterRefusal("outside bounded integer/control/linear-memory experiment");};
  if(src.length>16384||!WebAssembly.validate(src))refuse();
  const leb=n=>{const out=[];do {const b=n&127;n>>>=7;out.push(b|(n?128:0));}while(n);return out;};
  const positive=n=>{const out=leb(n);if(out.at(-1)&64){out[out.length-1]|=128;out.push(0);}return out;};
  const sized=b=>[...leb(b.length),...b], section=(id,b)=>[id,...sized(b)];
  const cursor=(b)=>({b,i:0});
  const one=p=>{if(p.i>=p.b.length)refuse();return p.b[p.i++];};
  const u=p=>{let n=0,m=1;for(let i=0;i<5;i++){const b=one(p);n+=(b&127)*m;if(!(b&128)){if(n>0xffffffff)refuse();return n;}m*=128;}refuse();};
  const take=p=>{const n=u(p);if(n>p.b.length-p.i)refuse();const b=p.b.slice(p.i,p.i+n);p.i+=n;return b;};
  const names=p=>meterDecode.decode(take(p)), s=p=>{for(let count=0;count<10;count++)if(!(one(p)&128))return;refuse();};
  const end=p=>{if(p.i!==p.b.length)refuse();};
  const subs=[0x23,0,0x41,1,0x6b,0x24,0];
  const guard=[0x23,0,0x41,0,0x4c,0x04,0x40,0x41,1,0x24,1,0x00,0x0b];
  // Deliberately narrow subset; for supported opcodes, v51 default costs apply.
  const allowed=new Set([0x01,0x0f,0x1a,0x45,0x46,0x47,0x50,0x51,0x52,0x53,0x55,0x57,0x59,0x6a,0x6b,0x71,0x72,0x7c,0x7d,0x7e,0x83,0x84,0x85]);
  const free=new Set([0x01,0x02,0x03,0x05,0x0b,0x0f,0x1a]);
  let onePage=false;
  const out=[...src.slice(0,8)], types=[], functionTypes=[], imports=new Set(), exported=new Set(), seen=new Set();
  const p=cursor(src);p.i=8;
  while(p.i<src.length){
    const id=one(p), b=take(p), q=cursor(b);
    if(id===0)continue;
    if(seen.has(id)||![1,2,3,5,7,10,11].includes(id))refuse();
    seen.add(id);
    if(id===1){
      const n=u(q);if(n>32)refuse();
      const vals=()=>{const n=u(q), values=[];if(n>5)refuse();for(let i=0;i<n;i++){const v=one(q);if(v!==0x7e&&v!==0x7f)refuse();values.push(v);}return values;};
      const seal=parts=>parts.every(a=>a.every(v=>v===0x7e))?parts.map(a=>a.length).join():null;
      for(let i=0;i<n;i++){if(one(q)!==0x60)refuse();types.push(seal([vals(),vals()]));}
    }else if(id===2){
      const n=u(q);if(n>5)refuse();
      for(let i=0;i<n;i++){
        const ns=names(q), name=names(q), kind=one(q), ty=u(q);
        if(ns!=="sovereign"||kind!==0||!Object.hasOwn(meterABI,name)||imports.has(name)||types[ty]!==meterABI[name].join())refuse();
        imports.add(name); functionTypes.push(ty);
      }
    }else if(id===3){
      const n=u(q);if(n<2||n>32)refuse();
      for(let i=0;i<n;i++){const ty=u(q);if(ty>=types.length)refuse();functionTypes.push(ty);}
    }else if(id===5){
      // Exactly one private, non-shared 64 KiB memory; no growth.
      if(u(q)!==1||u(q)!==1||u(q)!==1||u(q)!==1)refuse();
      onePage=true;
    }else if(id===7){
      const n=u(q);if(n!==2)refuse();const countEnd=q.i;
      for(let i=0;i<n;i++){
        const name=names(q), kind=one(q), fn=u(q);
        if(!["execute","query"].includes(name)||exported.has(name)||kind!==0||fn<imports.size||types[functionTypes[fn]]!=="5,1")refuse();
        exported.add(name);
      }
      end(q);
      out.push(...section(6,[6,
        0x7f,1,0x41,0,0x0b, 0x7f,1,0x41,0,0x0b, 0x7f,1,0x41,0,0x0b,
        0x7f,1,0x41,0,0x0b, 0x7f,1,0x41,0,0x0b, 0x7e,1,0x42,0,0x0b]),
        ...section(7,[...leb(5),...b.slice(countEnd),...sized(meterText.encode("__fuel")),3,0,
        ...sized(meterText.encode("__fuelTrap")),3,1,...sized(meterText.encode("__memoryOp")),3,2]));
      continue;
    }else if(id===10){
      const n=u(q), bodies=leb(n);if(n!==functionTypes.length-imports.size)refuse();
      for(let i=0;i<n;i++){
        const t=cursor(take(q)); const groups=u(t);if(groups>8)refuse();
        let localCount=0;
        for(let j=0;j<groups;j++){localCount+=u(t);if(localCount>32||one(t)!==0x7e)refuse();}
        const body=[...t.b.slice(0,t.i),...subs,...guard];
        const control=[];
        while(t.i<t.b.length){
          const begin=t.i, op=one(t);
          const memoryOp=[0x28,0x29,0x36,0x37].includes(op);
          let memOffset=0;
          if(op===0x0b){
            if(!control.length){end(t);body.push(op);break;}
            control.pop();
          }else if([0x02,0x03,0x04].includes(op)){
            if(one(t)!==0x40||control.length>=32)refuse();
            control.push(op);
          }else if(op===0x05){
            if(control.at(-1)!==0x04)refuse();
            control[control.length-1]=0x05;
          }else if([0x0c,0x0d].includes(op)){
            if(u(t)>control.length)refuse();
          }else if(op===0x10){if(u(t)>=imports.size+i)refuse();}
          else if([0x20,0x21,0x22].includes(op))u(t);
          else if(op===0x41||op===0x42)s(t);
          else if(memoryOp){if(!onePage||u(t)>3||(memOffset=u(t))>65536)refuse();}
          else if(op===0x3f){if(!onePage||u(t)!==0)refuse();}
          else if(!allowed.has(op))refuse();
          if(!free.has(op))body.push(...subs);
          if(memoryOp){
            const isStore=op===0x36||op===0x37, wide=op===0x29||op===0x37, scratch=wide?5:4;
            const ceiling=65536-memOffset-(wide?8:4);
            if(isStore)body.push(0x24,scratch);
            body.push(0x24,3);
            if(ceiling<0)body.push(0x41,1);
            else body.push(0x23,3,0x41,...positive(ceiling),0x4b);
            // Do not depend on V8's hardware trap delivery under a constrained host.
            body.push(0x04,0x40,0x41,1,0x24,2,0x00,0x0b,0x23,3);
            if(isStore)body.push(0x23,scratch);
          }
          body.push(...t.b.slice(begin,t.i));
          if(op===0x03)body.push(...guard);
        }
        bodies.push(...sized(body));
      }
      end(q);out.push(...section(10,bodies));continue;
    }else if(id===11){
      const n=u(q);if(!onePage||n>16)refuse();
      // Admit only legacy active segment offset i32.const nonnegative constant.
      const offset=q=>{
        let n=0, m=1;
        for(let i=0;i<5;i++){
          const v=one(q);n+=(v&127)*m;
          if(!(v&128)){if((v&64)||n>65536)refuse();return n;}
          m*=128;
        }
        refuse();
      };
      for(let i=0;i<n;i++){
        if(u(q)!==0||one(q)!==0x41)refuse();
        const start=offset(q);
        if(one(q)!==0x0b||start+take(q).length>65536)refuse();
      }
    }
    end(q);out.push(...section(id,b));
  }
  if(exported.size!==2||!seen.has(10))refuse();
  return new WebAssembly.Module(Uint8Array.from(out));
}
// Pyodide 0.27.7 may not propagate an exception thrown by a Worker JS
// callable correctly. Carry only declared grammar refusals as tagged data.
function meterCompile(raw) {
  try { return {module:meterCompileChecked(raw)}; }
  catch (error) {
    if (error instanceof MeterRefusal) return {refusal:error.message};
    throw error;
  }
}
function meterImports(compiled){return WebAssembly.Module.imports(compiled).map(x=>x.name);}
function meterInstantiate(compiled,hosts) {
  const imports=Object.fromEntries(meterImports(compiled).map(name=>[name,(...args)=>{
    const result=hosts[name](...args);
    return meterABI[name][1]===1?BigInt(result):undefined;
  }]));
  return new WebAssembly.Instance(compiled,{sovereign:imports});
}
function meterRun(instance,entry,a,b,c,d,e){
  try {
    return {burned:false,value:instance.exports[entry](...([a,b,c,d,e].map(BigInt))).toString()};
  } catch(error) {
    if(error instanceof WebAssembly.RuntimeError){
      if(instance.exports.__fuelTrap.value===1)return {trap:"fuel"};
      if(instance.exports.__memoryOp.value===1)return {trap:"linear memory access"};
    }
    throw error;
  }
}
Object.assign(globalThis,{meterCompile,meterImports,meterInstantiate,meterRun});
