'use strict';
// All incentive comparisons in hundredths of a real service credit.
// Prices and treasury movements in indivisible nominal credits.
const R6 = (() => {
  const models = ['equal','proof','retainer','tender','bond','adaptive','contract'];
  const shocks = ['normal','drought','inflation','surge','exit','capture','control','cost'];
  const defaults = {reserve:800,flow:260,bribe:6,audit:90,cost:100};
  function random(seed) {
    let x = seed >>> 0;
    return n => {
      x = (Math.imul(1664525,x) + 1013904223) >>> 0;
      return Math.floor(x * n / 4294967296);
    };
  }
  function market(seed, index, a) {
    const draw = random(seed + Math.imul(index,2654435761));
    const shock = shocks[index%8];
    const pool = Array.from({length:7},(_,i)=>({
      i, owner:i===6?0:i, zone:i%5, fixed:16+draw(18), outside:3+draw(9),
      capital:24+draw(68), ask:2+draw(8), skill:draw(5)
    }));
    return Array.from({length:12},(_,t)=>{
      const hit = name => t>=4 && shock===name;
      const power = hit('inflation')?50:100;
      const demand = hit('drought')?0:hit('surge')?4:1+draw(2);
      // Human, agent, developer and enterprise buy only when value covers price.
      const buyers = [54,72,82,115].map(v=>v+draw(32));
      const price = Math.floor(a.flow/4);
      const active = buyers.filter(v=>demand && v*100>=price*power);
      const income = active.length*price*(demand===4?2:1);
      const value = active.reduce((s,v)=>s+v,0)*(demand===4?2:1);
      const providers = pool.map(p=>({
        ...p, owner:hit('control')?p.owner%3:p.owner,
        online:!(hit('exit') && p.zone<3) && draw(100)>=3,
        // shared technology improvement and heterogeneous service exposure
        cost:Math.ceil((p.fixed + demand*(6-p.skill) + draw(6)) *
          a.cost * (hit('cost')?2:1) * (t>=8?90:100)/10000),
      }));
      return {shock,t,power,income,value,providers,bribe:a.bribe+draw(5),
        audit:hit('capture')?Math.floor(a.audit/3):a.audit,
        cartel:hit('capture')?35:5};
    });
  }

  function game(p,m,pay,base,bond) {
    const gross = pay*m.power;
    const fixed = base*m.power;
    const honest = gross-100*(p.cost+p.outside)-bond*2;
    // Bond loss only for objectively proved fabrication. Honest outage has no slash.
    const deviation = {
      exit:0,
      shirk:fixed+Math.floor((gross-fixed)*(100-m.audit)/100)-40*p.cost-bond*2,
      fake:fixed+Math.floor((gross-fixed)*(100-m.audit)/100)-m.audit*bond-bond*2,
      censor:gross-Math.floor((gross-fixed)*m.audit/100)+100*m.bribe-80*p.cost-bond*2,
      split:honest-100
    };
    const gains = Object.fromEntries(Object.entries(deviation).map(([k,v])=>[k,v-honest]));
    const best = Object.keys(gains).reduce((x,y)=>gains[x]>=gains[y]?x:y);
    return {honest,gains,best,uni:gains[best],pay,base,bond,p};
  }
  function pair(x,y,m) {
    let maximum = -Infinity;
    for (const [a,u] of Object.entries(x.gains)) {
      for (const [b,v] of Object.entries(y.gains)) {
        const premium = a==='fake' && b==='fake'?100*m.cartel:
          a==='censor' && b==='censor'?100*m.bribe:0;
        maximum = Math.max(maximum,u+v+premium);
      }
    }
    return maximum;
  }
  function offer(p,m,model) {
    const bid = Math.ceil((p.cost+p.outside+p.ask)*100/m.power);
    if(model==='equal') {
      const share = Math.floor(m.income/4);
      return game(p,m,share,share,0);
    }
    if(model==='proof') return game(p,m,55,0,0);
    if(model==='retainer') return game(p,m,60,20,0);
    if(model==='tender') return game(p,m,bid,0,0);
    if(model==='bond') return game(p,m,55,0,30);
    // Conventional buyer can instead post any integer price with either bond,
    // minimizing spend subject to strict individual half-cartel margins.
    if(model==='contract') {
      let result=null;
      for(const bond of [0,30]) {
        if(p.capital<p.cost+bond || !m.audit) continue;
        function safe(x){
          return x.honest>0 && x.uni<0 && pair(x,x,m)<0;
        }
        let lo=0,hi=1000000;
        while(lo<hi){
          const mid=Math.floor((lo+hi)/2);
          if(safe(game(p,m,mid,0,bond))) hi=mid;
          else lo=mid+1;
        }
        const x=game(p,m,lo,0,bond);
        if(safe(x) && (!result || x.pay<result.pay)) result=x;
      }
      return result;
    }
    // Audited cost schedule with no private ask in the posted tariff.
    const cushion = Math.ceil(Math.max(m.bribe,m.cartel/2)*100);
    if(!m.audit) return null;
    const required = Math.max(100*(p.cost+p.outside)+cushion,
      20*p.cost+100*(p.outside+m.bribe)+cushion);
    const price = Math.ceil(Math.ceil((required+1)*100/m.audit)/m.power);
    return game(p,m,price,0,0);
  }
  function choose(m,model,cash) {
    const live = m.providers.filter(p=>p.online);
    const quotes = live.map(p=>offer(p,m,model)).filter(Boolean);
    const eligible = quotes.filter(x=>x.p.capital>=x.bond+x.p.cost && x.honest>0);
    const access = new Set(eligible.map(x=>x.p.owner)).size;
    let selected=null;
    function visit(start,group) {
      if(group.length===4) {
        const pay = group.reduce((s,x)=>s+x.pay,0);
        if(selected && selected.pay<=pay) return;
        const uni = Math.max(...group.map(x=>x.uni));
        let joint = -Infinity;
        group.forEach((x,i)=>group.slice(i+1).forEach(y=>{joint=Math.max(joint,pair(x,y,m))}));
        const cost = group.reduce((s,x)=>s+x.p.cost+x.p.outside,0);
        selected={pay,uni,joint,cost,group};
        return;
      }
      for(let i=start;i<eligible.length;i++){
        const x=eligible[i];
        if(group.every(y=>x.p.owner!==y.p.owner && x.p.zone!==y.p.zone))
          visit(i+1,[...group,x]);
      }
    }
    visit(0,[]);
    if(!selected) return {access,reason:'entry'};
    const {pay,uni,joint,cost,group}=selected;
    const reason = pay>cash?'budget':uni>=0?'unilateral':joint>=0?'coalition':
      m.value*100<=pay*m.power?'buyer':'ok';
    return {access,pay,uni,joint,cost,reason,group};
  }
  function path(periods,model,a) {
    let cash=a.reserve;
    const counts={},rows=[];
    for(const m of periods) {
      cash+=m.income;
      const q=choose(m,model,cash);
      const ok=q.reason==='ok';
      if(ok){
        cash-=q.pay;
        for(const x of q.group) counts[x.p.owner]=(counts[x.p.owner]||0)+1;
      }
      if(cash<0) throw Error('deficit');
      rows.push({t:m.t,income:m.income,cash,reason:q.reason,access:q.access,
        need:q.pay,uni:q.uni,pair:q.joint,paid:ok?q.pay:0,surplus:ok?m.value-q.cost:0,
        owners:ok?q.group.map(x=>x.p.owner):[]});
    }
    const served=rows.filter(r=>r.reason==='ok').length;
    const hhi=served?Object.values(counts).reduce((s,n)=>s+n*n,0)/(16*served*served):null;
    return {shock:periods[0].shock,served,hhi,cash,rows};
  }
  // Best unilateral quote response on a five-point grid, keeping physical types fixed.
  // Next-period bids adapt only to observations available after each round.
  function learning(periods,a){
    const asks=periods[0].providers.map(p=>p.ask);
    let cash=a.reserve;
    return periods.map(m=>{
      cash+=m.income;
      const providers=m.providers.map(p=>({...p,ask:asks[p.i]}));
      const score=(group,i)=>group.reason==='ok'?
        (group.group.find(x=>x.p.i===i)?.honest||0):0;
      const q=choose({...m,providers},'tender',cash);
      const moves=providers.map(p=>{
        const old=score(q,p.i);
        let best=old, next=p.ask;
        for(const ask of [1,5,10,15,25]){
          const changed=providers.map(y=>y===p?{...p,ask}:y);
          const u=score(choose({...m,providers:changed},'tender',cash),p.i);
          if(u>best){best=u;next=ask}
        }
        return {next,gain:best-old};
      });
      moves.forEach((x,i)=>{asks[i]=x.next});
      if(q.reason==='ok') cash-=q.pay;
      return {next:[...asks],gain:Math.max(...moves.map(x=>x.gain)),reason:q.reason,cash};
    });
  }
  function run(seed,a=defaults,n=96){
    for(const key of Object.keys(defaults)){
      if(!Number.isInteger(a[key])||a[key]<0||a[key]>(key==='audit'?100:10000)) throw Error(key);
    }
    const markets=Array.from({length:n},(_,i)=>market(seed,i,a));
    return models.map(model=>{
      const paths=markets.map(ms=>path(ms,model,a));
      const rows=paths.flatMap(p=>p.rows);
      const sum=k=>rows.reduce((s,r)=>s+r[k],0);
      const hh=paths.filter(p=>p.hhi!==null);
      const reasons={};
      for(const r of rows) reasons[r.reason]=(reasons[r.reason]||0)+1;
      const peak=k=>rows.reduce((v,r)=>r[k]===undefined?v:Math.max(v??-Infinity,r[k]),null);
      return {model,continuous:paths.filter(p=>p.served===12).length,served:reasons.ok||0,
        paid:sum('paid'),surplus:sum('surplus'),access:sum('access')/rows.length,
        hhi:hh.length?hh.reduce((s,p)=>s+p.hhi,0)/hh.length:null,
        terminal:paths.reduce((s,p)=>s+p.cash,0),maxUni:peak('uni'),maxPair:peak('pair'),
        reasons,byShock:shocks.map(s=>paths.filter(p=>p.shock===s).reduce((v,p)=>v+p.served,0)),paths};
    });
  }
  return {run,learning,market,path,choose,pair,game,defaults,models,shocks};
})();
if(typeof module!=='undefined') module.exports=R6;
