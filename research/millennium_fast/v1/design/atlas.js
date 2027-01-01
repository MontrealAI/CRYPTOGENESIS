'use strict';
const $=id=>document.getElementById(id);
let fr=document.documentElement.lang.startsWith('fr'), key='fast', compare='slow', t=47, span=120, metric='accepted', dataset, reasons, range, frame='';
const lang=()=>fr?'fr-CA':'en-CA', tr=s=>s.split('|')[+fr]??s.split('|')[0], put=(id,s)=>$(id).textContent=s;
const fmt=n=>n==null?'—':n.toLocaleString(lang()), sci=n=>n.toLocaleString(lang(),{notation:'scientific',maximumFractionDigits:3});
const naming={
 fast:'Fast takeoff|Décollage rapide',earlier:'Earlier takeoff|Décollage hâtif',slow:'Slower progress|Progrès plus lents',noASI:'Stalled at AGI|Sans superintelligence',interrupted:'Repeated disruptions|Interruptions répétées',abundant:'Abundance|Abondance',decline:'Contraction|Contraction',correlated:'Shared failures|Défaillances communes',loss:'Archive lost|Archives perdues',empty:'Zero demand|Demande nulle'};
const desc={
 fast:'AGI in July 2027 and ASI in January 2030 are hypotheses. Capability must still be funded, built and tested.|Les dates de juillet 2027 et de janvier 2030 sont hypothétiques. Chaque capacité doit être financée, mise en service et éprouvée.',
 earlier:'AGI in February 2027, ASI in March 2028 and faster research after the first century.|Intelligence générale en février 2027, superintelligence en mars 2028, puis accélération de la recherche après le premier siècle.',
 slow:'AGI in 2033 and ASI in 2046. Slower research after 2126.|Intelligence générale en 2033, superintelligence en 2046. Recherche plus lente après 2126.',
 noASI:'General intelligence arrives in 2027. Superintelligence never arrives and later scientific progress stalls.|L’intelligence générale arrive en 2027. La superintelligence ne se manifeste jamais et la recherche stagne ensuite.',
 interrupted:'An early capability setback is followed by a decade of disruption in each later century.|Un recul initial des capacités précède une décennie de perturbations par siècle après 2126.',
 abundant:'Faster research, more ore and a larger spending allowance draw down finite buyer funds sooner.|La recherche plus rapide, le minerai plus abondant et les budgets plus élevés accélèrent les dépenses des acheteurs.',
 decline:'Contracting opportunities and higher resource costs constrain paid production.|Le recul des débouchés et la hausse du coût des ressources limitent la production rémunérée.',
 correlated:'Common dependencies increase the risk of selecting an unsafe committee. More seats may be needed.|Les dépendances communes accroissent le risque de former un comité inadéquat. Il peut falloir plus de sièges.',
 loss:'Identical to FAST until the loss in 2287. Without recovery, new settlement stops permanently.|Même trajectoire que le scénario rapide jusqu’à la perte de 2287. Sans rétablissement, les règlements cessent définitivement.',
 empty:'No customers buy anything. Security draws down the original endowment.|Aucun client n’achète. Les dépenses de sécurité réduisent la dotation initiale.'};
