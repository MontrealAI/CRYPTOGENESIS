"""Offline R3.11 TEST reader. Only the separate verifier checks native evidence."""
import json
import os
import runpy
import sys
from pathlib import Path


STYLE = r"""
<style>
body{font-family:system-ui,"Segoe UI",sans-serif}
header .wrap{padding-top:17px;padding-bottom:17px}
header .label{margin-top:14px}
h1{margin:7px 0 0;font-size:clamp(25px,3.2vw,39px)}
nav button{padding:9px 10px;font-size:14px}
nav button+button{margin-left:2px}
main:focus{outline:none}
.switch{margin-bottom:12px}.switch button{font-size:14px;margin-right:7px}.switch [aria-pressed=true]{background:var(--sea);color:#fff}
.design .label{display:block;margin:7px 0 2px}
.table th,.table td{word-break:normal;overflow-wrap:normal}
h2{font-size:clamp(25px,3.4vw,34px)}
.hero{display:grid;grid-template-columns:1fr 1fr;gap:23px;align-items:start}
.hero>div,.hero>article,.hero section{min-width:0}
.hero h3{font:normal 23px Georgia,serif;margin:6px 0}
.choices{display:grid;gap:7px}.choices button{text-align:left;display:flex;align-items:center;gap:12px;line-height:1.35;padding:11px;border:1px solid var(--rule);min-width:0}
.choices button[aria-pressed=true]{background:var(--mist);border-color:var(--sea);box-shadow:inset 4px 0 var(--sea)}
.choices button b{display:inline-block;min-width:2em;margin-right:7px;font-size:14px;color:var(--sea)}
.choices button span{flex:1}.choices button small{font-size:12px}
#panel{margin:0;border-top:4px solid var(--sea)}
#panel h2{font-size:28px;margin-top:8px}
.jump{color:var(--sea);font-size:14px;font-weight:650;padding:7px 10px;margin:3px 4px 3px 0}
.evidence{white-space:pre-wrap;overflow-wrap:anywhere}
.controls{display:grid;grid-template-columns:2fr 1fr 1fr;gap:14px}
.controls input,.controls select{width:100%}
.catalog{margin-top:12px}.catalog details{margin:7px 0}.catalog summary{line-height:1.45;overflow-wrap:anywhere}
.jump::after{content:"";display:inline-block;width:6px;height:6px;transform:rotate(-45deg);border-bottom:2px solid currentColor;border-right:2px solid currentColor;margin:0 2px 1px 7px}
.design{padding:10px 0;border-bottom:1px solid var(--rule);margin-bottom:14px}
.design b{display:block}
@media(max-width:840px){.hero{grid-template-columns:minmax(0,1fr);gap:15px}.choices{grid-template-columns:1fr 1fr}.choices button{font-size:14px;display:block}.choices button span{display:block;margin-top:4px}.choices button small{display:none}.controls{grid-template-columns:1fr 1fr}.controls>div:first-child{grid-column:1/-1}.langs button{padding:6px 8px}header .line{gap:6px}.brand{font-size:18px}.brand svg{width:28px;height:28px}nav button{padding:8px}.label{font-size:11px}}
</style>
"""


ACTIONS = r"""
 'rise-open':['Fund the mandate · class C','Financement du mandat · classe C'],
 'rise-submit':['Submit work','Dépôt du travail'],
 'rise-refuse':['Refuse the submission','Refus du travail'],
 'rise-accept':['Accept the work','Acceptation du travail'],
 'rise-settle':['Settlement receipt','Reçu de règlement'],
 'rise-advice':['Nonbinding opinion · no vote','Avis consultatif · aucune voix'],
 'rise-invest':['Fund the next round','Financement du prochain cycle'],
 'rise-study':['Test causal gain and retirement','Étude du gain causal et du retrait'],
 'rise-release':['Release unused funds','Libération des fonds inutilisés'],
 'rise-appeal':['Authorize a new attempt','Autorisation d’une nouvelle tentative'],
 'rise-compare':['Technical comparison','Comparaison technique'],
"""


