// All research values are embedded. Online requests are optional and advisory.
;(()=>{
'use strict';
const E=n=>document.getElementById('f-'+n),D=JSON.parse($('observations').textContent),
 entries=D.tests, histories=D.history, latest=histories.at(-1), terms=E('term'), pick=E('test'), lens=E('lens'),
 xcase=id=>entries.find(x=>x.id===id), title=id=>tr(D.experiments[id][0]),plus=x=>x>0?'+'+fmt(x):fmt(x),
 previous='xeon-offline-transfer',peer='xeon-current-peer',repo='MontrealAI/AGI-Alpha-Invention-Flywheel-Lab',
 git='https://github.com/'+repo, streams=Object.keys(latest.streams),
 labels=['Unseen Advantage|Avantage insoupçonné','Possible Now|Possibilités actuelles','Verified Invention|Inventions vérifiées'];
function node(tag,text,cls){let x=document.createElement(tag);x.textContent=text;if(cls)x.className=cls;return x}
function link(url,text){let l=node('a',text);l.href=url;return l}
function options(select,pairs,val){select.replaceChildren(...pairs.map(([k,t])=>new Option(t,k,false,k===val)))}
function save(s,filename,mime){
 const u=URL.createObjectURL(new Blob([s],{type:mime})),b=link(u,filename);b.download=filename;document.body.append(b);b.click();b.remove();setTimeout(()=>URL.revokeObjectURL(u),5000)
}
function card(box,a,b){const z=document.createElement('div');z.append(node('span',a),node('b',b));box.append(z)}
function bars(){
 const box=E('bars');box.replaceChildren();
 for(const id of [previous,peer]){
  const a=D.audit.results[id].delta2027.annualAccepted,btn=node('button',''),line=node('span',id===previous?tr('Against older Intel|Face à l’ancien résultat d’Intel'):tr('Against today’s peer|Face au concurrent actuel'));
  line.append(node('b',plus(a)));const strip=node('i','');strip.style.width=(100*a/D.audit.results[previous].delta2027.annualAccepted)+'%';btn.append(line,strip);btn.dataset.test=id;btn.onclick=()=>{pick.value=id;terms.value='year';update();E('century')?.focus();$('century').scrollIntoView({block:'start'})};box.append(btn)
 }
 E('logs').replaceChildren(...D.ml.sources.map(u=>link(u.url,u.file.replace(/\.[a-z]+$/,'')+ ' ↗')))
}
const yfields=['accepted','onchain','capex','securityUSD'],bodyfields=[...yfields,'alphaNet','verified'];
const names2=['Orders accepted|Commandes acceptées','Settled on chain|Réglées sur chaîne','Investment · US$|Investissement · $ US','Security · US$|Sécurité · $ US','ALPHA net · US$|Résultat net d’ALPHA · $ US','Verification months|Mois de vérification'];
function values(x,term){
 if(term==='year'){const row=x.series[0];return {net:row[2],accepted:row[3],onchain:row[4],capex:row[5],securityUSD:row[6]}}
 return x[term]
}
function points(){
 const x=xcase(pick.value),cut=terms.value==='millennium'?3026:2126;
 return x.series.map((r,i)=>[r[0],r[1]-D.base.series[i][1]]).filter(r=>r[0]<=cut)
}
function draw(){
 const data=points(),k=+lens.value,svg=E('plot'),w=Math.max(180,svg.clientWidth),h=svg.clientHeight||166,
 lo=Math.min(0,...data.map(v=>v[1])),hi=Math.max(0,...data.map(v=>v[1])),
 x=yr=>7+(w-14)*(yr-2027)/(data.at(-1)[0]-2027),y=v=>hi===lo?h/2:7+(h-14)*(hi-v)/(hi-lo),
 v=data[k],color='#f7ca83',base=y(0),line=data.map(([a,b])=>x(a)+','+y(b)).join(' '),
 desc=v[0]+'   /   '+plus(v[1])+tr(' US$| $ US');
 svg.setAttribute('viewBox',[0,0,w,h].join(' '));svg.setAttribute('aria-label',tr('Cumulative difference, modeled US dollars. |Écart cumulé en dollars américains simulés. ')+desc);
 svg.innerHTML='<path stroke="#9684ad" stroke-dasharray="4 5" d="M0 '+base+' H'+w+'"/><polygon fill="#9461ab35" points="7,'+base+' '+line+' '+(w-7)+','+base+'"/><polyline fill="none" stroke="'+color+'" stroke-width="2" points="'+line+'"/><path stroke="#fcf4de" d="M'+x(v[0])+' 1V'+h+'"/><circle cx="'+x(v[0])+'" cy="'+y(v[1])+'" r="5" fill="'+color+'" stroke="#231a30"/>';
 E('time').replaceChildren(node('span','2027'),node('span','0 = FAST'),node('span',String(data.at(-1)[0])));
 E('value').textContent=desc;lens.setAttribute('aria-valuetext',desc);E('scale').textContent=fmt(lo)+' … '+fmt(hi)
}
function cert(label,hash){const p=node('p',label);p.append(node('code',hash));E('cert').append(p)}
function update(reset=true){
 const x=xcase(pick.value),term=terms.value,c=values(x,term),b=values(D.base,term),d=c.net-b.net,annual=term==='year';
 E('detail').textContent=tr(D.experiments[x.id][1]);
 E('kind').textContent=(x.id==='live'?tr('Reviewed reference|Référence examinée'):tr('Hypothesis|Hypothèse'))+'  /  '+tr('Net change vs. FAST|Écart net par rapport au scénario rapide');
 E('net').textContent=plus(d)+tr(' US$| $ US');E('net').dataset.amount=d;
 E('scope').textContent=(annual?'2027':term==='century'?'2027–2126':'2027–3026')+tr(' · Modeled dollars after operating costs and investment| · Dollars simulés après frais d’exploitation et investissements');
 let z=E('stats');z.replaceChildren();(annual?yfields:bodyfields).forEach((n,i)=>card(z,tr(names2[i]),plus(c[n]-b[n])));
 E('units').textContent=tr('Differences from the unchanged FAST path. ALPHA’s retained share overlaps the total. No commercial revenue was observed. |Écarts par rapport à la trajectoire rapide inchangée. La part retenue par ALPHA est comprise dans le total. Aucun revenu commercial observé. ')+(term==='millennium'?tr('Chart points are annual to 2126, then ten years apart. The line joins sampled totals.|Points annuels jusqu’en 2126, puis tous les dix ans. La ligne relie les totaux échantillonnés.'):annual?'':tr('Each point marks a year end.|Chaque point correspond à une fin d’année.'));
 E('cert').replaceChildren();cert('CENTURY Ω · SHA-256',x.identity.century);cert(tr('MILLENNIUM Ω · first 1,200 months|MILLENNIUM Ω · 1 200 premiers mois'),x.identity.millenniumPrefix);cert('MILLENNIUM Ω · 2027–3027',x.millennium.sha256);
 E('bars').querySelectorAll('button').forEach(btn=>btn.setAttribute('aria-pressed',btn.dataset.test===x.id));
 E('plot').parentElement.hidden=annual;lens.max=points().length-1;if(reset)lens.value=annual?0:lens.max;
 if(!annual)draw()
}
E('file').onclick=()=>{
 const a=xcase(pick.value),term=terms.value,v=values(a,term),b=values(D.base,term);
 let lines=['version,id,horizon,field,scenario,fast,delta,century_sha256,millennium_sha256'];
 for(const col of ['net',...(term==='year'?yfields:bodyfields)])lines.push(['2026-12-31.1',a.id,term,col,v[col],b[col],v[col]-b[col],a.identity.century,a.millennium.sha256].join(','));
 save(lines.join('\r\n')+'\r\n',a.id+'-'+term+'.csv','text/csv')
};
E('explore').onclick=()=>{
 const id=pick.value;key=id==='live'?'fast':['monthly','persistent'].includes(id)?id:'study-'+id;
 compare='fast';metric='accepted';span=terms.value==='year'?120:terms.value==='century'?1200:12000;
 t=terms.value==='year'?11:12*(points()[+lens.value][0]-2027)+11;translate();$('scenario').focus({preventScroll:true});$('status').nextElementSibling.scrollIntoView({block:'start'})
};
terms.onchange=pick.onchange=()=>update();lens.oninput=draw;
E('plot').onclick=e=>{let x=(e.clientX-e.currentTarget.getBoundingClientRect().left-7)/(e.currentTarget.clientWidth-14),p=points(),yr=2027+x*(p.at(-1)[0]-2027);lens.value=p.reduce((j,v,i)=>Math.abs(v[0]-yr)<Math.abs(p[j][0]-yr)?i:j,0);draw()};
new ResizeObserver(()=>{if(terms.value!=='year')draw()}).observe(E('plot'));
function sizes(){
 const n=E('bytes').selectedIndex,a=D.delivery,b=a.repair.archives,x=a.proof.exploratory[[1,5,3][n]],u=n===3?b.bytes:x.xz_batch,v=n===3?b.with_repair:x.xz_shared_pages;
 const z=E('sizes');z.replaceChildren(node('p',n===3?tr('XZ → XZ with recovery data|XZ → XZ avec données de récupération'):tr('Standard XZ batch → shared pages|Lot XZ ordinaire → pages partagées')),node('strong',fmt(u)+' → '+fmt(v)),node('p',plus(v-u)+tr(' bytes · | octets · ')+plus(Math.round(10000*(v-u)/u)/100)+' %','note'),node('p',n===3?tr('93 single faults recovered. The repair data add 332,287 bytes. The plain archive saves only 9,423 bytes against gzip.|93 défaillances simples corrigées. La réparation exige 332 287 octets de plus. Sans réparation, le gain sur gzip se limite à 9 423 octets.'):tr('The comparison covers a fixed state. It does not establish network finality or general throughput.|La comparaison porte sur un état fixe. Elle ne démontre ni la finalité sur le réseau ni le débit général.'),'note'))
}
E('bytes').onchange=sizes;
const selectH=E('history');
function diff(a,b){return Object.keys(a).flatMap(k=>a[k].filter(v=>!b[k].includes(v)))}
function record(z,url,t,b,tag){
 const a=node('div','','f-record'),l=node('div','');l.append(link(url,t+' ↗'),node('small',tag));a.append(l,node('div',b));z.append(a)
}
function revision(){
 const j=+selectH.value,h=histories[j],z=E('streams'),d=E('diff'),p=histories[j-1];z.replaceChildren();
 const add=p?diff(h.streams,p.streams):[],remove=p?diff(p.streams,h.streams):[];
 d.textContent=(!p?tr('First retained selection.|Première sélection conservée.'):add.length+remove.length?'＋ '+add.join(' · ')+'   /   − '+remove.join(' · '):tr('The three selections are unchanged.|Les trois sélections sont inchangées.'))+' ';
 d.append(link(git+'/commit/'+h.sha,h.sha.slice(0,12)+' ↗'));
 for(const [i,k] of streams.entries()){
  z.append(node('h4',tr(labels[i])+'   /   '+h.streams[k].length));
  if(!h.streams[k].length)z.append(node('p',tr('No new eligible paper in this selection. Earlier results remain below.|Aucun nouvel article admissible dans cette sélection. Les résultats antérieurs figurent ci-dessous.'),'note'));
  for(const ref of h.streams[k]){
   const t=D.notes.watch[ref];record(z,'https://arxiv.org/abs/'+ref,t?t[0]:ref,t?t[fr?2:1]:tr('Earlier watch selection. No effect admitted.|Sélection antérieure de la veille. Aucun effet retenu.'),ref+' · '+(t?tr('Authors’ report|Résultat des auteurs'):tr('Lead|Piste')))
  }
 }
 E('chain').replaceChildren(node('small',tr('Selection digest · SHA-256|Empreinte de la sélection · SHA-256')),node('code',h.digest),
 node('small',tr('Source file · SHA-256|Fichier source · SHA-256')),node('code',h.source_sha256),
 node('small',tr('Reviewed release · SHA-256|Version examinée · SHA-256')),node('code','03187b98d2a3f9a96379714bf71fa1f677d174c5c41950526dd29bcd562caf29'))
}
selectH.onchange=revision;
function reviewed(){
 const z=E('past');z.replaceChildren();
 for(const q of D.notes.past){record(z,q.url,q.text[0],q.text[fr?2:1],q.date+' · '+(q.watch==='verified-invention-watch'?tr(labels[2]):q.type==='author-reported'?tr('Authors’ report|Résultat des auteurs'):tr('Research trial|Essai de recherche')))}
 z.append(link(D.notes.source,tr('Public research file ↗|Dossier de recherche public ↗')))
}

let state='idle',receipt=null;
function syncText(){
 const s=E('syncstate'),common=tr(' Only reviewed releases change the simulation.| Seules les versions examinées modifient la simulation.');
 if(state==='ok'){
  const adds=diff(receipt.streams,latest.streams),drops=diff(latest.streams,receipt.streams);
  s.textContent=receipt.observed+' · '+(adds.length||drops.length?tr('New leads |Nouvelles pistes ')+(adds.join(', ')||'—')+tr(' · Removed | · Retraits ')+drops.length:tr('Selection unchanged.|Sélection inchangée.'))+common;
  s.append(' ',link(git+'/commit/'+receipt.sha,receipt.sha.slice(0,12)+' ↗'))
 }else s.textContent=tr({idle:'The embedded review works offline. This button reads GitHub’s public references and release policy once. No tracking or new watch.|La version intégrée fonctionne hors ligne. Ce bouton consulte une fois les références publiques et les règles de diffusion sur GitHub. Aucun suivi ni nouvelle veille.',busy:'Reading public references…|Lecture des références publiques…',failed:'The current source could not be validated. The reviewed version remains in place.|Impossible de valider la source actuelle. La version examinée demeure en vigueur.'}[state])+common;
 E('receipt').hidden=!receipt
}
const hex=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
function check(v){if(!v)throw Error('public reference')}
async function request(url,n){
 const r=await fetch(url,{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',cache:'no-store',signal:AbortSignal.timeout(12000)});
 check(r.ok);const raw=await r.arrayBuffer();check(raw.byteLength>0&&raw.byteLength<=n);const text=new TextDecoder('utf8',{fatal:true}).decode(raw);
 return {raw,text,data:JSON.parse(text)}
}
async function head(name){
 const {data:x}=await request('https://api.github.com/repos/'+repo+'/commits/'+name,3000000);
 check(/^[0-9a-f]{40}$/.test(x.sha)&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(x.commit.committer.date));return [x.sha,x.commit.committer.date]
}
async function lookup(){
 const [[sha,observed],[policy]]=await Promise.all([head('frontier-watch-public'),head('main')]);
 const raw='https://raw.githubusercontent.com/'+repo+'/';
 const [refs,holds]=await Promise.all([request(raw+sha+'/publication/frontier-watch-refs.json',4096),request(raw+policy+'/publication/frontier-public-holds.json',16384)]);
 // Public declaration files use plain ASCII keys and values. Reject duplicate keys and escaping.
 for(const f of [refs,holds])check(!f.text.includes('\\')&&f.text.replace(/\s/g,'')===JSON.stringify(f.data));
 const a=refs.data,h=holds.data,skip=h.canonical_reference_sha256;
 check(h.schema==='frontier-omega-alpha/public-reference-holds-v1'&&Object.keys(h).length===2&&Array.isArray(skip)&&skip.every(s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s))&&new Set(skip).size===skip.length);
 check(a.schema==='frontier-omega-alpha/public-watch-references-v1'&&Object.keys(a).every(k=>['schema',...streams,'action-alerts','living-atlas','opportunity-radar'].includes(k)));
 check(streams.slice(0,2).every(k=>Array.isArray(a[k]))&&observed>=latest.observed);
 const filtered={},seen=new Set,decisions={};
 for(const key of streams){
  const list=a[key]===undefined?[]:a[key],local=new Set;check(Array.isArray(list)&&list.length<=4);filtered[key]=[];
  for(const x of list){
   check(Object.keys(x).sort().join(',')==='decision,ref,source'&&['watch','test'].includes(x.decision)&&typeof x.ref==='string');
   if(x.source!=='arxiv'){check(['lean4','llama-cpp','vllm','rocm','ollama','scipy'].includes(x.source)&&/^[\w+.\-]{1,64}$/.test(x.ref));continue}
   const m=/^(\d{2}(?:0[1-9]|1[0-2])\.\d{4,5})v[1-9]\d{0,2}$/.exec(x.ref);check(m&&!local.has(m[1]));local.add(m[1]);
   if(seen.has(m[1])||skip.includes(await hex(new TextEncoder().encode('arxiv:'+m[1]))))continue;
   seen.add(m[1]);filtered[key].push(x.ref);decisions[x.ref]=x.decision
  }
 }
 return {schema:'advisory-1',approved:false,priorReview:D.defaultHead,sha,observed,policy,checkedAt:new Date().toISOString(),source_sha256:await hex(refs.raw),holds_sha256:await hex(holds.raw),streams:filtered,decisions}
}
E('sync').onclick=async()=>{
 if(state==='busy')return;
 state='busy';receipt=null;E('sync').disabled=true;syncText();
 try{receipt=await lookup();state='ok'}catch{state='failed'}
 E('sync').disabled=false;syncText()
};
E('receipt').onclick=()=>{if(receipt)save(JSON.stringify(receipt,null,2)+'\n','observation-'+receipt.sha.slice(0,12)+'.json','application/json')};
const isCentury=location.hash==='#century';
terms.value=isCentury?'century':'millennium';
function init(){
 E('public').href='https://montrealai.github.io/AGI-Alpha-Invention-Flywheel-Lab/frontier-omega-alpha/'+(fr?'fr':'index')+'.html';
 options(pick,entries.map(v=>[v.id,title(v.id)]),pick.value||'live');
 options(selectH,histories.map((h,i)=>[''+i,h.observed.replace('T',' ').replace('Z','')+'  ·  '+h.sha.slice(0,8)]).reverse(),selectH.value||''+(histories.length-1));
 bars();update(false);sizes();revision();reviewed();syncText()
}
init();update();
$('lang').addEventListener('click',init);
window.addEventListener('hashchange',()=>{if(location.hash==='#century'){terms.value='century';update()}});
if(isCentury)window.addEventListener('load',()=>$('century').scrollIntoView({behavior:'instant'}));
})();