const names={
 accepted:'Accepted jobs|Prestations acceptées',onchain:'Settled on chain|Règlements sur chaîne',opportunity:'Potential orders|Commandes potentielles',willing:'Funded demand|Demande financée',collections:'Gross collections|Encaissements bruts',opex:'Operating costs|Charges d’exploitation',capex:'Investment|Investissement',net:'Monthly net|Résultat net mensuel',cum:'Cumulative net|Résultat net cumulatif',annual:'Net since January|Résultat depuis janvier',ttm:'Trailing net|Résultat mobile',chainNet:'Net on chain|Résultat net sur chaîne',alphaNet:'Retained by ALPHA|Part conservée par ALPHA',cash:'Liquidity|Liquidités',escrow:'Disputes reserved|Litiges provisionnés',beneficiaryUSD:'Buyer savings|Économies des clients',intelligence:'Productive intelligence|Intelligence productive',compute:'Compute stock|Capacité de calcul',knowledge:'Knowledge stock|Acquis techniques',plants:'Production plants|Installations',kWh:'Energy used|Énergie consommée',kg:'Material used|Matières consommées',orbitW:'Orbital power|Puissance en orbite',transactions:'Transactions|Transactions',txCap:'Transaction capacity|Capacité de traitement',blocks:'Blocks|Blocs',securityNeed:'Security required|Sécurité requise',securityUSD:'Security funded|Sécurité financée',owners:'Independent controllers|Entités de contrôle distinctes',n:'Committee seats|Sièges au comité',q:'Quorum|Quorum',gov:'Governor seats filled|Sièges de gouverneur occupés',verified:'Verified service|Service vérifié',edition:'Technical edition|Édition technique',disputed:'Disputed jobs|Prestations contestées',rights:'Rights capacity|Capacité liée aux droits',review:'Review capacity|Capacité d’évaluation',budget:'Buyer budget|Budget des acheteurs',agiNet:'Cumulative AGI net|Résultat cumulatif en phase générale',energy:'Energy capacity index|Indice de capacité énergétique'};
const money='budget collections opex capex net cum annual ttm chainNet alphaNet cash escrow beneficiaryUSD securityUSD securityNeed agiNet'.split(' ');
const unit=k=>money.includes(k)?tr('US$|$ US'):({kWh:'kWh',kg:'kg',orbitW:'W',verified:'0 / 1',intelligence:tr('index|indice'),compute:tr('units|unités')})[k]||'';
const limits={compute:'computing power|calcul',customers:'buyers|acheteurs',plant:'plants|installations',energy:'energy|énergie',outage:'outage|interruption',throughput:'network capacity|capacité du réseau',materials:'materials|matières',risk:'committee risk|risque lié au comité',robots:'robotics|robotique',evaluation:'review or authority|évaluation ou autorité',freight:'transport|transport',rights:'rights|droits',margin:'unit margin|marge unitaire',liquidity:'liquidity|liquidités',tokens:'atom balance|solde en atomes',security:'security|sécurité'};
const events={
 AGI:'General intelligence is assumed to arrive.|L’arrivée de l’intelligence générale est postulée.',ASI:'Superintelligence is assumed to arrive.|La superintelligence fait son entrée par hypothèse.',
 'site-loss':'A site fails. Settlement pauses.|Un site tombe en panne. Le règlement est suspendu.',
 'archive-restored':'The archive is restored. The existing balances carry forward.|Les archives sont rétablies. Les soldes antérieurs sont repris.',
 'device-restored':'Access returns after device loss.|L’accès est rétabli après la perte d’un appareil.',
 'device-recovery':'Device recovery is assumed.|Le rétablissement de l’accès est supposé.',
 'validator-fenced':'A departing validator loses authority before replacement.|Le validateur sortant perd son autorité avant son remplacement.',
 'evaluator-replaced':'A successor takes over verification.|Un successeur reprend la vérification.',
 'unauthorized-refused':'An unauthorized proposal is declined.|Une proposition non autorisée est refusée.',
 'succession-assumed':'Lawful succession is an explicit assumption.|La légitimité de la succession est une hypothèse explicite.',
 delegation:'The Founder delegates to four Governors.|Le fondateur délègue des pouvoirs à quatre gouverneurs.',
 'two-vacancies':'Two seats fall vacant. The roster alone cannot authorize a decision.|Deux sièges deviennent vacants. La composition du groupe ne suffit pas pour décider.',
 'one-repair-one-away':'One vacancy is filled. One voter is still absent.|Un siège est pourvu. Une personne manque toujours au vote.',
 'fresh-vote':'A new vote follows restoration.|Un nouveau vote suit le rétablissement.',
 'compatible-upgrade':'A compatible technical upgrade is approved in the model.|Le modèle autorise une mise à niveau compatible.',
 rollover:'CENTURY ends. Its last escrow is refunded exactly once.|Le siècle se termine. Le dernier dépôt en litige est remboursé une seule fois.',
 'orbit-window':'Orbital construction can now compete for funds.|Les projets orbitaux peuvent désormais solliciter un financement.',
 partition:'A partition makes the committee risk unacceptable for three months.|Une partition rend le risque du comité inacceptable pendant trois mois.',
 'robotics-shock':'A year of reduced robotic capacity begins.|La capacité robotique diminue pour un an.',
 'archive-loss':'An archive provider fails. Advance six months to check recovery.|Un fournisseur d’archives tombe en panne. Avancez de six mois pour vérifier la reprise.',
 'materials-shock':'Material supply tightens for five years.|L’approvisionnement en matières se resserre pour cinq ans.',
 'evaluator-loss':'Independent review stops for a year.|L’évaluation indépendante cesse pendant un an.',
 'technology-break':'A change in technology interrupts service for two years.|Un changement technologique interrompt le service pendant deux ans.',
 'grid-shock':'A decade of reduced grid power begins.|La puissance du réseau électrique diminue pour dix ans.',
 'diversion-refused':'A simulated diversion of funds is refused.|Un détournement de fonds simulé est refusé.',
 'proof-renewal':'The model charges for proof renewal and assumes compatibility.|Le modèle facture le renouvellement des preuves et suppose la compatibilité.',
 'roster-repaired':'The seats are restored. A fresh vote is still required.|Les sièges sont pourvus. Un nouveau vote demeure nécessaire.',
 'proof-refused':'A failed project incurs costs without adding capacity.|Un projet refusé entraîne des coûts sans accroître la capacité.',
 'capability-proved':'A qualified capability enters service.|Une capacité validée entre en service.',
 'orbit-online':'The first funded orbital equipment enters service.|Les premières installations orbitales financées entrent en service.'};
