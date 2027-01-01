;(function(){
'use strict';
const D=JSON.parse($('j-params').textContent),calibrationHistory=D.editions;
@engine@
const runFive=(()=>{
@five@
return runLong;
})();
const verified=Calibration.contract(D.register,D.map),q=n=>$('j-'+n),path=q('path'),end=q('end'),item=q('item'),dial=q('at'),
 all=D.pairs,primary='fast-measured',names={
 accepted:'Accepted orders|Commandes acceptées',onchain:'Orders settled on chain|Commandes réglées sur chaîne',submitted:'Submitted|Soumises',transactions:'Transactions|Transactions',blocks:'Blocks|Blocs',stored:'Stored bytes · one copy|Octets stockés · une copie',verifications:'Verifications|Vérifications',txCap:'Transaction capacity|Capacité transactionnelle',cum:'Cumulative net · US$|Résultat net cumulé · $ US',net:'Monthly net · US$|Résultat net mensuel · $ US',ttm:'Trailing net · US$|Résultat mobile · $ US',alphaNet:'ALPHA net · US$|Résultat net d’ALPHA · $ US',capex:'Reinvestment · US$|Réinvestissement · $ US',cash:'Cash · US$|Liquidités · $ US',escrow:'Disputed funds · US$|Fonds contestés · $ US',securityUSD:'Security · US$|Sécurité · $ US',evidenceUSD:'Cost of transfer · US$|Coût du transfert · $ US',owners:'Controllers|Entités de contrôle',n:'Committee|Comité',q:'Quorum|Quorum',intelligence:'Intelligence index|Indice d’intelligence',compute:'Compute index|Indice de calcul',energy:'Energy index|Indice énergétique',materials:'Material index|Indice des matières',plants:'Factory index|Indice industriel',verified:'Service available · 0 / 1|Service disponible · 0 / 1',frameBlocked:'Size refusal · 0 / 1|Refus de taille · 0 / 1'
};
const selected=()=>all.find(x=>x.name===path.value),choice=(el,dict,val)=>el.replaceChildren(...Object.entries(dict).map(([k,s])=>new Option(tr(s),k,false,k===val)));
function require(ok){if(!ok)throw Error('shared path')}
let current,brief,idx=107,token=0,ref,verifiedState='pending';
function compute(x){
 const augmented=x.profile==='framed'||x.profile==='single', engine=augmented?runFive:runLong;
 const plan=augmented?{config:{...engine.base,track:1,frame:x.profile},effects:[]}:Calibration.plan({...runLong.base,...runLong.cases[x.key]},x.profile,verified);
 require(JSON.stringify(plan.config)===JSON.stringify(x.config)&&JSON.stringify(plan.effects)===JSON.stringify(x.effects));
 const small=engine(plan.config,plan.effects,1200),full=engine(plan.config,plan.effects,12000);
 require(runLong.verifyPrefix(small,full)&&runLong.close(small).net===x.century.net&&runLong.close(full).net===x.millennium.net);
 return [small,full]
}
const digest=async rows=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(runLong.csv(rows))))].map(x=>x.toString(16).padStart(2,'0')).join('');
function outcome(){
 q('check').dataset.state=verifiedState;
 q('check').textContent=tr(({ok:'1,200 identical months · Both CSV hashes match.|1 200 mois identiques · Les deux empreintes CSV concordent.',pending:'1,200 identical months · Checking both files…|1 200 mois identiques · Vérification des deux fichiers…',offline:'Identical first century. File hashes unavailable in this browser.|Premier siècle identique. Empreintes indisponibles dans ce navigateur.',error:'Mismatch. Do not use this run.|Écart détecté. Ne pas utiliser cette simulation.'})[verifiedState]);
 q('save').disabled=verifiedState!=='ok'
}
async function run(){
 const turn=++token,x=selected();verifiedState='pending';
 try{
  [brief,current]=compute(x);
  if(!ref)ref=Object.fromEntries(Object.keys(names).map(k=>[k,current.map(r=>r[k])]));
  window.jointAtlas={prefix:brief,rows:current,names:D.labels,selected:x.name,change:id=>{path.value=id;run()}};
  window.dispatchEvent(new Event('jointScenario'));
  outcome();view();
  if(!globalThis.crypto?.subtle){verifiedState='offline';outcome();return}
  const a=await digest(brief),b=await digest(current);
  if(turn!==token)return;require(a===x.short&&b===x.full);verifiedState='ok';outcome()
 }catch(err){if(turn!==token)return;verifiedState='error';outcome();console.error(err)}
}
const add=(parent,n,v)=>{let block=document.createElement('div'),k=document.createElement('span'),s=document.createElement('b');k.textContent=n;s.textContent=v;block.append(k,s);parent.append(block)};
function paint(){
 if(!current)return;
 const a=current[idx],v=item.value;
 q('date').value=a.date;dial.value=idx;dial.setAttribute('aria-valuetext',a.date);
 q('back').disabled=idx===0;q('next').disabled=idx===+end.value-1;
 q('title').textContent=a.date+'   /   '+tr(names[v]);q('read').textContent=fmt(a[v]);
 const badge=q('badge');badge.dataset.state=a.verified;badge.textContent=a.frameBlocked?tr('Size refusal · both channels stop|Refus de taille · arrêt des deux voies'):a.verified?tr('Verification available|Vérification disponible'):tr('Service unavailable|Service indisponible');
 const ms=q('metrics');ms.replaceChildren();for(const k of ['accepted','onchain','capex','securityUSD','n','q'])add(ms,tr(names[k]),fmt(a[k]));
 const s=q('mark');if(s){let px=idx/(+end.value-1)*100+'%';s.setAttribute('x1',px);s.setAttribute('x2',px)}
 q('plot').setAttribute('aria-label',q('title').textContent+' · '+fmt(a[v])+' · F2 '+fmt(ref[v][idx]))
}
function chart(){
 if(!current)return;
 const n=+end.value,key=item.value,same=path.value===primary,svg=q('plot'),w=svg.clientWidth||340,h=svg.clientHeight||208;
 let lo=0,hi=0;
 for(let j=0;j<n;j++){lo=Math.min(lo,current[j][key],ref[key][j]);hi=Math.max(hi,current[j][key],ref[key][j])}
 const H=hi-lo||1,Y=u=>6+(hi-u)*(h-14)/H;
 let d='',r='';for(let j=0;j<n;j++){const x=(w*j/(n-1)).toFixed(2)+',';d+=x+Y(current[j][key]).toFixed(2)+' ';if(!same)r+=x+Y(ref[key][j]).toFixed(2)+' '}
 svg.setAttribute('viewBox',[0,0,w,h].join(' '));svg.innerHTML='<path stroke="#8a7093" d="M0 '+Y(0)+' H'+w+'"/><polygon fill="#e8b5701c" points="0,'+Y(0)+' '+d+w+','+Y(0)+'"/><polyline fill="none" points="'+d+'" stroke="#fac780" stroke-width="1.6"/>'+(same?'':'<polyline fill="none" points="'+r+'" stroke="#cfacff" stroke-dasharray="5 6" stroke-width="1.4"/>')+'<line id="j-mark" stroke="#fff" y1="0" y2="'+h+'"/>';
 q('key').replaceChildren();for(const label of [tr(D.labels[path.value]),same?'':tr('Dashed · F2|Tirets · F2')]){let x=document.createElement('span');x.textContent=label;q('key').append(x)}
 q('scale').replaceChildren();for(const text of ['2027',tr('Vertical range · |Échelle verticale · ')+fmt(lo)+' … '+fmt(hi),n===1200?'2126':'3026']){let e=document.createElement('span');e.textContent=text;q('scale').append(e)}
 paint()
}
function jump(n){idx=Math.min(+end.value-1,Math.max(n,0));paint()}
function view(){
 if(!current)return;
 const n=+end.value,x=selected(),z=n===1200?brief:current,last=z.at(-1);
 dial.max=n-1;q('date').max=last.date;idx=Math.min(idx,n-1);
 q('story').textContent=tr(D.stories[x.profile])+(x.key==='fast'?'':' '+tr(D.labels[x.name])+'.');
 q('hashes').replaceChildren();for(const [k,h] of [['CENTURY Ω',x.short],['MILLENNIUM Ω',x.full]]){let code=document.createElement('code');code.textContent=h;q('hashes').append(document.createTextNode(k+' · SHA-256'),code)}
 const j=q('jumps');j.replaceChildren();for(let [m,t] of [[0,'2027'],[6,'07 · 2027'],[36,'2030'],[107,'12 · 2035'],[1199,'12 · 2126'],[1200,'01 · 2127'],[11999,'12 · 3026']]){
  if(m>=n)continue;
  let b=document.createElement('button');b.textContent=t;b.onclick=()=>jump(m);j.append(b)
 }
 q('aggregate').textContent=tr('Whole period · |Période complète · ')+z[0].date+' — '+last.date;
 q('endpoint').textContent=tr('Refund at closing · |Remboursement final · ')+fmt(runLong.close(z).buyerRefund)+tr(' US$| $ US');
 const total=q('out');total.replaceChildren();
 for(let [k,t] of [['net','Net · US$|Résultat net · $ US'],['alphaNet','ALPHA · US$'],['verified','Service months|Mois de service'],['accepted',names.accepted],['onchain',names.onchain],['securityUSD',names.securityUSD]])add(total,tr(t),fmt(z.reduce((s,r)=>s+BigInt(r[k]),0n)));
 add(total,tr('Months with accepted work|Mois avec travaux acceptés'),fmt(z.filter(r=>r.accepted>0).length));
 add(total,tr(names.stored),fmt(z.reduce((s,r)=>s+BigInt(r.stored),0n)));
 add(total,tr(names.blocks),fmt(z.reduce((s,r)=>s+BigInt(r.blocks),0n)));
 chart();outcome()
}
function language(){
 choice(path,D.labels,path.value||primary);choice(item,names,item.value||'onchain');q('back').setAttribute('aria-label',tr('Previous month|Mois précédent'));q('next').setAttribute('aria-label',tr('Next month|Mois suivant'));dial.setAttribute('aria-label',tr('Month|Mois'));view()
}
q('save').onclick=()=>{
 if(verifiedState!=='ok')return;
 const u=URL.createObjectURL(new Blob([runLong.csv(+end.value===1200?brief:current)],{type:'text/csv'})),a=document.createElement('a');
 a.href=u;a.download=path.value+'-'+end.value+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),30000)
};
for(const btn of document.querySelectorAll('[data-frame-case]'))btn.onclick=()=>{path.value=btn.dataset.frameCase;idx=107;run()};
path.onchange=run;end.onchange=view;item.onchange=chart;
q('plot').onclick=e=>jump(Math.round((e.clientX-e.currentTarget.getBoundingClientRect().left)/e.currentTarget.clientWidth*(+end.value-1)));
q('back').onclick=()=>jump(idx-1);q('next').onclick=()=>jump(idx+1);dial.oninput=()=>jump(+dial.value);
q('date').onchange=()=>{let s=q('date').value;if(/^\d{4}-(0[1-9]|1[0-2])$/.test(s))jump((+s.slice(0,4)-2027)*12+Number(s.slice(5))-1);else paint()};
if(location.hash==='#century')end.value='1200';
$('lang').addEventListener('click',language);
new ResizeObserver(chart).observe(q('plot'));
language();run()
})();