SCRIPT = r"""
const A=D.ascent||{}, rounds=A.rounds||[], reg=D.register;
const questions=reg.filter(x=>x.kind==='cases'&&['Q19','Q20'].includes(x.item.schedule));
const caseFR=['Huit missions, un seul collège','Du mandat fondateur au collège','Pouvoir, consentement et refus indépendant',
 'Intégrité des preuves et amélioration par l’IA','Livraison, résilience et valeur','Réutilisation et obligations nécessaires',
 'Durée des missions et continuité des droits','Édition exacte et limites de la qualification',
 'Nom, titre et mandat, droit de vote et refus','Titres et autonomie de la gouvernance','Autorisation et limites de l’Ascension perpétuelle',
 'Travail utile, capital et règlement','Contribution causale à un nouveau projet','Solvabilité et retrait légitime',
 'Évolution des pouvoirs et assurance indépendante','Édition R3.11 et portée vérifiée'];
const paths=[[1,4],[4,5],[0,7],[6,7],[2,6],[3,6],[4,0],[8,7],
 [1,4],[3,1],[6,0],[6,4],[6,8],[6,0],[4,1],[8,7]];
const designFR=[
 ['Gardien de la Constitution','Souveraineté et continuité constitutionnelles','Préserver les principes fondateurs, la légitimité, la propriété souveraine, l’autonomie individuelle et les garanties constitutionnelles. Identifier les règles antérieures et les droits en jeu. Ne jamais trancher sa propre contestation.'],
 ['Chancelier du Grand Pacte','Coopération et échanges entre civilisations','Permettre aux humains, aux intelligences artificielles et aux entreprises autonomes de coopérer librement. Garantir un consentement réel, un accès et des échanges équitables, la propriété légitime, une représentation responsable et la possibilité de partir.'],
 ['Architecte de l’intelligence','Superintelligence et invention récursive','Améliorer la découverte, le raisonnement et l’invention autonome. Toute amélioration reste hypothétique avant évaluation indépendante sur de nouveaux problèmes. Proposer sans s’autoriser soi-même.'],
 ['Gardien du Grand Registre','Vérification indépendante et mémoire institutionnelle','Soumettre les affirmations importantes à un examen impartial. Conserver les preuves, leur provenance, les échecs et les avis divergents. Séparer le parrainage des essais et leur évaluation indépendante.'],
 ['Maître des Grands Travaux','Industrie autonome et infrastructures','Transformer les découvertes vérifiées en moyens de production fiables, du calcul à l’énergie. Démontrer les performances, la qualification, la responsabilité du service et la possibilité de relève avant d’annoncer une capacité opérationnelle.'],
 ['Gardien de la pérennité','Résilience existentielle et relève technologique','Préserver l’autorité légitime, les actifs, les preuves et les services essentiels face aux menaces, aux catastrophes et à l’obsolescence. Vérifier la protection et la reprise sans promettre d’immunité permanente.'],
 ['Grand intendant du capital souverain','Formation du capital et abondance productive','Évaluer les résultats acceptés, les gains nets réalisés et vérifiés, les actifs, les coûts et les risques. Rapprocher les fonds, les engagements et les droits avant tout réinvestissement. Exclure doubles comptes, gains fictifs, émission supplémentaire et investissement automatique.'],
 ['Navigateur de la frontière infinie','Progrès civilisationnel et ingénierie stellaire','Étudier les obstacles aux infrastructures planétaires, à la fabrication extraterrestre et à l’utilisation de l’énergie stellaire. Le fondateur fixe le cap. Les lois physiques, les ressources, le consentement et les preuves limitent chaque projet. Ces ambitions restent à démontrer.']
];
let chosen=8, term='', group=0, result=0;
const status=x=>tag(x+(fr?({PASS:' · Réussi',PARTIAL:' · Partiel',FAIL:' · Échec',HOLD:' · En attente'}[x]||''):''),x!=='PASS');
const section=(s,h)=>'<div class="label">'+s+'</div><h2>'+h+'</h2>';
const button=i=>'<button class="jump" data-page="'+i+'">'+v(pages[i][0])+'</button>';
const recordButton=d=>'<button class="jump" data-jump="'+D.decisions.indexOf(d)+'">'+esc(historyLabel(d))+'</button>';
const claimAt=h=>rounds.find(r=>r.accepted<=h.height&&r.receipt>h.height);
const detail=(label,body)=>'<details><summary>'+esc(label)+'</summary><div>'+body+'</div></details>';
const subtitle=x=>x.item.subject||x.item.title;
// Match exact observations. Changed evidence always falls back to the source text.
const limitsFR=new Map([
 ['One vote per seat. No rights conferred by title.','Une voix par siège. Aucun titre ne confère de droit.'],
 ['Separate TEST keys, single operator. No field eligibility, custody or actual independent acceptance.','Clés TEST distinctes, un seul opérateur. L’admissibilité sur le terrain, la garde et une acceptation réellement indépendante restent à établir.'],
 ['Narrow correction path only. Full due process and actual disinterest remain open.','Seule une procédure de correction limitée a été testée. La procédure complète et l’impartialité réelle restent à établir.'],
 ['Deterministic agent and independent implementation on one host.','Un agent déterministe et une implémentation indépendante sur la même machine.'],
 ['Illustrative reversal and local recovery. No physical service or field resilience.','Inversion du choix illustratif et reprise locale. Ni service physique ni résilience sur le terrain démontrés.'],
 ['Serial work units and local timing only. External cost and staffing unknown.','Unités de travail séquentiel et durées locales uniquement. Les coûts externes et les besoins en personnel restent inconnus.'],
 ['Prospective assignment and handoff. Involuntary vacancy and Founder succession outside this exercise.','Affectation prospective et relève. L’exercice exclut la vacance involontaire et la succession du fondateur.'],
 ['Nested R3.10 verified. Independent institutional assurance outstanding.','Archive R3.10 incluse et vérifiée. L’assurance institutionnelle indépendante reste à obtenir.'],
 ['Matched synthetic comparisons. No universal office or duty requirement.','Comparaisons simulées à conditions égales. Aucun poste ou devoir universel exigé.'],
 ['Claims survive material change. Approval independence remains synthetic.','Les créances survivent à un changement important. L’indépendance des approbations reste simulée.'],
 ['Once-only conditional TEST clearing. Costs are fixed contracts. No external earnings.','Règlement conditionnel unique en TEST. Tarifs contractuels fixes. Aucun revenu externe.'],
 ['Matched ablation on one follow-on batch. No general causal superiority or recursive gain established.','Effet isolé sur un seul lot supplémentaire. Aucune supériorité causale générale ni amélioration récursive établie.'],
 ['Prior net funds the second order by choice. Further investment held.','Le gain net antérieur finance volontairement la seconde commande. Les investissements suivants sont suspendus.'],
 ['Real operators, authority succession and independent custody unverified.','Les opérateurs réels, la succession des pouvoirs et la garde indépendante restent à vérifier.'],
 ['Exact unsigned source. All formal decisions await competent independent review.','Source exacte non signée. Toute décision formelle attend un examen indépendant compétent.'],
 ['Source identity only. Independent qualification on this profile outstanding.','Seule l’identité de la source est établie. La qualification indépendante de ce profil reste à faire.'],
 ['Only the linked TEST slices have observations. See the case entries for precise limits.','Seuls les essais TEST liés comportent des observations. Les limites figurent dans les fiches des cas.'],
 ['Exact source only. No current execution result attributed.','Source exacte uniquement. Aucun résultat d’exécution actuel attribué.']
]);
function mapping(x){
 const m=x.test, translated=fr&&limitsFR.get(m.reason);
 return '<p>'+t('TEST coverage','Couverture TEST')+' '+status(m.status)+' · '+t('Formal','Formel')+' '+tag('HOLD',true)+'</p>'+
 '<p class="evidence" lang="'+(translated?'fr':'en')+'">'+esc(translated||m.reason)+'</p>'+
 detail(t('Code and evidence','Code et preuves'),(translated?'<p lang="en">'+esc(m.reason)+'</p>':'')+'<b>'+t('Implementation','Implémentation')+'</b><code>'+esc(m.code)+'</code><b>'+t('Evidence','Preuves')+'</b><code>'+esc(m.evidence)+'</code>');
}
function cases(){
 const offset=chosen<8?0:8, schedule=offset?'Q20':'Q19';
 const last=D.history[D.history.length-1], x=questions[chosen], a=x.item;
 $('main').innerHTML=stats([[D.history.length,t('Blocks','Blocs')],[Object.keys(D.refusals).length,t('Refusals recorded','Refus consignés')],
  [last.due+' TEST',t('Outstanding','À payer')],['HOLD',t('Formal qualification','Qualification formelle')]])+
 '<div class="hero"><section>'+section(offset?'Q20 · A30':'Q19 · A29',t('Eight questions for review','Huit questions à examiner'))+
 '<div class="switch"><button data-question="8" aria-pressed="'+(offset===8)+'">Q20 · R3.11</button><button data-question="0" aria-pressed="'+(offset===0)+'">Q19 · R3.10</button></div>'+
 '<p>'+t('Choose a case to see its test coverage and limits. One operator controlled the synthetic identities.','Sélectionnez un cas pour en examiner la couverture et les limites. Un seul opérateur contrôlait les identités fictives.')+'</p>'+
 '<div class="choices">'+questions.map((y,i)=>y.item.schedule!==schedule?'':'<button data-question="'+i+'" aria-pressed="'+(i===chosen)+'"><b>0'+(i-offset+1)+'</b><span>'+esc(t(subtitle(y),caseFR[i]))+'</span><small>'+esc(y.test.status)+'</small></button>').join('')+'</div></section>'+
 '<article id="panel" tabindex="-1">'+section(esc(x.id),esc(t(subtitle(x),caseFR[chosen])))+mapping(x)+
 '<h3>'+t('Inspect the record','Examiner le dossier')+'</h3>'+paths[chosen].map(i=>button(i)).join('')+
 '<hr><p class="muted">'+esc(a.references)+'</p>'+
 detail(t('Required demonstration · English','Démonstration requise · anglais'),'<p lang="en">'+esc(a.minimum_demonstration)+'</p>')+
 '<div class="mt"><button class="jump" data-find="'+esc(x.id)+'">'+t('See linked provisions','Voir les dispositions liées')+'</button></div></article></div>';
}
function offices(){
 const h=D.history[row], names=h.missions||{};
 const advice=D.advisory||A.advisory||A.advice, event=D.decisions.find(d=>d.action==='rise-advice'&&d.height<=h.height);
 const coverage=[...new Set(Object.values(names))].sort().map(seat=>[seat,
  Object.keys(names).filter(name=>names[name]===seat).map(name=>name.toUpperCase()).join(' · ')]);
 $('main').innerHTML=section('8.8–8.11 · A29 / A30',t('The Eight Great Offices of Evolution','Les huit grands offices de l’évolution'))+
 '<p>'+t('Governor remains the constitutional office. Each eligible seat votes once across all its assignments. An adviser has no vote. No style grants power, ownership, compensation or a veto.','La fonction constitutionnelle reste celle de gouverneur. Chaque siège admissible compte pour une voix, toutes missions confondues. Un conseiller ne vote pas. Aucun titre ne confère de pouvoir, de propriété, de rémunération ou de véto.')+'</p>'+
 select('snapshot',t('Roster after block','Collège après le bloc'),D.history.map(historyLabel),row)+
 '<div class="mt">'+stats([[h.seats,t('Enrolled Governors','Gouverneurs inscrits')],[needed(h),t('Collective threshold','Seuil collectif')],[Object.keys(names).length,t('Assigned missions','Missions attribuées')],[h.due+' TEST',t('Service due','Service à payer')]])+'</div>'+
 (claimAt(h)?note(t('Accepted work awaiting settlement','Travail accepté en attente de règlement')+' · '+esc(claimAt(h).gross)+' TEST '+t('gross','bruts')+' · '+esc(claimAt(h).costs)+' TEST '+t('fees','de frais')):'')+
 note('<b>'+esc(phase(h))+'</b> · '+(isOrdinary(h)?t('Recusal preserves the full denominator. Independent review, ownership and finality remain separate.','La récusation conserve le dénominateur complet. L’examen indépendant, la propriété et la finalité restent distincts.'):t('The limited founding mandate is distinct from Governor assent.','Le mandat fondateur limité reste distinct de l’accord des gouverneurs.')))+
 (event&&advice?note('<b>'+esc(advice.mission.toUpperCase())+' Ω · '+esc(advice.holder)+' · '+esc(advice.votes)+' '+t('votes','voix')+'</b><br>'+
  t('One nonbinding opinion. The adviser gained no seat, payment right or operating authority.','Un avis consultatif unique. Le conseiller n’a obtenu ni siège, ni droit à rémunération, ni pouvoir opérationnel.')+' '+recordButton(event)):'')+
 (coverage.length?detail(t('Group assignments by seat','Regrouper les missions par siège'),table(
   [t('Seat','Siège'),t('Missions','Missions')],coverage,t('At most one vote per eligible seat','Une voix au plus par siège admissible')))+'<br>':'')+
 '<div class="pair">'+missionInfo.map(([id,title,q,summary],i)=>{
  const m=D.design[id];
  return '<article class="mission"><div class="line"><span class="label">'+t('Governor','Gouverneur')+' · 0'+(i+1)+'</span>'+tag(names[id]||t('Unassigned','Sans titulaire'),!names[id])+'</div>'+
    '<h3>'+id.toUpperCase()+' Ω</h3><div class="design"><span class="label">'+t('Ceremonial style · § 8.11','Titre honorifique · art. 8.11')+'</span><b>'+esc(t(m.title,designFR[i][0]))+'</b><span class="label">A30 · '+t('Mandate','Mandat')+'</span><b>'+esc(t(m.mandate,designFR[i][1]))+'</b></div>'+
    '<b>§ 8.9 · '+v(title)+'</b><p class="question">'+v(q)+'</p><p>'+v(summary)+'</p>'+
    detail(t('Constitutional scope · original','Portée constitutionnelle · original'),'<p lang="en">'+esc(D.scopes[id])+'</p>')+
    (id==='aeon'?'<p class="muted">'+t('The earlier design used “Warden of Continuity”. R3.11 specifies “Warden of Endurance”.','Le projet antérieur employait « Warden of Continuity ». R3.11 retient « Warden of Endurance ».')+'</p>':'')+
    detail(t('A30 · responsibility and limits','A30 · responsabilité et limites'),(fr?'<p>'+designFR[i][2]+'</p>':'')+'<div lang="en"><b>'+esc(m.title)+'</b><p>'+esc(m.mandate)+'</p><p>'+esc(m.description).replace(/\*([^*]+)\*$/,'<em>$1</em>')+'</p></div>')+'</article>';
 }).join('')+'</div>';
 $('snapshot').onchange=e=>{row=Number(e.target.value);offices();$('snapshot').focus()};
}
function register(){
 const kinds=['','clauses','cases','schedules'],states=['',...new Set(reg.map(x=>x.test.status))];
 $('main').innerHTML=section('R3.11 · 205 / 120 / 30',t('Trace the evidence','Retracer les preuves'))+
 '<p>'+t('Search identifiers, titles, requirements, code or evidence. All formal dispositions remain on HOLD. Original review and technical entries are in English.','Cherchez un identifiant, un titre, une exigence, du code ou une preuve. Les décisions formelles restent en attente (HOLD). Les textes originaux et techniques sont en anglais.')+'</p>'+
 '<div class="controls"><div><label for="filter">'+t('Search','Rechercher')+'</label><input type="search" id="filter" placeholder="8.11 · R311-05 · A30" value="'+esc(term)+'"></div>'+
 '<div>'+select('group',t('Type','Type'),[t('All','Tous'),t('Clauses','Clauses'),t('Cases','Cas'),t('Schedules','Annexes')],group)+'</div>'+
 '<div>'+select('state',t('TEST coverage','Couverture TEST'),[t('All','Toutes'),...states.slice(1)],result)+'</div></div>'+
 '<div class="line mt"><span id="found" aria-live="polite"></span><button id="reset">'+t('Clear filters','Effacer les filtres')+'</button></div><div id="rows" class="catalog"></div>';
 function search(){
  const q=term.trim().toLowerCase();
  const hits=reg.filter(x=>(!group||x.kind===kinds[group])&&(!result||x.test.status===states[result])&&JSON.stringify(x).toLowerCase().includes(q));
  hits.sort((a,b)=>Number(b.id.toLowerCase()===q)-Number(a.id.toLowerCase()===q));
  $('found').textContent=hits.length+' / '+reg.length;
  $('rows').innerHTML=hits.map(x=>{
   const item=x.item, refs=item.linked_clauses||item.resolved_cases||item.references||[];
   const links=(Array.isArray(refs)?refs:[]).map(k=>'<button class="jump" data-find="'+esc(k)+'">'+esc(k)+'</button>').join('');
   const qi=questions.indexOf(x);
   return detail(x.id+' · '+subtitle(x)+'  /  '+x.test.status,mapping(x)+
    (item.minimum_demonstration?'<p lang="en">'+esc(item.minimum_demonstration)+'</p>':'')+
    (qi>=0?'<button class="jump" data-question="'+qi+'">'+esc(item.schedule)+'</button>':'')+links+raw(item));
  }).join('')||note(t('No matching records. Clear a filter or try a shorter term.','Aucun résultat. Effacez un filtre ou raccourcissez la recherche.'));
 }
 $('filter').oninput=e=>{term=e.target.value;search()};
 $('group').onchange=e=>{group=Number(e.target.value);search()};
 $('state').onchange=e=>{result=Number(e.target.value);search()};
 $('reset').onclick=()=>{term='';group=result=0;register();$('filter').focus()};search();
}
function roundCard(r){
 const p=r.proposal||{}, alt=p.alternative||{}, bad=p.adverse||{};
 const receipt=D.decisions.find(d=>d.height===r.receipt&&d.action==='rise-settle');
 const timing=A.timing?.['generation'+r.generation];
 const money=n=>esc(n)+' TEST';
 const delta=Number.isFinite(alt.loss)&&Number.isFinite(p.loss)?signed(alt.loss-p.loss):'—';
 return '<article class="mission"><div class="line"><span class="label">'+t('Generation','Génération')+' '+esc(r.generation)+'</span>'+
   (receipt?recordButton(receipt):tag(t('Receipt','Reçu')+' #'+r.receipt))+'</div>'+
   '<h3>'+money(r.gross)+' - '+money(r.costs)+' = '+money(r.net)+'</h3>'+
   '<p>'+t('The provider used ','Le prestataire a réutilisé ')+money(r.reused)+t(' from earlier earnings for this work.',' de gains antérieurs pour ce travail.')+'</p>'+
   table([t('Penalty','Pénalité'),t('Alternative','Autre méthode'),t('Proposal','Proposition')],
   [[t('Original','Initiale'),alt.loss,p.loss],[t('With delay','Avec retard'),bad.alternative_loss,bad.loss]],t('Scheduling test · lower is better','Ordonnancement · minimiser la pénalité'))+
   '<p>'+t('Penalty avoided','Pénalité évitée')+' · <b>'+delta+'</b></p>'+
   note((p.decision==='retain'?t('Keep the alternative.','Conserver l’autre méthode.'):t('Refer the proposal for review.','Soumettre la proposition à un examen.'))+' '+
    t('With a full batch of delay, the alternative is available immediately.','Avec un retard d’un lot complet, l’autre méthode est disponible immédiatement.')+
    (bad.decision==='refuse'?t(' Reject the delayed plan.',' Refuser le plan retardé.'):''),bad.decision==='refuse')+
   '<p>'+t('Work steps','Étapes de calcul')+' · <b>'+esc(p.transitions)+'</b> / '+esc(p.cold_transitions)+' '+t('from scratch','sans réutilisation')+'<br>'+t('Saved states reused','États enregistrés réutilisés')+' · '+esc(p.reused_states)+'</p>'+
   (timing?table([t('Method','Méthode'),t('Median · ns','Médiane · ns')],[
    [t('Complete proposal','Proposition complète'),timing.propose],[t('Verification','Vérification'),timing.verify],
    [t('Alternative','Autre méthode'),timing.alternative],[t('From scratch','Sans réutilisation'),timing.cold],
    [t('Using available results','Avec résultats disponibles'),timing.warm]],t('Local timing only','Durées locales uniquement')):'')+
   detail(t('Capability and method','Capacité et méthode'),'<code>'+esc(r.capability)+'</code><pre>'+esc(JSON.stringify(p,null,2))+'</pre>')+
   '</article>';
}
function attribution(){
 const s=A.study, timing=A.causal_timing;
 if(!s?.arms)return '';
 const names={retained:t('Delivered method','Méthode livrée'),ordinary:t('Ordinary reuse','Réemploi courant'),
  cold:t('From scratch','Sans réemploi'),dispatch:t('Dispatch rule','Règle de priorité'),
  filtered:t('Filter with reuse','Filtre avec réemploi'),filtered_cold:t('Filter from scratch','Filtre sans réemploi')};
 const rows=Object.entries(s.arms).map(([k,x])=>[names[k]||k,x.loss,x.reused_states,x.transitions,x.checks,x.evaluated,x.exact?x.units:'—',timing?.arms?.[k]]);
 const d=s.delta;
 return '<article class="mt">'+section('Q20 · R311-05',t('What did the earlier work contribute?','Quel a été l’apport du premier travail ?'))+
  '<p>'+t('Compare the delivered method with ordinary reuse on the same follow-on batch. A saving against starting from scratch can come entirely from reuse. The filter is a separate follow-up test.','Comparez la méthode livrée au réemploi courant sur le même second lot. Un gain par rapport à un calcul complet peut provenir uniquement du réemploi. Le filtre fait l’objet d’un essai distinct.')+'</p>'+
  table([t('Method','Méthode'),t('Penalty','Pénalité'),t('Reused states','États réutilisés'),t('Transitions','Transitions'),
    t('Checks','Contrôles'),t('Evaluations','Évaluations'),t('Model units','Unités du modèle'),t('Local median · ns','Médiane locale · ns')],rows,t('Matched work','Travail comparable'))+
  '<p class="muted">'+t('Each transition and filter check counts once. A penalty evaluation counts five times. The dispatch rule instead evaluates complete schedules. TEST settlement is separate from all these measures.','Chaque transition et chaque contrôle du filtre comptent une fois. Chaque calcul de pénalité compte cinq fois. La règle de priorité évalue des ordonnancements complets. Le règlement TEST reste distinct de ces mesures.')+'</p>'+
  note(t('Transitions saved versus a fresh calculation','Transitions économisées par rapport au calcul complet')+' · <b>'+esc(d.cold_saved)+'</b><br>'+
    t('Additional transitions saved versus ordinary reuse','Transitions supplémentaires économisées par rapport au réemploi courant')+' · <b>'+esc(d.ordinary_saved)+'</b><br>'+
    t('Additional penalty avoided versus ordinary reuse','Pénalité supplémentaire évitée par rapport au réemploi courant')+' · <b>'+esc(d.ordinary_loss_gain)+'</b>')+
  (d.net_saved===undefined?'':'<p>'+(d.net_saved<0?t('Extra work from filtering, in model units','Surcroît de travail dû au filtre, en unités du modèle'):t('Filter savings after checks, in model units','Gain du filtre après contrôles, en unités du modèle'))+' · <b>'+esc(Math.abs(d.net_saved))+'</b><br>'+
   t('Complete schedules evaluated by dispatch','Ordonnancements complets évalués par la règle de priorité')+' · <b>'+esc(s.arms.dispatch?.schedule_evaluations)+'</b></p>')+
  (s.no_demand?'<p>'+t('No-demand control','Scénario sans demande')+' · '+esc(s.no_demand.new_orders)+' '+t('new orders','nouvelles commandes')+' · '+esc(s.no_demand.new_TEST)+' TEST. '+
    t('Stop new work. Settle accepted claims and release unused reservations.','Arrêter les nouveaux travaux. Régler les créances reconnues et libérer les réservations inutilisées.')+'</p>':'')+
  note('<b>'+t('Recommendation','Recommandation')+' · '+(s.recommendation==='hold'?t('Hold further investment','Suspendre tout nouvel investissement'):esc(s.recommendation))+'</b><br>'+
   t('Matching ordinary reuse on one follow-up batch does not establish recursive self-improvement, real earnings or a right to reinvest.','Un résultat égal au réemploi courant sur un lot supplémentaire ne démontre ni autoamélioration récursive ni gains réels et ne crée aucun droit de réinvestir.'),true)+
  raw(s,t('Costs, no demand and adverse outcomes','Coûts, absence de demande et résultats défavorables'))+
  (timing?raw(timing,t('Measured times','Durées mesurées')):'')+'</article>';
}
function route(d){
 const scope={
  'rise-advice':['The agent offered a nonbinding opinion. It carries no seat, vote, spending right or compensation.','L’agent a donné un avis consultatif sans obtenir de siège, de voix, de droit de dépense ou de rémunération.'],
  'rise-open':['Class C covers two scheduling jobs under fixed terms. The provider retains the calculation table. The customer receives the output. No subdelegation, external data or purchases.','La classe C couvre deux travaux d’ordonnancement à conditions fixes. Le prestataire conserve la table de calcul. Le client reçoit le résultat. Aucune sous-délégation, donnée externe ou acquisition.'],
  'rise-release':['Stop unused authority. Preserve earned claims and their settlement.','Mettre fin au pouvoir inutilisé. Préserver les créances acquises et leur règlement.'],
  'rise-submit':['The agent submits work. Submission alone earns no payment.','L’agent dépose le travail. Ce dépôt ne donne droit à aucun paiement.'],
  'rise-refuse':['The reviewer disputed a score. No funds moved. The adverse record is preserved.','L’évaluateur a contesté un score. Aucun fonds n’a bougé. Le résultat défavorable est conservé.'],
  'rise-appeal':['A separate review allowed a corrected submission. The original result remains refused.','Un examen distinct a permis un nouveau dépôt après correction. Le premier résultat reste refusé.'],
  'rise-invest':['The provider allocated available earnings to the next job within the authorized limit. No automatic renewal follows.','Le prestataire a affecté ses gains disponibles au travail suivant dans la limite autorisée. Aucun renouvellement automatique.'],
  'rise-accept':['Acceptance creates a claim. Payment requires settlement under the signed terms.','L’acceptation crée une créance. Le paiement exige un règlement conforme aux conditions signées.'],
  'rise-settle':['The same block settles the customer payment and the agent fee under the authorized terms.','Le même bloc règle le paiement du client et les frais de l’agent aux conditions autorisées.'],
  'rise-study':['Retain the evidence. Retire the trial without an award or further commitment.','Conserver les preuves. Clore l’essai sans prime ni nouvel engagement.'],
  'rise-compare':['A technical review compared four ways to cover the same missions. A recommendation confers no new authority.','Un examen technique a comparé quatre façons de couvrir les mêmes missions. Une recommandation ne confère aucun pouvoir.']
 };
 return '<article>'+section('A30 · § 16.6',esc(historyLabel(d)))+'<p>'+v(scope[d.action]||[d.action,d.action])+'</p>'+
  button(6)+button(4)+'</article>';
}
function historyView(){
 timeline();
 const claims=rounds.map(r=>[r.generation,r.accepted,r.receipt,r.gross,r.costs,r.net]);
 $('main').insertAdjacentHTML('afterbegin','<article>'+table([t('Generation','Génération'),t('Accepted block','Bloc d’acceptation'),t('Settlement block','Bloc de règlement'),t('Gross','Brut'),t('Fee','Frais'),t('Net','Net')],claims,t('Scheduling claims · TEST','Créances d’ordonnancement · TEST'))+
  '<p>'+t('These payments are separate from the service balance below. Only settlement moves funds.','Ces paiements sont distincts du solde de service ci-dessous. Seul le règlement déplace les fonds.')+'</p></article><hr>');
}
function work(){
 const acts=D.decisions.filter(d=>d.action.startsWith('rise-'));
 const fees=acts.find(d=>d.action==='rise-open')?.detail?.limits?.costs, costs=A.study?.costs;
 const total=k=>rounds.reduce((n,r)=>n+r[k],0), paid=total('gross'), cost=total('costs');
 $('main').innerHTML=section('16.6 · A30 · Q20',t('From a proposal to a TEST receipt','De la proposition au reçu TEST'))+
 note(t('The human pays the provider for accepted work. The provider pays the agent for setup, execution, review, recovery and exit. Net equals gross less that fee. Reused earnings count once.','Le client humain verse le montant brut au prestataire après acceptation. Le prestataire paie l’agent pour la mise en place, l’exécution, l’examen, la reprise et la sortie. Le solde net se calcule après ces frais. Un gain réutilisé ne compte qu’une fois.'))+
 stats([[paid+' TEST',t('Gross receipts','Recettes brutes')],[cost+' TEST',t('Fees','Frais')],[total('net')+' TEST',t('Provider net','Net du prestataire')],[total('reused')+' TEST',t('Prior earnings reused','Gains antérieurs réutilisés')]])+
 (A.available!==undefined?'<p><b>'+esc(A.available)+' TEST</b> · '+t('Available earnings after the allocation. Each new investment requires its own authority.','Gains disponibles après l’affectation. Tout nouvel investissement exige une autorisation valable.')+'</p>':'')+
 (fees?detail(t('Agreed costs per generation','Coûts convenus par génération'),table([t('Generation','Génération'),t('Setup','Préparation'),t('Execution','Exécution'),t('Review','Examen'),t('Recovery','Reprise'),t('Exit','Sortie'),t('Fees','Frais')],
   fees.map((f,i)=>[i+1,f.setup,f.execution,f.review,f.recovery,f.exit,f.fees]),t('Agent package · TEST','Forfait de l’agent · TEST'))):'')+
 (costs?.before_investment?detail(t('Reservations and release','Réservations et libération des fonds'),
    table([t('Stage','Étape'),t('Customer','Client'),t('Provider','Prestataire')],[
     [t('First order','Première commande'),...costs.reserved_before[0]],
     [t('Before reinvestment','Avant le réinvestissement'),...costs.before_investment],
     [t('Second order','Seconde commande'),...costs.reserved_before[1]],
     [t('After settlement','Après règlement'),...costs.reserved_after]],t('Reserved TEST · contract reconciliation','TEST réservés · rapprochement contractuel'))+
   '<p>'+t('The provider retains the calculation table. The customer receives the output. Correction and exit are included. Unused reservations may be released while earned claims survive.','Le prestataire conserve la table de calcul. Le client reçoit le résultat. La correction et la sortie sont comprises. La libération des réservations inutilisées préserve les créances acquises.')+'</p>'):'')+
 '<h3 class="mt">'+t('What changed in the schedule?','Quel changement dans l’ordre des tâches ?')+'</h3>'+
 '<p>'+t('One machine completes each job before starting the next. Compare an exact schedule with the better of two improved orderings. Each late job incurs its delay times its weight. The second batch adds two jobs and reuses earlier results.','Une machine exécute les tâches sans interruption. Comparons l’ordre exact au meilleur de deux ordres améliorés. Chaque pénalité correspond au retard pondéré de la tâche. Le second lot ajoute deux tâches et réutilise les résultats précédents.')+'</p>'+
 '<p>'+t('TEST and scheduling penalties have no exchange rate. These local results establish no external demand, revenue or physical performance.','Les TEST et les pénalités de retard ne sont pas convertibles. L’exercice ne démontre ni demande externe ni revenu réel ni performance physique.')+'</p>'+
 '<div class="pair">'+rounds.map(roundCard).join('')+'</div>'+attribution()+
 '<article class="mt"><h3>'+t('Follow each decision','Suivre chaque décision')+'</h3>'+
 '<p>'+t('Check the submitted work, grounds for refusal and authorization to try again. Only the settlement records a payment. Open a block to inspect its roles and exact terms.','Vérifiez le travail déposé, les motifs de refus et l’autorisation de réessayer. Seul le règlement consigne un paiement. Ouvrez un bloc pour consulter les rôles et les conditions exactes.')+'</p>'+
 acts.map(recordButton).join('')+raw(A.adverse||[],t('Adverse observations · original','Observations défavorables · original'))+'</article>'+
 (A.timing?raw(A.timing,t('Local measurements · nanoseconds','Mesures locales · nanosecondes')):'');
}
function compare(){
 governance();
 const c=A.comparison;
 if(!c||!c.arms)return;
 const names={unchanged:t('Unchanged','Inchangé'),reuse:t('Reuse','Réemploi'),combined:t('Combined','Regroupé'),distinct:t('Distinct','Distinct')};
 const result=x=>typeof x==='boolean'?x?t('Yes','Oui'):t('No','Non'):typeof x==='object'?JSON.stringify(x):x;
 const rows=Object.entries(c.arms).map(([k,x])=>[names[k]||k,...['cost','ticks','coverage','independence','funded','exit','approvals','safe'].map(key=>result(x[key])),A.timing?.comparison?.[k]]);
 $('main').innerHTML=section('A29 / A30 · Q19 / Q20',t('Can a simpler arrangement protect the same rights?','Une organisation plus simple protège-t-elle les mêmes droits ?'))+
  '<article><p>'+t('Costs and ticks are model units. The last column shows local test time in nanoseconds. Neither measures field service.','Les coûts et les cycles sont modélisés. La dernière colonne indique la durée des essais locaux en nanosecondes. Ces mesures ne décrivent pas un service sur le terrain.')+'</p>'+
  table([t('Arrangement','Organisation'),t('Cost','Coût'),t('Ticks','Cycles'),t('Mission checks','Contrôles'),t('Separate reviews','Examens distincts'),t('Reserved slots','Places réservées'),t('Exit','Sortie'),t('Routine approvals','Accords de routine'),t('Safe','Sûr'),'ns'],rows,t('Matched cases','Cas comparables'))+
  note(t('Recommendation only','Recommandation uniquement')+' · <b>'+esc(names[c.recommendation]||c.recommendation)+'</b>')+
  raw(c,t('Outcomes and assumptions','Résultats et hypothèses'))+'</article><hr>'+$('main').innerHTML;
}
function checks(){
 evidence();
 $('main').insertAdjacentHTML('afterbegin',raw({...D.pins,expanded:D.expanded,wheel:D.wheel,profile:D.profile},t('R3.11 document commitments','Empreintes des documents R3.11')));
}
const pages=[
 [['Decisions','Décisions'],decisions],[['Missions','Missions'],offices],[['Solar wing','Aile solaire'],solar],
 [['Governance','Gouvernance'],compare],[['History','Historique'],historyView],[['Q20 / Q19','Q20 / Q19'],cases],
 [['TEST work','Travail TEST'],work],[['Register','Registre'],register],[['Evidence','Preuves'],checks]
];
const order=[5,1,6,0,2,3,4,7,8];
function draw(){
 document.documentElement.lang=fr?'fr':'en';
 $('skip').textContent=t('Skip to content','Aller au contenu');
 $('en').setAttribute('aria-pressed',!fr);$('fr').setAttribute('aria-pressed',fr);
 $('heading').innerHTML='<div class="label">SOVEREIGN Ω　/　R3.11　/　'+t('Private TEST','TEST privé')+'</div><h1>'+t('The Perpetual Ascent','L’Ascension perpétuelle')+'</h1><p>'+
  t('Unsigned proposal · Test roles only. No adoption or real financial authority.','Proposition non signée · Rôles fictifs uniquement. Aucune adoption ni autorité financière réelle.')+'</p>';
 $('nav').setAttribute('aria-label',t('Sections','Rubriques'));
 $('nav').innerHTML=order.map(i=>'<button data-page="'+i+'"'+(view===i?' aria-current="page"':'')+'>'+v(pages[i][0])+'</button>').join('');
 $('foot').textContent=t('Private offline record. Technical fields remain in English. No signing, live connection or transfer.','Dossier privé hors ligne. Les données techniques restent en anglais. Aucune signature, connexion au réseau ou transaction.');
 pages[view][1]();
}
function go(e){
 const button=e.target.closest('button');
 if(!button)return;
 const data=button.dataset;
 let focus='main';
 if(data.question!==undefined){chosen=Number(data.question);view=5;focus='panel'}
 else if(data.find!==undefined){term=data.find;group=result=0;view=7;focus='filter'}
 else if(data.jump!==undefined){decision=Number(data.jump);view=0;focus='record'}
 else if(data.page!==undefined)view=Number(data.page);
 else return;
 draw();$(focus).focus();
}
$('main').onclick=$('nav').onclick=go;
$('en').onclick=()=>{fr=false;draw()};$('fr').onclick=()=>{fr=true;draw()};
view=5;draw();
</script></body></html>"""