const note={
 onchain:'Accepted instructions only. One instruction conveys 1,000 modeled atoms plus a separate nine-atom fee.|Instructions acceptées seulement. Chacune transfère 1 000 atomes simulés et comporte des frais distincts de neuf atomes.',
 accepted:'Work approved after both delivery routes. Rejected work costs money too.|Prestations acceptées par les deux voies. Les refus entraînent aussi des coûts.',
 opportunity:'Unfunded possibilities cannot be collected as income.|Une possibilité sans financement ne peut être encaissée.',
 beneficiaryUSD:'Accepted jobs times the saving against the rival quote. A proxy, excluded from net income.|Écart de prix avec l’offre concurrente multiplié par les prestations acceptées. Ce montant indicatif est exclu du résultat net.',
 chainNet:'On-chain receipts less admitted costs, overhead and allocated investment. This overlaps ALPHA’s share.|Encaissements sur chaîne moins coûts admis, frais généraux et investissements imputés. Cette mesure recoupe la part d’ALPHA.',
 ttm:'Rolling sum of up to 12 monthly net amounts, including the selected month.|Somme mobile des résultats mensuels des douze derniers mois au maximum, mois choisi compris.',
 gov:'Occupied seats do not determine present voting capacity.|Les sièges occupés ne suffisent pas à établir la capacité de voter.',
 verified:'One indicates available funded verification. Other bottlenecks can still prevent production.|La valeur 1 indique que la vérification est disponible et financée. D’autres contraintes peuvent limiter la production.',
 kWh:'Modeled work and construction from 2127. No physical conversion of the earlier index.|Travaux et construction simulés dès 2127. L’indice antérieur n’est pas converti en unités physiques.',
 orbitW:'Installed electrical rating, independent of the physical thought experiment below.|Puissance électrique nominale installée, distincte du calcul physique ci-dessous.'};
