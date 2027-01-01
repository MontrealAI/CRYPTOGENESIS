'use strict';
// Run with Node 22 or newer. Read only. No network or runtime dependencies.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const digest=body=>crypto.createHash('sha256').update(body).digest('hex');
const read=name=>fs.readFileSync(path.join(__dirname,'../qualification03',name),'utf8');
function compare(read, digest) {
  'use strict';
  const check=(ok,why)=>{if(!ok)throw Error(why)};
  const hex=s=>Uint8Array.from(s.match(/../g),v=>parseInt(v,16));
  const utf=s=>Uint8Array.from(s,v=>v.charCodeAt(0));
  const data=(name,pin)=>{
    const body=read(name);
    check(digest(body)===pin,'input '+name);
    return JSON.parse(body);
  };
  const paths=data('../successor/loop/results.json','e2725e08d87ffb485f717f21faafe04fdf3ac18dc0fd258dc8b5a04a92e3f84e').paths;
  const old=data('contracts.json','0a1e16a9b4a1ee3492892a9c16c63bbc0924f8b79c81a51fc2d89a0bcd4d8483').cases;
  const audit=data('challenge.json','f89854828e077ad6f004aecbfcaf6414a21f1cc18e5c12e4a3e993410fa73248');
  const design='16f3509578f49ff3dcaeeb2f47c3e431a9ef72a34617bd45ac6f1a35ec49ab05';
  const seeds=['c0cafe22641d69233ee8103ce0e4f6270760ab694caa9fa6435405dae786dc18',audit.pin];
  const {min,max,floor}=Math;
  const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const total=(rs,k)=>rs.reduce((n,r)=>n+r[k],0);
  const atRisk=1544; // Initial 1800 less 160 prior rights and 96 committed overhead.
  const calls=paths.map((x,j)=>x.periods.map((_,t)=>
    [0,1,2,3].filter(i=>BigInt('0x'+digest(Uint8Array.from([...hex(design),...utf('0/'+j+'/'+t+'/'+i)])).slice(0,16))*12n<2n**64n).length));
  function variation(k,j){
    return paths[j].periods.map((p,t)=>{
      const u=hex(digest(Uint8Array.from([...hex(seeds[k>>3]),k%8,j,t])));
      return {...p,pool:max(0,p.pool+u[0]%19-9),direct:p.direct+u[1]%16-5,available:p.available&&!!(u[2]%13),
        benefit:p.benefit+u[3]%21-10,power:1+u[4]%2,energy:max(0,p.energy+u[5]%25-12),
        accept:min(100,max(0,p.accept+u[6]%21-10)),lag:1+u[7]%3};
    });
  }
  // Rebuild each dated obligation as a set. No future demand, receipt or event enters admission.
  function simulate(ps,j,code,cap=atRisk,conservative=false){
    let [kind,scale,tail,weather,bad,cut]=code.split('/');
    const m=+scale, stress=+bad, deposit=['protected','bond'].includes(kind)?136*m:0;
    let A=1800,B=24000,S=810,E=0,C=0,n=0,paid=0,spent=0,held=0,invested=0,benefit=0,tendered=0;
    const jobs=[],plant=[],dates=new Set(),log=[];
    let early=0,avgTime=0,peak=0;
    for(const [t,p] of ps.entries()){
      C+=12; A-=12;
      for(const job of jobs.filter(h=>h.when===t)){
        if(!p.available||(stress&&t===4)){held+=job.q;continue}
        E-=job.q*job.price; A+=job.good*job.price; B+=(job.q-job.good)*job.price;
        paid+=job.good; benefit+=job.good*job.margin;
      }
      const keep=1800-96-cap+12*(7-t), due=t+p.lag;
      const margin=p.benefit-p.price-p.alternative, direct=p.direct+12;
      const end=max(-1,...dates), before=[...dates].filter(y=>y>=t).length;
      const reach=min(p.pool,10+floor(paid/2));
      const physical=min(reach,p.energy,p.compute);
      const limit=min(physical,10+10*plant.filter(u=>u<=t).length,floor(B/p.price));
      const eligible=p.rights&&p.separate&&p.available&&!p.disputed&&margin>0&&due<8;
      let q=0,bill=0,score=0;
      for(let size=1;eligible&&size<=limit;size++){
        const periods=max(before,p.lag+1);
        const cover=810+deposit+m*(68*periods+size);
        let cost=max(0,cover-S);
        if(kind==='gross')cost=m*(68*(periods-before)+size);
        if(kind==='flat'){
          cost=15*size;
          if(S+cost<70+m*(68*(periods+2)+size))continue;
        }
        const expected=floor(size*max(0,p.accept-(conservative?20:+cut))/100);
        const value=expected*p.price-size*direct-cost+((kind==='bond'&&!n)?deposit:0);
        if(A>=keep+size*direct+cost&&value>0&&value>=score){score=value;q=size;bill=cost}
      }
      if(q){
        for(let y=t;y<=due;y++)dates.add(y);
        jobs.push({when:due,q,price:p.price,good:floor(q*max(0,p.accept-20*stress)/100),margin});
        A-=bill+direct*q; C+=direct*q; S+=bill; B-=q*p.price; E+=q*p.price;
        n+=q;tendered+=bill;
      }
      const charge=dates.has(t)?(stress?m:p.power)*(52+4*((weather==='full'||!p.available)?4:calls[j][t])+q):0;
      S-=charge;C+=charge;spent+=charge;
      const build=!!(q&&p.materials&&p.staff&&physical>10+10*plant.length&&t+p.lead+p.lag<8&&A>=keep+p.capex&&9*max(0,A-1800)>=10*p.capex);
      if(build){plant.push(t+p.lead);invested+=p.capex;A-=p.capex;C+=p.capex}
      const outstanding=[...dates].filter(y=>y>t).length;
      const floorS=(kind==='flat'?70+136*m:810+(n?deposit:0))+m*68*outstanding;
      check(S>=floorS&&A>=keep&&B>=0&&E>=0&&A+B+E+S+C===26610,'coverage');
      const maturity=max(-1,...dates);
      check(maturity>=end,'maturity');
      log.push([t,q,bill,charge,maturity,+build,paid,B,E,A,S,C]);
      // Optional clearing view. Return certified excess, charge any net refill
      // on the next order. Accumulated cash stays with its original owner.
      if(kind==='bond'){
        const excess=S-floorS;
        const topup=q?bill+early:0;
        const refund=excess-early+(q?early:0);
        check(refund>=0&&topup>=0&&A+excess+floorS+B+E+C===26610,'release');
        if(t)check(log[t-1][10]-early+topup-charge-refund===floorS,'clearing');
        early=excess;avgTime+=early;
      }
      peak=max(peak,1800-12*(t+1)-A);
    }
    const draw=n?+tail*m*68:0;
    S-=draw;C+=draw;
    const blocked=n&&deposit?deposit-draw:0;
    const net=S-blocked-810;
    check(A+B+S+E+C===26610&&S>=70&&(!deposit||net>=0),'close');
    const core={attempts:n,paid,held,escrow:E,owner:A-1800,negative_owners:+(A<1800),buyer_increment:benefit,
      installation:invested,intervals:dates.size,fees:tendered,security:spent,tail:draw,net,loss:max(0,-net),joint:A+S-2610-blocked,deposit:blocked,log};
    const release=kind==='bond'?early:0;
    if(kind==='bond')check(release===net,'net');
    const conditional=held===0?blocked:0;
    // A distinct, stricter case. Only a fully closed account can
    // return the residual. All-in review and transfer charges come out first.
    const eligible=kind==='bond' && !E && !held && !!n;
    const gross=eligible?net+blocked:0;
    const close=(fee)=>gross>fee ? gross-fee : 0;
    for(const fee of [0,3,15,68]){
      const take=close(fee), cost=take?fee:0;
      check(S-take-cost>=min(S,810)&&A+take+B+E+S-take-cost+C+cost===26610,'return');
      if(take)check(eligible&&S-take-cost===810,'no double draw');
    }
    return {core,peak,release,conditional,avgTime,idle:+(!n),below:+(A<1704),after:A-1800+release+conditional,
      gross,return3:close(3),return15:close(15),return68:close(68),charge15:close(15)?15:0,loss15:+(A+close(15)<1800),
      below15:+(A+close(15)<1704),cleared15:+(close(15)>0)};
  }
  let original=0;
  for(const [code,pack] of Object.entries(old)){
    paths.forEach(({periods},j)=>{
      const v=simulate(periods,j,code).core;
      for(const k in v)check(equal(v[k],pack.records[j][k]),[code,j,k,v[k],pack.records[j][k]].join(':'));
      original++;
    });
  }
  // Match the original Python canonical decimal / dict serialization.
  const serialize=v=>'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+': '+JSON.stringify(v[k]).replaceAll(',',', ')).join(', ')+'}';
  const variants=Array.from({length:16},(_,k)=>paths.map((_,j)=>variation(k,j)));
  const cases=[],rows=[],digests=[];
  const rules=['flat','gross','meter','protected','bond','risk1158','risk772','risk386','risk0','margin','margin772'];
  for(const rule of rules)for(const stress of [0,1]){
    const incumbent=rules.indexOf(rule)<5;
    const code=(incumbent?rule:'bond')+(stress?'/2/2/full/1/0':'/2/0/iid/0/0');
    const cap=Number(rule.match(/\d+/)?.[0]??atRisk);
    const rs=[];
    variants.forEach((pathsK,k)=>pathsK.forEach((ps,j)=>{
      const v=simulate(ps,j,code,cap,rule.startsWith('margin'));
      if(incumbent)digests.push(digest(serialize(v.core)));
      const {core:{log,...obj},...extra}=v;
      check(obj.owner>=-96-cap,'cash cap');
      const row={rule,stress,k,j,...obj,...extra};
      rows.push(row);rs.push(row);
    }));
    for(const cohort of ['first','second','both']){
      const selected=rs.filter(v=>cohort==='both'||(v.k<8)===(cohort==='first'));
      const stat={rule,stress,cohort,markets:selected.length};
      for(const key of Object.keys(selected[0]).slice(4))stat[key]=total(selected,key);
      stat.worst=Math.min(...selected.map(v=>v.owner));
      stat.shortfalls=selected.filter(v=>v.loss>0).length;
      stat.afterLoss=selected.filter(v=>v.after<0).length;
      stat.peakDraw=Math.max(...selected.map(v=>v.peak));
      if(incumbent){
        const ref=audit.fresh[code];
        if(cohort==='both')for(const [key,value] of Object.entries(ref))if(!key.startsWith('fresh_'))check((key==='deficits'?stat.shortfalls:stat[key])===value,code+' '+key);
        if(cohort==='second')check(stat.paid===ref.fresh_paid&&stat.loss===ref.fresh_loss,code+' 192');
      }
      cases.push(stat);
    }
  }
  const replay=digest(digests.join(''));
  check(replay===audit.fresh_digests&&original+digests.length===4560,'replay '+replay);
  const paired=rows.map(r=>Object.values(r).join(','));
  const csv=[Object.keys(rows[0]).join(','),...paired,''].join('\n');
  return {summary:{original,reconstructed:digests.length,replay,additional:rows.length-digests.length,paired_sha256:digest(csv),cases},csv};
}
const {summary,csv}=compare(read,digest);
for(const [name,body] of Object.entries({'paired.csv':csv,'summary.json':JSON.stringify(summary,null,1)+'\n'})){
  if(body!==fs.readFileSync(path.join(__dirname,name),'utf8'))throw Error('mismatch '+name);
  console.log(name,digest(body));
}
console.log('Independent reconstruction',summary.original,summary.reconstructed,summary.replay);
console.log('Additional producer policies',summary.additional);