def template():
    """Use the existing offline renderer, including solar, mandates and history."""
    source = runpy.run_path(str(Path(__file__).with_name('aur_view.py')))['PAGE']
    top, _, rest = source.partition('function missions(){')
    _, _, rest = rest.partition('function caseFile(){')
    middle, end, _ = rest.partition('function draw(){')
    if not end:
        raise ValueError('Unsupported offline viewer template')
    page = top + 'function caseFile(){' + middle
    page = page.replace('</head>', STYLE + '</head>')
    page = page.replace('const actionName=a=>({', 'const actionName=a=>({' + ACTIONS)
    page = page.replace("caseFile()+'<details>", "(d&&d.action.startsWith('rise-')?route(d):caseFile())+'<details>")
    page = page.replace("t('Due · TEST','Dû · TEST')", "t('Service due · TEST','Service dû · TEST')")
    page = page.replace("t('Proposal · SHA-256','Proposition · SHA-256')",
                        "t('Original design · SHA-256','Projet initial · SHA-256')")
    page = page.replace('R3.8 / A27 + A28', 'R3.11 / A27 + A28 + A29 + A30')
    page = page.replace('R3.8 base revision', 'Source revision').replace('Révision de référence R3.8', 'Révision source')
    return page.replace('R3.8', 'R3.11').replace('−', '-') + SCRIPT