function choices(id,obj,value){$(id).replaceChildren(...Object.entries(obj).map(([k,v])=>new Option(tr(v),k,false,k==value)))}
function date(i){return new Date(2027+Math.floor(i/12),i%12,1).toLocaleDateString(lang(),{month:'long',year:'numeric'})}
function translate(){
 document.documentElement.lang=fr?'fr-CA':'en';document.querySelectorAll('[data-t]').forEach(e=>e.innerHTML=tr(e.dataset.t));document.querySelectorAll('[data-alt]').forEach(e=>e.setAttribute('aria-label',tr(e.dataset.alt)));
 put('lang',fr?'English':'Français');$('lang').lang=fr?'en':'fr-CA';$('past').href='https://montrealai.github.io/CRYPTOGENESIS/governance/millennium'+(fr?'-fr':'')+'.html';
 for(const [i,s] of Object.entries({prev:'Previous month|Mois précédent',next:'Next month|Mois suivant',scrub:'Selected month|Mois choisi'}))$(i).setAttribute('aria-label',tr(s));
 choices('scenario',naming,key);choices('versus',naming,compare);choices('metric',names,metric);choices('month',Array.from({length:12},(_,i)=>new Date(2027,i,1).toLocaleDateString(lang(),{month:'long'})),t%12);
 function buttons(id,entries,fn){$(id).replaceChildren(...Object.entries(entries).map(([i,v])=>{let b=document.createElement('button');b.textContent=tr(v);b.dataset.i=i;b.onclick=()=>fn(+i);return b}))}
 buttons('jumps',{0:'2027',6:'07 · 2027',36:'2030',480:'2067',1200:'2127',1560:'2157',1920:'2187',3120:'2287',3126:'07 · 2287',3600:'2327',5040:'2447',5880:'2517',7200:'2627',8400:'2727',10440:'2897',11999:'3026'},i=>move(i));
 buttons('zoom',{120:'10 years|10 ans',1200:'100 years|100 ans',12000:'1,000 years|1 000 ans'},n=>{span=n;move(t)});stars();frame='';if(dataset)move(t)
}
function pair(k,v){return '<dl><dt>'+k+'</dt><dd>'+v+'</dd></dl>'}
function stars(){const f=10**Number($('light').value),p=f*3.828e26,a=p/1361,r=p/(.9*5.670374419e-8*300**4);
 $('physical').innerHTML=[[tr('Aperture|Surface de captage'),sci(a)+' m²'],[tr('Mass|Masse'),sci(a*14/6)+' kg'],[tr('Absorbed|Puissance absorbée'),sci(p)+' W'],[tr('Radiator|Radiateur'),sci(r)+' m²']].map(x=>pair(...x)).join('');
 put('stellarNote',tr('At the FAST peak construction order rate, the minimum build time in years is |Au rythme maximal des commandes de construction du scénario rapide, la durée minimale en années est de ')+sci(a/(6*433066))+tr('. Continuous equivalent, before lead time, retirement or financing.|. Équivalent continu, avant les délais, les mises hors service et le financement.'))}
