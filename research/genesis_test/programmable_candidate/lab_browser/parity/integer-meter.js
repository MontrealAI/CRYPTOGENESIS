/* Test-only bounded integer-control execution. No production engine or broad Wasmtime equivalence. */
"use strict";
const meterABI={ read:[1,1], write:[2,0], emit:[3,0], owner:[0,1], account:[1,1] };
const meterText=new TextEncoder(), meterDecode=new TextDecoder("utf-8",{fatal:true});
function meterCompile(raw) {
  const src=Uint8Array.from(raw);
  const refuse=()=>{throw Error("outside bounded integer-control experiment");};
  if(src.length>16384||!WebAssembly.validate(src))refuse();
  const leb=n=>{const out=[];do {const b=n&127;n>>>=7;out.push(b|(n?128:0));}while(n);return out;};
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
  const out=[...src.slice(0,8)], types=[], functionTypes=[], imports=new Set(), exported=new Set(), seen=new Set();
  const p=cursor(src);p.i=8;
  while(p.i<src.length){
    const id=one(p), b=take(p), q=cursor(b);
    if(id===0)continue;
    if(seen.has(id)||![1,2,3,7,10].includes(id))refuse();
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
    }else if(id===7){
      const n=u(q);if(n!==2)refuse();const countEnd=q.i;
      for(let i=0;i<n;i++){
        const name=names(q), kind=one(q), fn=u(q);
        if(!["execute","query"].includes(name)||exported.has(name)||kind!==0||fn<imports.size||types[functionTypes[fn]]!=="5,1")refuse();
        exported.add(name);
      }
      end(q);
      out.push(...section(6,[2,0x7f,1,0x41,0,0x0b,0x7f,1,0x41,0,0x0b]),...section(7,[...leb(4),...b.slice(countEnd),...sized(meterText.encode("__fuel")),3,0,...sized(meterText.encode("__fuelTrap")),3,1]));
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
          else if(op===0x42)s(t);
          else if(!allowed.has(op))refuse();
          if(!free.has(op))body.push(...subs);
          body.push(...t.b.slice(begin,t.i));
          if(op===0x03)body.push(...guard);
        }
        bodies.push(...sized(body));
      }
      end(q);out.push(...section(10,bodies));continue;
    }
    end(q);out.push(...section(id,b));
  }
  if(exported.size!==2||!seen.has(10))refuse();
  return new WebAssembly.Module(Uint8Array.from(out));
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
    if(error instanceof WebAssembly.RuntimeError&&instance.exports.__fuelTrap.value===1)
      return {burned:true};
    throw error;
  }
}
Object.assign(globalThis,{meterCompile,meterImports,meterInstantiate,meterRun});