def register(matrix, mapping):
    rows = []
    for kind, field, size in (('cases', 'case_id', 120), ('clauses', 'clause', 205), ('schedules', 'id', 30)):
        ids = {x[field] for x in matrix[kind]}
        if len(ids) != size or len(matrix[kind]) != size or ids != set(mapping[kind]):
            raise ValueError('Incomplete R3.11 mapping for ' + kind)
        for item in matrix[kind]:
            key = item[field]
            test = mapping[kind][key]
            if item['disposition'] != 'HOLD' or not all(
                isinstance(test[k], str) for k in ('code', 'evidence', 'reason', 'status')
            ):
                raise ValueError('Unexpected review disposition or mapping for ' + key)
            rows.append(dict(kind=kind, id=key, item=item, test=test))
    for schedule, prefix in (('Q19', 'R310'), ('Q20', 'R311')):
        actual = [x['id'] for x in rows if x['item'].get('schedule') == schedule]
        if actual != [f'{prefix}-{i:02}' for i in range(1, 9)]:
            raise ValueError('Expected R3.11 register for ' + schedule)
    return rows


def main(root):
    data, matrix, mapping = [json.loads((root / name).read_text(encoding='utf-8'))
                             for name in ('viewer.json', 'matrix.json', 'mapping.json')]
    styles = runpy.run_path(str(Path(__file__).with_name('rise_design.py')))['DESIGN']
    if not data['history'] or set(data['scopes']) != set(styles) or set(data['design']) != set(styles):
        raise ValueError('Missing TEST history or mission identities')
    for name, identity in styles.items():
        profile = data['design'][name]
        if (profile['title'], profile['mandate']) != identity or not profile['description'] or not data['scopes'][name]:
            raise ValueError('Inconsistent R3.11 identity for ' + name)
    ascent = data.get('ascent', {})
    advice = data.get('advisory') or ascent.get('advisory') or ascent.get('advice')
    if advice and advice.get('votes') != 0:
        raise ValueError('Advice cannot supply a vote')
    companion = root / 'companion.json'
    if companion.is_file():
        info = json.loads(companion.read_text(encoding='utf-8'))
        if info.get('review') != matrix['pins']['package']:
            raise ValueError('Companion and register refer to different reviews')
        data.update({key: info[key] for key in ('expanded', 'wheel', 'profile')})
    data.update(register=register(matrix, mapping), pins=matrix['pins'])
    literal = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(',', ':')).replace('<', r'\u003c')
    output = template().replace('__EXPORT__', literal)
    (root / 'AURARCHY-R311.html').write_text(output, encoding='utf-8')


if __name__ == '__main__':
    os.umask(0o077)
    main(Path(sys.argv[1]))
