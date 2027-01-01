let comparator=null;
function configure(){
 put('edition','2026.12 · 01');put('oTitle',tr('Living Frontier Observatory','Observatoire vivant de la frontière'));
 put('viewSource',tr('See the evidence ↓','Consulter les preuves ↓'));
 put('oCaption',tr('Trace the same opening century through 3027. Compare a measured constraint with the original assumptions, then explore a possible transfer of AI research.','Suivez le même premier siècle jusqu’en 3027. Comparez une contrainte mesurée aux hypothèses initiales, puis explorez un transfert possible des travaux en IA.'));
 put('oEdition',tr('Evidence or hypothesis','Preuve ou hypothèse'));put('oHorizon',tr('Horizon','Horizon'));
 html('policy',Calibration.profiles.map((k,i)=>option(k,titleProfiles()[i])).join(''));el('policy').value=profile;
 html('horizon',option(1200,tr('Century · 2127','Siècle · 2127'))+option(12000,tr('Millennium · 3027','Millénaire · 3027')));el('horizon').value=H;
 put('shareLabel',tr('Matched work · %','Travail comparable · %'));put('overheadLabel',tr('Extra time · %','Temps supplémentaire · %'));
 put('revise',tr('Run comparison','Lancer le calcul'));
 put('when',tr('F0 and F1 preserve the original economic reference. F2 tests the current format. H and Lab are conditional experiments.','F0 et F1 conservent la référence économique. F2 teste le format actuel. H et Labo sont des expériences conditionnelles.'));
 el('labControls').hidden=profile!=='lab';el('time').max=H-1;put('endYear',H===1200?'2127':'3027');
 put('eyebrow',tr('One economy   /   ','Une économie   /   ')+(H===1200?'2027 – 2127':'2027 – 3027'));
 put('spanName',H===1200?'CENTURY Ω':'MILLENNIUM Ω');
 put('apply',tr('Recalculate','Recalculer'));put('curves',tr('The path through time','La trajectoire dans le temps'));
 put('explain',tr('Select ordered dates within the first century or keep the no-ASI preset. Editing uses the cash-aware investment rule.','Choisissez des dates ordonnées au premier siècle ou conservez le scénario sans SIA. Les modifications appliquent la règle fondée sur les liquidités.'));
 archive();
}
function impact(){
 const story=profile==='v1'?tr('Frozen economic reference','Référence économique figée'):profile==='screen'?tr('Two apparent gains withdrawn','Deux gains apparents retirés'):profile==='measured'?tr('77 signatures exceed the limit','77 signatures dépassent la limite'):profile==='failure'?tr('No recovery after first refusal','Aucune reprise après le premier refus'):tr('A training result, tested as an assumption','Un résultat d’entraînement mis à l’épreuve');
 const z=rows.at(-1),r=rows[0],f=reference.at(-1),e=Calibration.plan(cfg,profile,review,share,overhead).effects;
 put('tag',titleProfiles()[Calibration.profiles.indexOf(profile)]+'   /   '+(H===1200?'100':'1 000')+tr(' years',' ans'));
 put('verdict',story);
 const first=rows.find(r=>r.frameBlocked);
 put('why',e.length?tr('Assumed compute capacity × ','Capacité de calcul présumée × ')+format(e[0].computeBps/10000)+tr(' for 36 months. Commissioning, power, customer budgets and signature format still bind.',' pendant 36 mois. Les chantiers, l’énergie, le budget de la clientèle et le format des signatures demeurent contraignants.'):
 ['v1','screen'].includes(profile)?tr('The model assumes a future compatible proof format. No independent replication justifies changing the takeoff dates.','Le modèle suppose un futur format de preuve compatible. Aucune reproduction indépendante ne justifie de modifier les dates du décollage.'):
 (first?tr('First modeled refusal in ','Premier refus simulé en ')+month(first.t)+'. ':'')+tr('The native encoder refused a 77-signature map by 474 bytes. All purchases here share a verification service. An interruption stops both channels.','La table de 77 signatures dépasse la limite de l’encodeur natif de 474 octets. Ici, tous les achats dépendent de la même vérification. Une interruption arrête les deux modes de règlement.'));
 const numbers=[[tr('AGI / ASI','IAG / SIA'),ym(r.agiMonth)+' / '+(r.asiMonth>=H?'—':ym(r.asiMonth))],[tr('Service months','Mois de service'),format(z.activeMonths)+' / '+format(H)],[tr('ALPHA retained · USD','Part ALPHA · $ US'),compact(z.cash-cfg.capital)],[tr('Settled instructions','Instructions réglées'),compact(rows.reduce((s,x)=>s+x.instructions,0))]];
 html('differences',numbers.map(([a,b])=>'<article><span>'+a+'</span><div class="numeric">'+b+'</div></article>').join(''));
 if(comparator){
  const delta=z.cum-comparator.net,change=rows.reduce((v,x)=>v+x.instructions,0)-comparator.instructions;
  const sign=x=>(x>0?'+':'')+format(x);
  put('companion',tr('Against the same economy under F2 · ','Par rapport à la même économie sous F2 · ')+sign(delta)+tr(' USD net and ',' $ US nets et ')+sign(change)+tr(' settled instructions.',' instructions réglées.'));
 }else put('companion',tr('This case grants no economic uplift from the watch records.','Ce cas n’attribue aucun gain économique aux fiches de veille.'));
 put('scope',tr('Cumulative net vs original FAST · US$','Écart net cumulé avec FAST initial · ')+format(z.cum-f.cum)+tr('. ', ' $ US. ')+tr('Signed history and economic simulation are separate. The same first 1,200 months lead into 2127.','L’historique signé et la simulation économique sont distincts. Les 1 200 premiers mois demeurent identiques jusqu’en 2127.'));
}
function calculate(c,mode,h,s,o){
 const p=Calibration.plan(c,mode,review,s,o);
 const next=runLong(p.config,p.effects,h);
 if(h===12000)runLong.verifyPrefix(runLong(p.config,p.effects,1200),next);
 if(reference.length!==h)reference=runLong({...base,track:1},[],h).map(a=>Object.fromEntries(Object.keys(metrics()).map(k=>[k,a[k]])));
 if(['failure','slight','overlap','power','lab'].includes(mode)){
  const control=runLong({...c,track:1,frame:'monthly'},[],h);
  comparator={net:control.at(-1).cum,instructions:control.reduce((s,x)=>s+x.instructions,0)};
 }else comparator=null;
 H=h;profile=mode;share=s;overhead=o;rows=next;cfg=c;t=Math.min(t,h-1);
}
el('policy').onchange=()=>{el('labControls').hidden=el('policy').value!=='lab'};
el('revise').onclick=async()=>{
 if(busy)return;
 const mode=el('policy').value,h=+el('horizon').value;
 if(mode==='lab'&&(!el('share').reportValidity()||!el('overhead').reportValidity()))return;
 busy=true;el('revise').disabled=true;put('running',tr('Calculating the shared trajectory…','Calcul de la trajectoire commune…'));
 await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
 try{
  calculate(cfg,mode,h,mode==='lab'?+el('share').value:share,mode==='lab'?+el('overhead').value:overhead);
  put('running','');language();
 }catch{put('running',tr('The calculation was refused. Previous results retained.','Calcul refusé. Les résultats précédents sont conservés.'))}
 busy=false;el('revise').disabled=false;
};
