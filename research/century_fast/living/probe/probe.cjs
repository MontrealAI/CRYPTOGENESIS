// Independent bounded numerical probe. No dependencies. Run with Node 24.
function probe(timing){
  'use strict'
  const f=Math.fround, sq=x=>f(x*x), t=x=>f(Math.tanh(x)), s=x=>f(Math.sqrt(x)), abs=Math.abs
  const check=(ok)=>{if(!ok)throw Error('probe check failed')}
  function ref(x){
    let lo=0,hi=x+1
    check(hi*Math.tanh(hi)>x)
    for(let k=0;k<75;k++){
      const y=(lo+hi)*.5
      if(y*Math.tanh(y)<x)lo=y
      else hi=y
    }
    const y=(lo+hi)*.5
    check(abs(y*Math.tanh(y)/x-1)<3e-15)
    return y
  }
  function equation7(x){
    const z=s(x),b=f(f(z+f(x*f(z+f(.07753391))))+f(1.7774181))
    return f(x+f(f(f(3.187601)*z)/f(f(sq(sq(x))*x)+sq(b))))
  }
  const a=[.66667,.35550,.16084,.06320,.02174,.00654,.00171,.00039,.00011].map(f)
  function hunt9(x){
    let p=a[8]
    for(let i=7;i>=0;i--)p=f(a[i]+f(x*p))
    return s(f(sq(x)+f(x/f(1+f(x*p)))))
  }
  function step(x,y){
    const u=t(y)
    return f(y-f(f(f(y*u)-x)/f(u+f(y*f(1-sq(u))))))
  }
  function newton40(x){
    let y=Math.max(x,s(x))
    for(let i=0;i<40;i++)y=step(x,y)
    return y
  }
  function adaptive(x){
    let y=Math.max(x,s(x))
    for(let i=0;i<10;i++){
      const yn=step(x,y)
      if(abs(yn-y)<=2**-23*y)return yn
      y=yn
    }
    return y
  }
  // Cubic Hermite interpolation of y/sqrt(x), using y'(x) from implicit differentiation.
  // y/sqrt(x) -> 1 at zero, derivative 1/6. Use y=x for x>=9.
  function build(n){
    const p=new Float32Array(n*4),w=9/n
    let v=1,d=w/6
    for(let i=0;i<n;i++){
      const x=(i+1)*w,y=ref(x),u=Math.tanh(y),h=y/Math.sqrt(x)
      const l=w*(1/Math.sqrt(x)/(u+y*(1-u*u))-h/(2*x))
      p.set([v,d,3*(h-v)-2*d-l,2*(v-h)+d+l],4*i)
      v=h;d=l
    }
    return reader(p,n)
  }
  function reader(p,n){
    const fn=function(x){
      if(x>=9)return x
      const z=f(x*f(n/9)),i=Math.min(n-1,Math.trunc(z)),r=f(z-i)
      let y=p[4*i+3]
      for(let j=2;j>=0;j--)y=f(f(y*r)+p[4*i+j])
      return f(s(x)*y)
    }
    fn.coeffs=p
    return fn
  }
  const range=(n,fn)=>Array.from({length:n},(_,i)=>{const x=f(fn(i));return [x,ref(x)]})
  const gates=[.01,.0001,.000001]
  function score(fn,points){
    let max=-1,ss=0,worst,passed=[0,0,0]
    for(const [x,r] of points){
      const y=fn(x),e=abs(y/r-1)
      check(y>0 && Number.isFinite(y))
      if(e>max){max=e;worst=[x,r,y]}
      ss+=e*e
      for(let i=0;i<3;i++)if(e<=gates[i])passed[i]++
    }
    return {n:points.length,passed,max,rmse:Math.sqrt(ss/points.length),worst}
  }
  function search(){
    const train=range(8192,i=>(i+.5)*9/8192)
    let cubic,cells
    const development=[]
    for(const n of [8,16,32,64,128,256]){
      const fn=build(n),{max}=score(fn,train)
      development.push({n,max})
      if(max<=1e-6){cubic=fn;cells=n;break}
    }
    check(cells>0)
    return {train,cubic,cells,development}
  }
  const {train,cubic,cells,development}=search()
  const methods={equation7,hunt9,
    FentonMcKee:x=>f(x/f(t(f(x**.75))**f(2/3))),
    Guo:x=>f(x*f((-f(Math.expm1(-f(x**1.25))))**f(-.4))),
    eq7N1:x=>step(x,equation7(x)),eq7N2:x=>step(x,step(x,equation7(x))),
    huntN1:x=>step(x,hunt9(x)),adaptive,newton40,cubic}
  const cases={log:range(32768,i=>10**(-6+8*i/32767)),
    linear:range(16384,i=>(i+.125)*12/16384),shallow:range(4096,i=>10**(-12+6*i/4096))}
  const seen=new Set(train.map(p=>p[0]))
  for(let i=1;i<=cells;i++)seen.add(f(9*i/cells))
  const overlaps=[]
  for(const grid of Object.values(cases))for(const pt of grid){
    while(seen.has(pt[0])){
      overlaps.push(pt[0])
      const v=new Float32Array([pt[0]])
      new Uint32Array(v.buffer)[0]++
      pt[0]=v[0];pt[1]=ref(pt[0])
    }
    seen.add(pt[0])
  }
  const scores={}
  for(const [name,fn] of Object.entries(methods)){
    scores[name]={}
    for(const [cohort,points] of Object.entries(cases))scores[name][cohort]=score(fn,points)
  }
  if(timing)return measure(cases.log,methods,search,reader)
  // Fig 9 values rounded to two decimals. Amdahl fractions are hypothetical.
  const stepRatios=[.63,.76,.51,.79]
  const ratioUpper=Math.max(...stepRatios)+.005
  const overhead=.01
  const transfer=[0,.01,.05,.1,.25].map(share=>({share,overhead,
      speedFactor:1/(1-share*(1-ratioUpper)+overhead)}))
  return {overlaps,gates,coeffs:[...cubic.coeffs],development,cells,retainedBytes:cells*16,
    shallowCoefficient:3.187601/1.7774181**2,scores,
    arithmeticOnly:{stepRatios,ratioUpper,breakEvenShare:overhead/(1-ratioUpper),transfer}}
}
if(typeof module!=='undefined' && typeof require==='function' && require.main===module){
  console.log(JSON.stringify(probe(process.argv.includes('--timing')),null,2))
}

