;(()=>{
const el=id=>document.getElementById(id),put=(id,s)=>el(id).textContent=s,html=(id,s)=>el(id).innerHTML=s;
let fr=document.documentElement.lang.startsWith('fr')||location.pathname.endsWith('/fr.html')||location.hash==='#fr',
tr=(a,b)=>fr?b:a,locale=()=>tr('en-CA','fr-CA'),format=v=>Number(v).toLocaleString(locale()),compact=n=>new Intl.NumberFormat(locale(),{notation:'compact',maximumSignificantDigits:4}).format(n),
pct=x=>x===null?'—':(100*x).toLocaleString(locale(),{maximumSignificantDigits:5})+' %',
ym=t=>(2027+floor(t/12))+'-'+String(1+t%12).padStart(2,'0'),month=t=>new Date(Date.UTC(2027,t,1)).toLocaleDateString(locale(),{year:'numeric',month:'long',timeZone:'UTC'});
const {base,cases,csv}=runLong,{floor,min,max}=Math;
const review=Calibration.contract(register,mapProof);
let H=1200,profile='measured',share=10,overhead=1,t=36,key='fast',cfg={...base},reference=runLong({...base,track:1},[],1200),zoom=false,custom=false;
let rows=runLong(Calibration.plan(cfg,profile,review).config,[],1200);

const option=(k,x)=>'<option value="'+k+'">'+x+'</option>';
const labels=()=>tr(['Fast takeoff · primary','Earlier takeoff','Gradual adoption','Development paused','No ASI','Weak demand','No demand','Price compression','24-month construction','Missing evaluator','Security shortfall','Correlated failure','Power loss','Rights suspended','Buyer atoms depleted','Common control','Individual transactions','Paired clearing','Fixed 49','All controllers','Plateau','Decline','Abundance','Zero fees','Fixed 65%','No investment','No research','Lost archives','No interruption'],
['Décollage rapide · référence','Décollage précoce','Adoption graduelle','Développement interrompu','Sans superintelligence','Demande faible','Demande nulle','Compression des prix','Chantier de 24 mois','Évaluateur absent','Sécurité sous-financée','Défaillance corrélée','Panne de courant','Droits suspendus','Solde atomique épuisé','Contrôle commun','Transactions individuelles','Compensation par paires','Comité fixe de 49','Tous les contrôleurs','Plateau','Déclin','Abondance','Sans frais','Taux fixe de 65 %','Sans investissement','Sans recherche','Archives perdues','Sans interruption']);
const metrics=()=>({net:tr('Monthly net · USD','Valeur nette mensuelle · $ US'),cum:tr('Cumulative net · USD','Cumul net · $ US'),agiRatio:tr('AGI · cumulative share','IAG · part cumulative'),asiRatio:tr('ASI · trailing share','SIA · part sur 12 mois'),accepted:tr('Accepted outcomes','Résultats acceptés'),transactions:tr('Transactions','Transactions'),owners:tr('Independent controllers','Contrôleurs indépendants'),n:tr('Committee size','Taille du comité'),securityUSD:tr('Security costs · USD','Coût de la sécurité · $ US'),backlog:tr('Requests waiting','Demandes en attente'),cash:tr('ALPHA cash · USD','Trésorerie ALPHA · $ US')});
const setting=()=>({agi:tr('AGI month','Mois de l’IAG'),asi:tr('ASI month','Mois de la SIA'),demand:tr('Demand · %','Demande · %'),price:tr('Price · %','Prix · %'),lag:tr('Build · months','Chantier · mois'),batch:tr('Batch size','Taille des lots'),reinvest:tr('Reinvest · %','Réinvestir · %'),power:tr('Power · %','Énergie · %')});
%%OBS%%
function fields(){
 html('settings',Object.entries(setting()).map(([k,v],j)=>'<label>'+v+'<input id="s'+k+'" required type="'+(j<2?'month':'number')+'" min="'+['2027-01','2027-02',0,20,1,1,0,0][j]+'" max="'+['2126-12','3027-01',150,125,60,4096,100,150][j]+'" value="'+(j<2?ym(cfg[k]):cfg[k])+'"></label>').join(''));
 put('error','');
}
function language(){
 document.documentElement.lang=tr('en','fr-CA');
 put('lang',tr('Français','English'));put('navEvidence',tr('Evidence & reports','Preuves et rapports'));put('eyebrow',tr('A model century   /   2027 – 2127','Un siècle simulé   /   2027 – 2127'));
 put('intro',tr('A customer accepts a piece of work. What must happen before its proceeds can finance the next invention?','Un client accepte le travail livré. À quelles conditions les recettes pourront-elles financer la prochaine invention?'));
 put('backYear',tr('− 1 yr','− 1 an'));put('nextYear',tr('+ 1 yr','+ 1 an'));put('prev',tr('− 1 mo','− 1 mois'));put('next',tr('+ 1 mo','+ 1 mois'));
 html('scenario',Object.keys(cases).map((k,i)=>option(k,labels()[i])).join(''));el('scenario').value=key;
 let m=el('metric').value||'net';html('metric',Object.entries(metrics()).map(([k,n])=>option(k,n)).join(''));el('metric').value=m;
 put('assumeTitle',tr('Change the assumptions','Modifier les hypothèses'));fields();
 put('explain',tr('Values are relative to the scenario equations. Dates must be ordered. January 2127 excludes ASI from the run. Editing switches to the liquidity-aware investment rule.','Les pourcentages modulent les paramètres du modèle. L’IAG précède la SIA. Choisir janvier 2127 pour exclure la SIA. Toute modification active la règle de réinvestissement selon les liquidités.'));
 put('apply',tr('Recalculate','Recalculer'));put('reset',tr('Restore preset','Rétablir le scénario'));
 put('curves',tr('A century in perspective','Le siècle en perspective'));put('path',tr('From order to receipt','De la commande au reçu'));
 put('memory',tr('Continuity exercise','Exercice de continuité'));put('story',tr('When a site disappears','Quand un site disparaît'));
 put('history',tr('In January 2067 the primary network stops for one month. Rebuild from the same history or choose Lost archives to see the cost of a failed recovery.','En janvier 2067, le réseau de référence s’arrête pendant un mois. Reprenez le même historique ou choisissez Archives perdues pour mesurer le coût d’un échec.'));
 put('assess',tr('Where value goes','La répartition de la valeur'));put('auditTitle',tr('Evidence and boundaries','Portée des preuves'));put('mathTitle',tr('How the model works','Fonctionnement du modèle'));
 html('audit',tr('<p>The USD flows and validator populations are conditional simulations. A separate, valueless TEST experiment samples the monthly ledger. No million-peer deployment, token price, public payments or commercial receipts are claimed.</p><p>R3.18 remains under review. All 163 formal operational cases remain on HOLD. Earlier CENTURY and MILLENNIUM histories demonstrate signed continuity under laboratory conditions.</p>','<p>Les flux en dollars américains et le nombre de validateurs sont simulés. Un essai distinct, en TEST sans valeur, échantillonne le registre mensuel. Ces données ne prouvent ni un déploiement à un million de pairs ni des encaissements réels. Aucun prix du SOV ni paiement public.</p><p>La révision R3.18 reste à l’étude. Les 163 cas opérationnels demeurent en attente. CENTURY et MILLENNIUM démontrent la continuité d’historiques signés en laboratoire.</p>'));
 html('math',tr('<p>The AGI measure accumulates net value from AGI until ASI against US$15 × 10¹⁵. The ASI measure uses twelve complete ASI months against US$128 × 10¹⁸ per year. The scales are hypothetical. No exchange rate connects USD and SOV.</p><p>Demand, rights, plant, energy, materials, evaluators, cash and service capacity limit production. The 80% channel preference is fixed. Every accepted on-chain job moves 1,000 atoms plus its separate fee. All prices and volumes are assumptions. Net deducts operating costs and capital paid. Escrow never finances growth.</p>','<p>Pour l’IAG, la valeur nette s’accumule jusqu’à la SIA et se compare à 15 × 10¹⁵ $ US. Pour la SIA, douze mois complets se comparent à 128 × 10¹⁸ $ US par an. Ces repères sont hypothétiques. Aucun taux de change ne relie le dollar au SOV.</p><p>Demande, droits, installations, énergie, matières, évaluation, trésorerie et capacité de règlement limitent la production. La préférence pour la chaîne est fixée à 80 %. Chaque résultat accepté sur la chaîne déplace 1 000 unités atomiques, plus les frais. La valeur nette déduit exploitation et investissements payés. Les fonds en litige restent séparés.</p>'));
 put('eTitle',tr('Reproduce the experiment','Reproduire l’expérience'));put('eDesc',tr('The original reports document F0. Read the Observatory supplement for F2 and the transfer tests. Calculations run on this device. Keep the downloads together for offline links.','Les rapports initiaux décrivent F0. Le supplément présente F2 et les essais de transfert. Les calculs sont locaux. Conservez les fichiers dans le même dossier pour les liens hors ligne.'));
 put('export',tr('Export this run · CSV','Exporter ce parcours · CSV'));
 el('audit').insertAdjacentHTML('beforeend',tr('<p>33 certified TEST blocks · 33 witnessed checkpoints · 6 sample purchases. An independent verifier accepted 806 signature components and refused all 806 changed copies. The projected 115-seat committee exceeds the inherited frame. Its operating status remains on hold.</p>','<p>33 blocs TEST certifiés, 33 points de contrôle attestés et 6 achats témoins. Une vérification indépendante a validé 806 composantes de signature et rejeté les 806 copies modifiées. Le certificat projeté pour 115 sièges dépasse la taille de trame admise. Sa mise en service reste en attente.</p>'));
 const prefix='https://montrealai.github.io/CRYPTOGENESIS/governance/';
 html('sources','<a href="'+prefix+tr('index','fr')+'.html">CENTURY Ω</a> · <a href="'+prefix+tr('millennium','millennium-fr')+'.html">MILLENNIUM Ω</a> · <a href="'+prefix+tr('committee','committee-fr')+'.html">COMMITTEE Ω</a> · <a href="https://github.com/MontrealAI/CRYPTOGENESIS/pull/439">FAST TAKEOFF Ω</a> · <a href="https://github.com/MontrealAI/CRYPTOGENESIS/pull/449">TOKENOGENESIS Ω</a>');
 put('motto',tr('One Genesis. One Constitution. Infinite Evolution.','Une seule Genèse. Une seule Constitution. Une évolution infinie.'));
 configure();impact();draw()
}
function chart(){
 const m=el('metric').value,ratio=m.endsWith('Ratio'),show=v=>v==null?'—':ratio?pct(v):compact(v);
 let start=zoom?Math.min(H-120,Math.max(0,t-60)):0,end=zoom?start+119:H-1;
 const s=el('chart'),w=Math.max(210,s.clientWidth),h=s.clientHeight,bottom=h-33,left=w<520?5:10;
 const values=[rows,reference].flatMap(a=>a.slice(start,end+1).map(r=>r[m]).filter(v=>v!=null));
 const low=Math.min(0,...values),high=Math.max(0,...values)||1,x=j=>left+(w-left-5)*(j-start)/(end-start),y=v=>bottom-(bottom-30)*(v-low)/(high-low);
 let a='';const line=(u,v,d,e,col,dash='')=>'<line x1="'+u+'" y1="'+v+'" x2="'+d+'" y2="'+e+'" stroke="'+col+'" stroke-dasharray="'+dash+'"/>';
 const txt=(x,y,str,anchor='start')=>'<text x="'+x+'" y="'+y+'" fill="#d9cbe8" font-size="12" text-anchor="'+anchor+'">'+str+'</text>';
 for(let i=0;i<=4;i++){let v=low+i*(high-low)/4;a+=line(left,y(v),w,y(v),'#4e415d')}
 a+=txt(left,18,show(high))+txt(w-5,18,show(low),'end');
 const tick=w<500?2:5;
 for(let i=0;i<=tick;i++){let j=Math.round(start+(end-start)*i/tick);a+=txt(x(j),h-6,zoom?ym(j):ym(j).slice(0,4),i===0?'start':i===tick?'end':'middle')}
 for(let j of [rows[0].agiMonth,rows[0].asiMonth])if(j>=start&&j<=end)a+=line(x(j),27,x(j),bottom,'#d3a8f9','4 5');
 for(let [arr,col,width,dash] of [[reference,'#c5a4ff',3,'5 4'],[rows,'#ffd882',2,'']]){
  let d='';const step=Math.max(1,Math.floor((end-start)/(w*2)));
  for(let j=start;j<=end;j+=step){
   let lo=null,hi=null;
   for(let k=j;k<=Math.min(end,j+step-1);k++)if(arr[k][m]!=null){
    if(lo===null||arr[k][m]<arr[lo][m])lo=k;
    if(hi===null||arr[k][m]>=arr[hi][m])hi=k;
   }
   if(lo!==null)for(let k of (lo===hi?[lo]:[Math.min(lo,hi),Math.max(lo,hi)]))d+=(d?' L':'M')+x(k).toFixed(2)+' '+y(arr[k][m]).toFixed(2);
  }
  if(d)a+='<path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="'+width+'" stroke-dasharray="'+dash+'"/>';
 }
 const v=rows[t][m];a+=line(x(t),26,x(t),bottom,'#fff');if(v!=null)a+='<circle r="5" fill="#fff" cx="'+x(t)+'" cy="'+y(v)+'"/>';
 s.innerHTML=a;s.setAttribute('aria-label',metrics()[m]+' · '+month(t)+' · '+show(v));s.onclick=e=>setTime(start+Math.round((e.clientX-s.getBoundingClientRect().left-left)/(w-left-5)*(end-start)));
 put('zoom',zoom?tr('Full horizon','Horizon complet'):tr('Zoom · 10 years','Zoom · 10 ans'));
 html('legend','<span style="color:#ffd882">━ '+tr('Selected','Sélection')+'</span>　<span style="color:#c5a4ff">┄ '+tr('Original FAST','FAST initial')+'</span>');
 put('value',v==null?'—':ratio?pct(v):format(v));put('compare',tr('Original FAST','FAST initial')+' · '+show(reference[t][m]));
 put('caption',tr('Select a point or move the month slider. Vertical dashes mark AGI and ASI. Top labels give the scale maximum and minimum.','Choisissez un point ou déplacez le curseur. Les traits verticaux indiquent l’IAG et la SIA. Le maximum et le minimum figurent en haut.')+(m==='asiRatio'?tr(' Needs 12 complete ASI months.',' Il faut 12 mois complets de SIA.'):''));
}
function draw(){
 const r=rows[t],z=rows[H-1],fmt=compact;
 el('time').value=t;el('time').setAttribute('aria-valuetext',month(t));put('date',month(t));put('phase',(custom?tr('Custom','Personnalisé'):tr('Simulation','Simulation'))+'  /  '+tr(['Before AGI','AGI','ASI'],['Avant l’IAG','IAG','SIA'])[r.phase]);
 function jumps(id,a){el(id).replaceChildren();for(let [j,label] of a)if(j<H){let b=document.createElement('button');b.textContent=label+' · '+ym(j);b.onclick=()=>setTime(j);el(id).append(b)}}
 jumps('timeline',[[0,tr('Start','Début')],[rows[0].agiMonth,tr('AGI','IAG')],[rows[0].asiMonth,tr('ASI','SIA')],[407,tr('Legacy horizon','Horizon initial')],...(H>1200?[[1200,tr('Seam','Jonction')]]:[]),[H-1,tr('Close','Clôture')]]);
 const milestones={'device-restored':['Device restored','Appareil rétabli'],'site-loss':['Loss','Perte'],'archive-restored':['Recovery','Reprise'],'one-repair-one-away':['Seat restored','Siège rétabli'],'succession-assumed':['Succession','Relève'],'evaluator-replaced':['New evaluator','Nouvel évaluateur'],'delegation':['Delegation','Délégation'],'fresh-vote':['Fresh vote','Nouveau vote'],'two-vacancies':['Vacancies','Vacances'],'unauthorized-refused':['Act refused','Acte refusé'],'validator-fenced':['Validator replaced','Validateur remplacé'],'compatible-upgrade':['Upgrade','Mise à niveau']};
 const entries=rows.filter(u=>u.event).flatMap(u=>u.event.split('|').filter(k=>k in milestones).map(k=>[u.t,tr(...milestones[k])]));
 jumps('events',entries.filter(([j])=>!rows[j].event.includes('compatible-upgrade')||j===entries.find(([i])=>rows[i].event.includes('compatible-upgrade'))?.[0]));
 const now=entries.filter(e=>e[0]===t).map(e=>e[1]).join(' · ');
 if(now)el('cause').textContent+='  '+now+'.';
 const cards=(id,list)=>html(id,list.map(([a,b])=>'<article><span>'+a+'</span><div class="numeric">'+b+'</div></article>').join(''));
 cards('stats',[[tr('Accepted','Acceptés'),fmt(r.accepted)],[tr('Net · USD','Net · $ US'),fmt(r.net)],[tr('Transactions','Transactions'),fmt(r.transactions)],[tr('Quorum / seats','Quorum / sièges'),r.q+' / '+r.n]]);
 const names={energy:['energy','énergie'],plant:['plant','installations'],materials:['materials','matières'],customers:['demand','demande'],rights:['rights','droits'],liquidity:['cash','liquidités'],evaluation:['evaluation','évaluation'],margin:['unit margin','marge unitaire'],security:['security funding','financement de la sécurité'],throughput:['network capacity','capacité du réseau'],outage:['service interrupted','service interrompu'],risk:['risk ceiling','plafond de risque'],tokens:['buyer balance','solde des acheteurs'],compute:['compute','calcul']};
 put('cause',tr('Binding limit · ','Contrainte active · ')+(r.frameBlocked?tr('signature map too large or redesign pending','taille des signatures ou refonte requise'):tr(...names[r.reason]))+tr('. Customers select ','. La clientèle choisit ')+format(r.willing)+tr(' jobs. ', ' mandats. ')+format(r.attempts)+tr(' are attempted, ',' sont entrepris, ')+format(r.disputed)+tr(' enter review.',' font l’objet d’un examen.'));
 const block=(name,items)=>'<div><h3>'+name+'</h3>'+items.map(([n,v])=>'<div class="item"><span>'+n+'</span><b>'+v+'</b></div>').join('')+'</div>';
 put('monthHead',month(t)+'  /  '+tr('model USD','dollars US simulés'));
 const list=(s,keys)=>keys.map((k,i)=>[s[i],format(r[k])]);
 html('ledger',block(tr('01   Production','01   Production'),list(tr(['Potential orders','Willing customers','Plant cells','Energy slots','Evaluation slots','Retained improvements'],['Commandes possibles','Clients intéressés','Cellules de production','Capacité énergétique','Capacité d’évaluation','Améliorations conservées']),['opportunity','willing','plants','energy','review','knowledge']))+
 block(tr('02   Settlement','02   Règlement'),list(tr(['Offered on-chain','Admitted','Instructions settled','Transactions','Certified blocks','Unfilled'],['Demandes sur chaîne','Demandes admises','Instructions réglées','Transactions','Blocs certifiés','Demandes non servies']),['want','admitted','instructions','transactions','blocks','rejected']))+
 block(tr('03   Cash flow','03   Trésorerie'),list(tr(['Collections','Operating costs','Capital paid','Open disputes','Net on-chain¹','Net outside¹'],['Encaissements','Exploitation','Capital payé','Litiges en cours','Net sur chaîne¹','Net hors chaîne¹']),['collections','opex','capex','escrow','chainNet','outsideNet']))+
 block(tr('04   Continuity','04   Continuité'),list(tr(['Eligible validators','Independent groups','Required security','Funded service','Available Governors','Rule edition'],['Validateurs admissibles','Groupes indépendants','Sécurité requise','Service financé','Gouverneurs disponibles','Version des règles']),['eligible','owners','securityNeed','securityUSD','available','edition']))+
 '<div class="note">'+tr('¹ USD attributed to each channel after costs. No conversion of SOV.','¹ Dollars américains attribués à chaque canal après déduction des coûts. Aucune conversion de SOV.')+'</div>');
 const total=k=>rows.reduce((s,r)=>s+r[k],0);
 html('modelAudit','<div class="split">'+block(tr('Horizon · USD','Horizon · $ US'),[[tr('Net after investments','Net après investissements'),format(z.cum)],['ALPHA',format(total('alphaNet'))],[tr('Ecosystem','Écosystème'),format(total('ecosystem'))],[tr('Independent parties','Parties indépendantes'),format(total('participants'))]])+block(tr('At the selected month','Au mois choisi'),[[tr('AGI cumulative','IAG cumulative'),pct(r.agiRatio)],[tr('ASI · last 12 months','SIA · 12 derniers mois'),pct(r.asiRatio)],[tr('Fees · atoms','Frais · unités atomiques'),format(r.onchain*r.feeAtoms)],[tr('Service verified¹','Service vérifié¹'),r.verified?tr('Model only','Simulation'):tr('Stopped','Arrêté')]])+'</div><p class="note">'+tr('¹ Modeled service. Final refund in ','¹ Service simulé. Remboursement final en ')+month(H)+tr(' · US$',' · ')+format(z.escrow)+tr('.',' $ US.')+'</p>');
 chart()
}
function setTime(i){t=max(0,min(H-1,i));draw()}
function select(){key=el('scenario').value;calculate({...base,...cases[key]},profile,H,share,overhead);custom=false;fields();impact();draw()}
el('lang').onclick=()=>{fr=!fr;language()};el('time').oninput=e=>setTime(+e.target.value);
for(const [k,d] of Object.entries({prev:-1,next:1,backYear:-12,nextYear:12}))el(k).onclick=()=>setTime(t+d);
el('scenario').onchange=select;el('reset').onclick=select;el('metric').onchange=chart;el('zoom').onclick=()=>{zoom=!zoom;chart()};
el('apply').onclick=()=>{
 const changed={...cfg,rule:'target'};
 for(const k in setting()){let f=el('s'+k);if(!f.reportValidity())return;
 changed[k]=f.type==='month'?12*(+f.value.slice(0,4)-2027)+Number(f.value.slice(5))-1:+f.value}
 if(changed.agi>=changed.asi){put('error',tr('AGI must precede ASI.','L’IAG doit précéder la SIA.'));return}
 try{calculate(changed,profile,H,share,overhead);custom=true;put('error','');impact();draw()}catch(e){put('error',tr('Outside verified arithmetic limits.','Limites de calcul dépassées.'))}
};
el('export').onclick=()=>{let a=document.createElement('a');a.download='Frontier-'+H+'-'+profile+'-'+key+(custom?'-custom':'')+'.csv';a.href=URL.createObjectURL(new Blob([csv(rows)],{type:'text/csv'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
let checkedOnce=false;
el('liveSources').addEventListener('toggle',()=>{if(!checkedOnce&&el('liveSources').open&&location.origin==='https://montrealai.github.io'){checkedOnce=true;el('getUpdate').click()}});
window.addEventListener('resize',chart);language();
})();