function ratio(){if(!dataset)return;let d=dataset[key],den=$('base').value==='0'?128000000000000000000n:118618878739043000000n;put('ratioDate',date(t));put('ratio',t>=11&&d.phase[t-11]===2?sci(d.ttm[t]/Number(den)*100)+' %':tr('12 ASI months required|12 mois de superintelligence requis'));put('reference',fmt(den)+' '+tr('US$|$ US'))}
function plot(){
 const [a,b]=range,svg=$('plot'),w=svg.clientWidth||600,h=svg.clientHeight||240,xx=58,ww=w-xx-5,tag=[a,b,key,compare,metric,fr,w,h].join();
 const x=i=>xx+(i-a)*ww/(b-a);let d=dataset[key][metric];
 if(frame!==tag){
 frame=tag;const arr=Object.values(dataset).map(v=>v[metric]),top=[],bottom=[];let lo=0,hi=0;
 for(let j=a;j<=b;j++){const choices=arr.map(z=>z[j]).filter(n=>n!==null);if(choices.length){top[j]=Math.max(...choices);bottom[j]=Math.min(...choices);hi=Math.max(hi,top[j]);lo=Math.min(lo,bottom[j])}}
 if(lo===hi)hi=1;
 const y=v=>12+(hi-v)/(hi-lo)*(h-26),xy=(i,v)=>x(i).toFixed(2)+','+y(v).toFixed(2);
 let path=(z,rev=false)=>{let list=[];for(let j=a;j<=b;j++)if(z[j]!=null)list.push(xy(j,z[j]));return (rev?list.reverse():list).join(' ')};
 let s='', ticks=hi-lo===1?1:4;
 for(let i=0;i<=ticks;i++){const n=lo+(hi-lo)*i/ticks,yn=y(n),v=n.toLocaleString(lang(),{notation:Math.abs(n)>9999?'compact':'standard',maximumSignificantDigits:3});s+='<line x1="'+xx+'" x2="'+w+'" y1="'+yn+'" y2="'+yn+'" stroke="#ffffff30"/><text x="0" y="'+(yn+4)+'" fill="#c9c3d6" font-size="11">'+v+'</text>'}
 const hull=path(top);if(hull)s+='<polygon points="'+hull+' '+path(bottom,true)+'" fill="#9570c254"/><polyline fill="none" stroke="#c4a8ec" stroke-width="2" stroke-dasharray="6 5" points="'+path(dataset[compare][metric])+'"/><polyline fill="none" stroke="#f2c582" stroke-width="2" points="'+path(d)+'"/>';
 else s+='<text x="52%" y="48%" font-size="14" fill="#fff" text-anchor="middle">'+tr('Available from 2127|Données dès 2127')+'</text>';
 svg.innerHTML=s+'<line id="bar" y1="2" y2="'+(h-2)+'" stroke="#faf1d4" stroke-opacity=".8"/><circle id="point" r="5" fill="#f5cd8f" stroke="#17111c" stroke-width="2"/>';svg._y=y;
 svg.onclick=e=>move(Math.round(a+(e.clientX-svg.getBoundingClientRect().left-xx)*(b-a)/ww));
 $('years').innerHTML=[a,Math.floor((a+b)/2),b].map(j=>'<span>'+date(j)+'</span>').join('');
 }
 $('point').setAttribute('cx',x(t));$('point').setAttribute('cy',d[t]==null?-20:svg._y(d[t]));for(let k of ['x1','x2'])$('bar').setAttribute(k,x(t));
 svg.setAttribute('aria-label',tr(names[metric])+' · '+date(t)+' · '+fmt(d[t])+' '+unit(metric)+' · '+tr(naming[compare])+' '+fmt(dataset[compare][metric][t]));
}
function move(i,keep=false){
 if(!dataset)return;
 t=Math.min(11999,Math.max(0,i));let left=keep&&range?range[0]:Math.min(12000-span,Math.max(0,Math.floor((t-span/2)/12)*12));range=[left,left+span-1];
 const d=dataset[key],v=k=>d[k][t],m=metric,n=v(m),c=dataset[compare][m][t],u=unit(m);
 $('scrub').min=left;$('scrub').max=range[1];$('scrub').value=t;$('scrub').setAttribute('aria-valuetext',date(t));$('prev').disabled=t===0;$('next').disabled=t===11999;$('year').value=2027+Math.floor(t/12);$('month').value=t%12;
 document.querySelectorAll('#jumps button,#zoom button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.i===(b.parentNode.id==='zoom'?span:t)));
 put('description',tr(desc[key]));put('datetime',date(t)+'  /  '+tr(names[m]));put('readout',fmt(n)+(n==null?'':' '+u));
 put('unit',tr(naming[compare])+'  ·  '+fmt(c)+(c==null?'':' '+u));
 $('legend').innerHTML=[naming[key],naming[compare],'Range of 10 paths|Étendue des 10 scénarios'].map(k=>'<span>'+tr(k)+'</span>').join('');
 put('explain',tr(note[m]||'Monthly observations. The shaded range is a comparison across scenarios, without assigned probabilities.|Observations mensuelles. La bande compare les scénarios sans leur attribuer de probabilités.'));
 const state=tr(['Before AGI|Avant l’intelligence générale','AGI|Intelligence générale','ASI|Superintelligence'][v('phase')]);
 put('constraint',state+' · '+tr('Limit|Contrainte')+' / '+tr(limits[reasons[v('reason')]]||reasons[v('reason')]));
 const e=(d.events[t]||'').split('|').filter(k=>events[k]).map(k=>tr(events[k])).join(' ');
 put('story',e||(!v('verified')?tr('Verification is unavailable. No new work can settle.|La vérification est indisponible. Aucune nouvelle prestation ne peut être réglée.'):v('capex')?tr('Available funds pay for new capacity. Delivery must wait until commissioning.|Les fonds disponibles financent de nouvelles capacités. Il faut attendre leur mise en service.'):tr('The ledger keeps previous commitments while new orders compete for resources.|Le registre conserve les engagements antérieurs. Les nouvelles commandes se disputent les ressources.')));
 put('impact',fr?fmt(v('accepted'))+' prestations acceptées sur '+fmt(v('opportunity'))+' possibilités. Règlements sur chaîne pour '+fmt(v('onchain'))+' prestations.':fmt(v('accepted'))+' jobs accepted out of '+fmt(v('opportunity'))+' possibilities. '+fmt(v('onchain'))+' settled on chain.');
 $('facts').innerHTML=['net','capex','cash','escrow','securityUSD','txCap','n','q'].map(k=>pair(tr(names[k]),fmt(v(k))+' '+unit(k))).join('');
 $('ledger').innerHTML='<thead><tr><th>'+date(t)+'</th><th>'+tr(naming[key])+'</th><th>'+tr(naming[compare])+'</th></tr></thead><tbody>'+Object.keys(names).map(k=>'<tr><th scope="row">'+tr(names[k])+' '+unit(k)+'</th><td>'+fmt(v(k))+'</td><td>'+fmt(dataset[compare][k][t])+'</td></tr>').join('')+'</tbody>';
 ratio();plot();
}
$('lang').onclick=()=>{fr=!fr;translate()};$('base').onchange=ratio;$('light').onchange=stars;
$('scenario').onchange=e=>{key=e.target.value;if(key===compare){compare=key==='fast'?'slow':'fast';$('versus').value=compare}move(t)};
$('versus').onchange=e=>{compare=e.target.value;move(t)};
$('metric').onchange=e=>{metric=e.target.value;if(['orbitW','kWh','kg'].includes(metric)&&t<1200)move(1560);else move(t)};
$('year').onchange=e=>move((Math.max(2027,Math.min(3026,Math.floor(+e.target.value)))-2027)*12+t%12);$('month').onchange=e=>move(t-t%12+(+e.target.value));
$('scrub').oninput=e=>move(+e.target.value,true);$('next').onclick=()=>move(t+1);$('prev').onclick=()=>move(t-1);
$('loss').onclick=()=>{key='loss';compare='fast';metric='onchain';t=3126;span=120;translate();$('lab').scrollIntoView()};window.addEventListener('resize',()=>{if(dataset)plot()});
translate();
(async()=>{
 const buf=Uint8Array.from(atob($('data').textContent),c=>c.charCodeAt(0)),stream=new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'));
 const [ids,raw]=await new Response(stream).json();
 for(let d of Object.values(raw))for(let k of Object.keys(d)){if(k==='events')continue;let v=0,s=[];for(let item of d[k]){let a=Array.isArray(item),delta=a?item[0]:item,n=a?item[1]:1;for(let j=0;j<n;j++){v=delta===null?0:v+delta;s.push(delta===null?null:v)}}if(s.length!==12000)throw Error('projection');d[k]=s}
 dataset=raw;reasons=ids;move(t);$('status').hidden=true
})().catch(e=>{put('status',tr('Data unavailable. Use a current browser with gzip support.|Données indisponibles. Utilisez un navigateur récent prenant en charge gzip.'));console.error(e)});
// Inside an extracted distribution, public downloads have their canonical kit paths.
if(location.protocol==='file:'){
 for(const [name,path] of [['proof.zip','native/proof.zip'],['summary.csv','research/data/summary.csv']]){
  document.querySelector('a[href="'+name+'"]').setAttribute('href',path);
 }
}
