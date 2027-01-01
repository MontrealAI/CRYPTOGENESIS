(()=>{
'use strict';
const el=id=>document.getElementById(id), isFR=()=>document.documentElement.lang.startsWith('fr'), say=s=>s.split('|')[+isFR()]||s.split('|')[0];
const art=[...document.querySelectorAll('style')].flatMap(s=>s.textContent.match(/data:image\/webp;base64,[a-zA-Z0-9/+=]+/g)||[]);
const steps=[
[2027,6,1,'Who owns the record?|À qui appartient la preuve?',
'One person keeps a receipt. The laboratory can test whether the payment survives a restart. The model must still earn its first sale. July 2027 is a hypothesis about general intelligence.|Une personne conserve son reçu. Au laboratoire, on peut vérifier si le paiement survit à un redémarrage. Il reste à conclure une première vente dans le modèle. Juillet 2027 est une hypothèse sur l’intelligence générale.'],
[2030,0,0,'A faster laboratory|Un laboratoire plus rapide',
'January 2030 is the FAST hypothesis for superintelligence. An invention still needs a buyer, a working plant and a way to settle. Compare reinvestment with orders actually settled.|Le scénario rapide situe la superintelligence en janvier 2030. Il faut encore trouver preneur, disposer d’une usine et pouvoir régler la commande. Comparez les sommes réinvesties aux règlements effectués.'],
[2035,11,1,'474 bytes over the limit|474 octets de trop',
'In December 2035 the 77th approval breaks the ordinary size budget. Both sales channels rely on the same check. Try H5 and H6 on this very month. Their proof format has been demonstrated for one TEST payment.|En décembre 2035, la 77ᵉ approbation fait dépasser la taille permise. Les deux voies de vente dépendent du même contrôle. Essayez H5 et H6 pour ce mois précis. Leur format de preuve a servi à un paiement TEST.'],
[2127,0,2,'The first day of a second century|Le premier jour du deuxième siècle',
'The next generation inherits cash, disputes and plants. The shared extension keeps capacity indices. The separate physical study retires aging equipment. Compare the alternatives without adding them.|La génération suivante hérite des liquidités, des litiges et des usines. Le prolongement commun conserve les indices de capacité. L’étude physique retire les équipements vieillissants. Comparez les résultats sans les additionner.'],
[2287,6,2,'The archive goes dark|Les archives s’éteignent',
'In the separate physical study, two economies lose their archives in July 2287. Only one can prove enough history to resume. The figures below still describe the shared model.|Dans l’étude physique distincte, deux économies perdent leurs archives en juillet 2287. Une seule peut établir son historique et reprendre ses activités. Les chiffres ci-dessous relèvent toujours du modèle commun.'],
[2575,10,3,'Who pays after the last sale?|Qui paie après la dernière vente?',
'H5 last sold in September 2574. H6 continues through November 2575. Even after sales end, H6 incurs another US$24.45 trillion in modeled security spending. Cash coverage does not establish authority to spend.|H5 cesse de vendre en septembre 2574. H6 poursuit ses ventes jusqu’en novembre 2575. Ensuite, H6 consacre encore 24 449 milliards de dollars américains simulés à la sécurité. Disposer de fonds ne confère aucun droit de les dépenser.'],
[3027,11,3,'A star, and one person|Une étoile et une personne',
'At the boundary, revisit the receipt. Who could still verify it without trusting the last operator? The historical replay tests a small part of that question. Stellar industry and lasting individual sovereignty remain ambitions.|Au terme du voyage, revenez au reçu. Qui pourrait encore le vérifier sans se fier au dernier exploitant? Le rejeu historique éclaire une partie de cette question. L’industrie stellaire et la souveraineté durable de chaque personne restent des ambitions.']];
const stop=el('stops'), dial=el('travel'), routes=document.querySelectorAll('[data-route]');
const alt=['A city on the leaf of an archivist|Une ville sur la feuille de l’archiviste','A leaf preserved in violet glass|Une feuille sous un verre violet','A railway over the valley|Une voie ferrée au-dessus de la vallée','An orbital garden|Un jardin orbital'];
for(const s of steps){
 const b=document.createElement('button');b.textContent=s[0];b.onclick=()=>{dial.value=s[0];draw()};stop.append(b)
}
function draw(){
 const t=+dial.value, point=steps.filter(s=>s[0]<=t).at(-1), mo=t===point[0]?point[1]:11;
 const index=(Math.min(t,3026)-2027)*12+mo, A=window.jointAtlas;
 const frame=el('journey-frame');if(art[point[2]])frame.style.backgroundImage='url("'+art[point[2]]+'")';
 frame.setAttribute('aria-label',say(alt[point[2]]));
 const date=t===3027?say('3027 · Closing boundary|3027 · Clôture'):new Date(t,mo,1).toLocaleDateString(isFR()?'fr-CA':'en-CA',{year:'numeric',month:'long'});
 dial.setAttribute('aria-valuetext',date);el('voyage-date').textContent=date;
 el('voyage-title').textContent=say(point[3]);el('voyage-copy').textContent=say(point[4]);
 for(const b of stop.children)b.setAttribute('aria-pressed',String(+b.textContent===t));
 el('visit').href='Millennium-Gallery.html'+(isFR()?'#fr':'');el('brief').href='Briefing.html'+(isFR()?'#fr':'');
 if(!A)return;
 const r=A.rows[index];el('track').textContent=say(A.names[A.selected]).split(' · ')[0];
 for(const b of routes)b.setAttribute('aria-pressed',String(A.selected===b.dataset.route));
 const fmt=x=>Number(x).toLocaleString(isFR()?'fr-CA':'en-CA');
 el('voyage-data').textContent=el('j-check').dataset.state==='error'?say('Data mismatch|Données non concordantes'):
 r.date+' · '+fmt(r.onchain)+say(' settled on chain · US$| règlements sur chaîne · ')+fmt(r.capex)+say(' reinvested| $ US réinvestis');
 el('to-month').onclick=()=>{el('j-end').value='12000';el('j-end').onchange();el('j-at').value=index;el('j-at').oninput()};
}
dial.oninput=draw;
for(const b of routes)b.onclick=()=>window.jointAtlas.change(b.dataset.route);
for(const b of document.querySelectorAll('[data-trial]'))b.onclick=()=>{
 const p=JSON.parse(el('j-params').textContent).pairs.find(x=>x.profile===b.dataset.trial);
 window.jointAtlas.change(p.name);el('j-path').focus();el('shared').scrollIntoView()
};
el('sooner').onclick=()=>{el('f-term').value='millennium';el('f-test').value='earlier-monthly';el('f-test').onchange();el('f-test').focus();el('f-test').scrollIntoView({block:'center'})};
el('lang').addEventListener('click',draw);window.addEventListener('jointScenario',draw);
new MutationObserver(draw).observe(el('j-check'),{attributes:true,attributeFilter:['data-state']});
draw();
// On a direct visit the browser can scroll before the bilingual sections above
// the target finish expanding. Correct the initial position once, never on edits.
const fragment=location.hash;
if(fragment && performance.getEntriesByType('navigation')[0]?.type!=='back_forward'){
 const target=el(fragment.slice(1));
 if(target){
  const guard=new AbortController();
  for(const event of ['pointerdown','wheel','keydown','touchstart']){
   window.addEventListener(event,()=>guard.abort(),{passive:true,signal:guard.signal});
  }
  window.addEventListener('load',async()=>{
   await document.fonts.ready;
   requestAnimationFrame(()=>{
    if(!guard.signal.aborted && location.hash===fragment){
     target.scrollIntoView({behavior:'instant',block:'start'});
    }
    guard.abort();
   });
  },{once:true});
 }
}
})();