function measure(grid,methods,search,reader){
  let seed=20271231
  function shuffle(a){
    for(let i=a.length-1;i>0;i--){
      seed=(Math.imul(seed,1664525)+1013904223)>>>0
      const j=Math.floor(seed/2**32*(i+1))
      const v=a[j];a[j]=a[i];a[i]=v
    }
    return a
  }
  const threadMode=process.argv.includes('--thread')
  const clock=threadMode?()=>{
    const {user,system}=process.threadCpuUsage()
    return (user+system)*1000
  }:process.hrtime.bigint
  const inputs=Float32Array.from(shuffle(grid),r=>r[0]),output=new Float32Array(grid.length)
  let checksum=0
  const names=Object.keys(methods)
  const serialized=JSON.stringify([...methods.cubic.coeffs])
  function run(fn){
    const start=clock()
    for(let i=0;i<inputs.length;i++)output[i]=fn(inputs[i])
    const ns=Number(clock()-start)
    for(let i=0;i<inputs.length;i++)checksum+=output[i]
    return ns
  }
  for(let i=0;i<3;i++)for(const key of names)run(methods[key])
  const rounds=[]
  for(let i=0;i<11;i++){
    const start=clock(),rebuild=search(),mid=clock()
    const fromStored=reader(Float32Array.from(JSON.parse(serialized)),rebuild.cells)
    const stop=clock()
    if(fromStored(.9)!==rebuild.cubic(.9))throw Error('restore')
    const order=shuffle([...names])
    const draws={}
    for(const key of order)draws[key]=run(key==='cubic'?fromStored:methods[key])
    rounds.push({build_ns:Number(mid-start),restore_ns:Number(stop-mid),order,draws})
  }
  const median=x=>x.sort((a,b)=>a-b)[Math.floor(x.length/2)]
  const median_ns_per_point=Object.fromEntries(names.map(k=>[k,median(rounds.map(r=>r.draws[k]))/inputs.length]))
  return {clock:threadMode?'thread CPU, microsecond resolution':'monotonic wall',node:process.version,v8:process.versions.v8,arch:process.arch,platform:process.platform,
    calls:inputs.length,checksum,median_ns_per_point,median_build_ns:median(rounds.map(r=>r.build_ns)),
    median_restore_ns:median(rounds.map(r=>r.restore_ns)),rounds}
}

