const titleProfiles=()=>tr(
 ['F0 · Original FAST','F1 · Atlas screening','F2 · Current format stress','H1 · 1% matched work','H2 · 50% matched work','H3 · 50% + physical delays','H4 · No redesign','Lab · Set your overlap'],
 ['F0 · FAST initial','F1 · Examen de l’Atlas','F2 · Limite du format actuel','H1 · 1 % du travail','H2 · 50 % du travail','H3 · 50 % et délais matériels','H4 · Aucune refonte','Labo · Part comparable']);
const save=(name,data)=>{let a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
let lens=0, live=snapshot, message='', busy=false;
const lenses=()=>tr(['Possible Now','Unseen Advantage','Verified Invention','Laboratory'],['Dès maintenant','Avantage inédit','Invention vérifiée','Laboratoire']);
function cardsOfEvidence(){
 const streams=Observatory.paths;
 const titles=lenses();
 html('lenses',titles.map((n,i)=>'<button data-i="'+i+'" aria-pressed="'+(i===lens)+'">'+n+'</button>').join(''));
 el('lenses').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{lens=i;cardsOfEvidence()});
 const notes={
 'alpha-1-availability':tr('An earlier supplier offer erased the alleged October jump. Changed routes fell from 7/24 to 0/24. The 42 technical decisions survive.','Une offre antérieure efface le saut présumé d’octobre. Les parcours modifiés passent de 7/24 à 0/24. Les 42 décisions techniques demeurent.'),
 'qwen-harness-adapter':tr('The base and adapted models each completed 0/12 cases on this CPU trial. Direct validation completed 12/12.','Sur le processeur testé, les modèles de base et adapté ont réussi 0 cas sur 12. La validation directe en a réussi 12.'),
 '2612.46850v1':tr('In 16 attempts per task, the authors report 29 of 357 solved, versus 21 with self-training and 20 for the base. Across possible overlaps with self-training, an exact paired test ranges from p = 0.0078 to 0.322.','À raison de 16 essais par tâche, les auteurs en rapportent 29 sur 357 résolues, contre 21 avec autoentraînement et 20 pour le modèle de base. Selon les réussites communes avec l’autoentraînement, la valeur p exacte varie de 0,0078 à 0,322.'),
 '2612.28558v1':tr('The slowest of four published training ratios is 0.79. H1–H3 test the upper rounding edge 0.795. No measurement on our own workloads.','Le rapport de durée le moins favorable des quatre essais publiés est de 0,79. H1 à H3 emploient la borne d’arrondi de 0,795. Le transfert à nos tâches reste à mesurer.'),
 'repofactory':tr('The authors propose 10,159 training environments across 17 domains. Count is not a measure of economic return.','Les auteurs présentent 10 159 environnements d’entraînement dans 17 domaines. Leur nombre ne mesure pas le rendement économique.')};
 const card=(badge,title,body,next,date,url)=>'<article><div class="meta">'+badge+' · '+date+'</div><h3>'+title+'</h3><p>'+body+'</p><p>'+next+'</p><a target="_blank" rel="noreferrer" href="'+url+'">'+tr('Inspect the source ↗','Consulter la source ↗')+'</a></article>';
 html('brief',lens<3?register.records.filter(x=>x.stream===streams[lens]).map(x=>{
 const badge=x.decision==='veto'?tr('Counterevidence','Contre-preuve'):notes[x.id]?tr('Author report','Résultat des auteurs'):tr('Hypothesis','Hypothèse');
 return card(badge,fr?x.fr:x.en,notes[x.id]||tr('Recorded for study. No change to the accepted parameters.','À l’étude. Les paramètres retenus demeurent inchangés.'),fr?x.test_fr:x.test,x.observed_at.slice(0,10),x.anchors.at(-1));
 }).join(''):
 card(tr('Independent CPU replay','Rejeu indépendant sur processeur'),tr('The accuracy threshold changes the winner','La tolérance change le verdict'),tr('At 1% tolerance the published wave formula passed all 53,248 cases. At one part per million it passed only 3,374. A local cubic table and several conventional refinements passed all cases.','À 1 % de tolérance, la formule publiée réussit les 53 248 cas. À une partie par million, elle n’en réussit que 3 374. La table cubique et plusieurs raffinements classiques réussissent tous les cas.'),tr('Timing was inconclusive. No economic credit.','Résultat chronométrique incertain. Aucun gain économique retenu.'),'2026-12-31','https://arxiv.org/abs/2612.47064v1')+
 card(tr('Native TEST','TEST natif'),tr('474 bytes over the limit','474 octets de trop'),tr('The 77-signature map alone takes 2,097,626 bytes. Two detached parts preserved all 154 components. Complete block transport remains unproven.','À elle seule, la table de 77 signatures occupe 2 097 626 octets. Deux parties distinctes ont préservé les 154 composantes. La transmission du bloc complet reste à démontrer.'),tr('F2 tests this necessary condition monthly. It proves no deployment capacity.','F2 vérifie chaque mois cette condition nécessaire. La capacité en service reste à établir.'),'2026-12-31','Century-Fast-Verification-v1.zip'));
}
function feed(){
 const items=el('watchItems');items.replaceChildren();
 const known=new Set(snapshot.rows.map(r=>r[1]+r[3]));
 const diff=live.rows.filter(r=>!known.has(r[1]+r[3]));
 put('refresh',message||[live.content_updated_at,format(live.records)+' '+tr('Atlas records','fiches dans l’Atlas'),live.rows.length+' '+tr('arXiv versions in scope','versions arXiv visées'),diff.length+' '+tr('new or changed · review only','nouvelles ou modifiées · à examiner')].join('   ·   '));
 for(const row of live.rows){
  const d=document.createElement('div'),a=document.createElement('a');d.className='entry';
  a.textContent=row[1];a.href='https://arxiv.org/abs/'+row[1];a.target='_blank';a.rel='noreferrer';
  d.append(a,document.createTextNode('  ·  '+lenses()[Observatory.paths.indexOf(row[0])]+'  ·  '+row[2].slice(0,10)+'  ·  '+row[5].toUpperCase()));items.append(d)
 }
}
function archive(){
 put('asOf',snapshot.content_updated_at.slice(0,10));put('aTitle',tr('From signal to evidence','Du signal à la preuve'));
 put('decision',tr('Seven current leads remain on watch. Two older trials rule out apparent gains. An observation, a claim by authors, a bounded replication and a realized economic return require different proof. No new cash earned.','Sept pistes actuelles restent sous observation. Deux essais antérieurs réfutent des gains apparents. Une observation, un résultat publié, une reproduction circonscrite et un rendement réalisé exigent des preuves différentes. Aucune nouvelle recette.'));
 put('histTitle',tr('Calibration history and scope','Historique et portée de l’étalonnage'));
 html('histText',tr('<h3>F0 · Frozen reference</h3><p>Conditional July 2027 AGI and January 2030 ASI. A compatible future settlement format is assumed.</p><h3>F1 · Public Atlas</h3><p>Reject the supplier-date gain and prefer direct validation on the matched tasks. These bounded decisions do not revise energy, sales, science productivity or the milestone dates. F0 and F1 have equal economic totals.</p><h3>F2 · Measured format, simulated consequence</h3><p>The first 77-signature certificate stops the service in that month. Fewer participants can allow it to resume later. All orders depend on the same evaluation service. The committee keeps its safety threshold. Simulation totals include only accepted work after expenses and investments.</p><h3>H · What if the improvement transferred?</h3><p>The duration factor is 1 − matched share × (1 − 0.795) + extra time. The reciprocal changes available computation for 36 months. Duration on the assumed critical path rounds up to full months. Illustrative cost is US$500,000 at entry and US$20,000 per funded month. H3 adds four months to new construction and cuts energy by 30% and materials by 15% over that interval. These inputs are assumptions. No new customer budget is created.</p>',
 '<h3>F0 · Référence figée</h3><p>IAG en juillet 2027 et SIA en janvier 2030 sous condition. Un futur format de règlement compatible est présumé.</p><h3>F1 · Atlas public</h3><p>Le gain lié à la date de mise en vente est rejeté. La validation directe est retenue pour les tâches comparées. Ces décisions ciblées ne modifient ni l’énergie, ni les ventes, ni la productivité scientifique, ni les jalons. F0 et F1 donnent les mêmes totaux économiques.</p><h3>F2 · Format mesuré, incidence simulée</h3><p>Le premier certificat à 77 signatures interrompt le service pour le mois. Une diminution du nombre de participants peut permettre la reprise. Les commandes dépendent toutes de la même évaluation. Le comité conserve son seuil de sécurité. Les résultats tiennent compte des travaux acceptés, des dépenses et des investissements.</p><h3>H · Et si le gain était transférable?</h3><p>La durée relative vaut 1 − part comparable × (1 − 0,795) + temps supplémentaire. Son inverse module le calcul disponible pendant 36 mois. Les jalons tiennent compte des délais du chemin critique, arrondis au mois supérieur. Le coût hypothétique est de 500 000 $ US au départ et de 20 000 $ US par mois financé. H3 ajoute quatre mois aux nouveaux chantiers et réduit de 30 % l’énergie et de 15 % les matières pendant cette période. Ces hypothèses ne créent aucun budget client.</p>'));
 put('historyExport',tr('Save scenario and history · JSON','Conserver le scénario et l’historique · JSON'));
 put('liveTitle',tr('Published ledger · check for new records','Registre public · vérifier les nouveautés'));
 put('safeRead',tr('Offline snapshot of public research. Refresh reads only the official Atlas receipt and ledger. A matching SHA-256 checks the supplied bytes. New records stay in review. The scenario never takes instructions from the feed.','Instantané hors ligne des travaux publics. La mise à jour lit uniquement le reçu et le registre de l’Atlas officiel. L’empreinte SHA-256 sert à vérifier les octets. Les nouvelles fiches sont à examiner. Le flux ne donne aucune instruction au modèle.'));
 put('getUpdate',tr('Check the Atlas','Vérifier l’Atlas'));put('intake',tr('Export receipt','Exporter le reçu'));
 el('atlas').href=Observatory.root+tr('index.html','fr.html');
 cardsOfEvidence();feed()
}
el('getUpdate').onclick=async()=>{
 const b=el('getUpdate');b.disabled=true;put('refresh',tr('Checking the published ledger…','Vérification du registre public…'));
 try{live=await Observatory.refresh(live);message=''}catch{message=tr('Refresh unavailable or unmatched. Keeping the last verified snapshot.','Actualisation indisponible ou non conforme. Le dernier instantané vérifié est conservé.')}
 feed();b.disabled=false;
};
el('intake').onclick=()=>save('Frontier-intake.json',live);
el('historyExport').onclick=()=>save('Calibration.json',{version:1,calibrationHistory,key,profile,horizon:H,config:cfg,share,overhead,plan:Calibration.plan(cfg,profile,review,share,overhead),register,review,source:snapshot.ledger,closing:runLong.close(rows)});
