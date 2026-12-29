"""Create a private single-file EN/FR reader for authenticated TEST exports."""
import json
import sys
from pathlib import Path

PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none';">
<title>AURARCHY Ω · SOVEREIGN Ω · R3.8</title>
<style>
:root{--night:#102d39;--sea:#096463;--mist:#e3f2ee;--gold:#e9c88a;--warm:#f9edd8;--warn:#864017;--gray:#49616a;--paper:#f7f6f1;--rule:#d4ddda}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--night);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.wrap{max-width:1150px;margin:auto;padding-left:clamp(15px,4vw,52px);padding-right:clamp(15px,4vw,52px)}
header{background:var(--night);color:#fff}header .wrap{padding-top:20px;padding-bottom:26px}header p{color:#d9e6e4;max-width:735px;margin:8px 0 0}
.flex,nav,.line,.langs{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.line{justify-content:space-between}
.brand{font:normal 25px Georgia,serif;letter-spacing:.055em}.brand svg{width:43px;height:43px}
h1,h2,h3,p{margin-top:0}h1,h2,h3{line-height:1.16}h1,h2{font-family:Georgia,serif;font-weight:normal;letter-spacing:-.025em;margin-bottom:12px}
h1{font-size:clamp(28px,4vw,46px);margin-top:28px}h2{font-size:clamp(26px,3.8vw,38px)}h3{font-size:18px;margin-bottom:9px}p{margin-bottom:14px}p:last-child{margin-bottom:0}
small,.muted{color:var(--gray);font-size:14px}.label{font-size:12px;text-transform:uppercase;letter-spacing:.11em;font-weight:700;color:var(--sea)}header .label{color:var(--gold)}
button,input,select{font:inherit;color:inherit;max-width:100%}button,select,summary,input[type=range]{cursor:pointer}button,select,input{background:#fff;border:1px solid #819799;border-radius:7px;padding:8px 12px}button:hover,summary:hover{color:var(--sea);background:var(--mist)}
button:focus-visible,select:focus-visible,input:focus-visible,summary:focus-visible,a:focus-visible{outline:3px solid #c5711e;outline-offset:4px}
.langs{gap:4px;border:1px solid #809a9e;border-radius:9px;padding:3px}.langs button{background:none;color:white;padding:5px 10px;border:none;font-weight:bold;font-size:14px}.langs [aria-pressed=true]{background:var(--gold);color:var(--night)}
nav{gap:4px;padding-top:12px;padding-bottom:12px;border-bottom:1px solid var(--rule)}nav button{border:0;background:none;font-size:15px;font-weight:600;padding:10px 13px}nav button[aria-current]{background:var(--sea);color:#fff}
main{padding-top:27px;padding-bottom:40px}footer{border-top:1px solid var(--rule);padding-top:20px;padding-bottom:20px;font-size:14px;color:var(--gray)}
.grid,.stats,.pair{display:grid;gap:16px}.grid{grid-template-columns:1.2fr 1fr}.pair{grid-template-columns:repeat(2,minmax(0,1fr))}.stats{grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:0 0 24px}.stats>div,article,.card,details{background:white;border:1px solid var(--rule);border-radius:12px;padding:clamp(14px,2.1vw,24px);min-width:0;overflow-wrap:anywhere}.stats>div{padding:14px 16px}.stats strong{font:normal 30px Georgia,serif;display:block;line-height:1.2}.stats span{font-size:14px;color:var(--gray)}
article+article,.mt,details{margin-top:15px}.pair article,.grid article{margin:0}.card{display:block}.note{display:block;background:var(--mist);padding:16px 20px;border-left:4px solid var(--sea);border-radius:4px 9px 9px 4px;margin:14px 0}.warn{background:var(--warm);color:var(--warn);border-left-color:#bf7e2f}
.tag{background:var(--mist);color:var(--sea);border-radius:6px;padding:4px 9px;display:inline-block;font-size:14px;font-weight:600;margin:2px 3px 2px 0}.tag.warn{background:var(--warm);color:var(--warn)}
details{padding:0}summary{font-weight:650;padding:14px 18px;border-radius:12px}details>div{padding:0 18px 17px}
code,pre{font:13px/1.6 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word}pre,code{display:block;background:#eff3f2;padding:13px;border-radius:8px}
.table{overflow:auto;margin:12px 0}table{border-collapse:collapse;width:100%;text-align:left;font-size:15px}th,td{padding:10px 12px;border-bottom:1px solid var(--rule);vertical-align:top;font-variant-numeric:tabular-nums}thead{background:#edf2ef}tr:last-child td{border-bottom:none}caption{text-align:left;font-weight:bold;margin-bottom:8px}th{font-weight:600}tbody tr:hover{background:#eef8f4}
.mission{border-top:3px solid var(--sea)}.mission h3{margin-top:12px;font:23px Georgia,serif}.mission p{margin-top:8px}.question{color:var(--sea);font-weight:650}
label{display:block;font-weight:600;margin:6px 0}input[type=range]{display:block;accent-color:var(--sea);width:100%;padding:0;height:27px}
output{font:normal 26px Georgia,serif}.bar{height:14px;background:#e6eae9;border-radius:4px;overflow:hidden;margin:5px 0 13px}.bar i{display:block;background:var(--sea);height:100%}.bar i.cost{background:#b36326}.bar i.base{background:#6d8791}
hr{border:0;border-top:1px solid var(--rule);margin:18px 0}.skip{position:absolute;left:-9999px;background:white;color:var(--night);padding:10px}.skip:focus{left:10px;top:10px}
@media(max-width:760px){.grid,.pair{grid-template-columns:1fr}.stats{grid-template-columns:repeat(2,minmax(0,1fr))}.brand{font-size:20px}.brand svg{width:30px;height:30px}.flex{gap:7px}nav button{font-size:14px;padding:8px 9px}.table{font-size:14px}.stats strong{font-size:25px}}
@media print{body,header,header p{color:#102d39;background:white}nav,button,.langs,.skip{display:none}article,.stats,.note{break-inside:avoid}}
</style>
</head>
<body>
<a class="skip" id="skip" href="#main">Skip to content</a>
<header><div class="wrap"><div class="line">
<div class="brand flex"><svg aria-hidden="true" viewBox="-24 -24 48 48" fill="none" stroke="#e9c88a" stroke-width="1.25">
<circle r="21"/><circle r="6"/><path d="M0-20 5-5 20 0 5 5 0 20-5 5-20 0-5-5Z"/><path transform="rotate(45)" d="M0-18 5-5 18 0 5 5 0 18-5 5-18 0-5-5Z"/></svg>AURARCHY Ω</div>
<div class="langs"><button id="en" lang="en" aria-label="English">EN</button><button id="fr" lang="fr" aria-label="Français">FR</button></div>
</div><div id="heading"></div></div></header>
<nav id="nav" class="wrap"></nav><main id="main" class="wrap" tabindex="-1"></main><footer id="foot" class="wrap"></footer>
<script>
'use strict';
const D=__EXPORT__;
const $=id=>document.getElementById(id);
const esc=value=>String(value??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let fr=false, view=0, wear=D.solar.wear, row=D.history.length-1, decision=Math.max(0,D.decisions.map(d=>d.action).lastIndexOf('aur-charter'));
const t=(a,b)=>fr?b:a, v=p=>t(...p), text=l=>esc(l);
const raw=(obj,title=t('Source fields','Champs sources'))=>'<details><summary>'+esc(title)+'</summary><div><pre>'+esc(JSON.stringify(obj,null,2))+'</pre></div></details>';
const tag=(x,w=false)=>'<span class="tag'+(w?' warn':'')+'">'+esc(x)+'</span>';
const tags=xs=>xs.length?xs.map(x=>tag(x)).join(' '):'—';
const note=(s,w=false)=>'<div class="note'+(w?' warn':'')+'">'+s+'</div>';
const table=(heads,rows,label)=>'<div class="table" tabindex="0"><table><caption>'+esc(label)+'</caption><thead><tr>'+heads.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map((x,i)=>i?'<td>'+esc(x)+'</td>':'<th scope="row">'+esc(x)+'</th>').join('')+'</tr>').join('')+'</tbody></table></div>';
const stats=xs=>'<div class="stats">'+xs.map(([a,b])=>'<div><strong>'+esc(a)+'</strong><span>'+esc(b)+'</span></div>').join('')+'</div>';
const select=(id,label,choices,current)=>'<label for="'+id+'">'+esc(label)+'</label><select id="'+id+'">'+choices.map((x,i)=>'<option value="'+i+'"'+(i===current?' selected':'')+'>'+esc(x)+'</option>').join('')+'</select>';
const actionName=a=>({
  'aur-revoke':['Principal revoked the permit','Révocation par le mandant'],'aur-assign':['Mission assignment','Attribution de missions'],'aur-charter':['Solar research mandate','Mandat de recherche solaire'],'aur-veto':['Founder veto','Véto du fondateur'],'aur-withdraw':['Veto lifted','Levée du véto'],'aur-suspend':['Unused permit suspended','Suspension du permis non utilisé'],'aur-run':['Isolated simulation','Simulation isolée'],'aur-recommend':['AI recommendation','Recommandation de l’IA'],'aur-reuse':['Report reuse','Partage du rapport'],
  appoint:['Governor appointment','Nomination d’un gouverneur'],constitute:['Collective governance begins','Début de la gouvernance collective'],transfer:['Transfer','Transfert'],commit:['Funded service commitment','Engagement de service financé'],recover:['Credential recovery','Récupération des accès'],set_recovery:['Prepare recovery','Préparer la récupération'],establish:['Office established','Création du bureau'],enroll:['Holder enrolled','Inscription du titulaire'],activate:['Authority activated','Activation du pouvoir'],contest:['Evidence disputed','Contestation des preuves'],resolve:['Remedy certified','Résolution certifiée'],assign:['Mission assignment','Attribution de mission'],retire:['Mission retirement','Retrait de mission'],solar:['Solar simulation','Simulation solaire'],governance:['Governance comparison','Comparaison des modes de gouvernance']
}[a]||[a,a])[fr?1:0];
const missionInfo=[
['axiom',['Constitutional continuity','Continuité constitutionnelle'],['Which rule authorizes this decision?','Quelle règle permet cette décision ?'],['Trace authority to the rule in force. Preserve ownership and the founding record.','Retrouver la règle en vigueur. Préserver les droits de propriété et le dossier fondateur.']],
['concord',['Voluntary cooperation','Coopération volontaire'],['Who may refuse or leave?','Qui peut refuser ou se retirer ?'],['Verify consent, redress, earned pay and the rights retained on exit.','Vérifier le consentement, les recours, la rémunération acquise et les droits conservés au départ.']],
['noesis',['Intelligence and invention','Intelligence et invention'],['Will the method work on a new problem?','La méthode fonctionne-t-elle sur un autre problème ?'],['Propose a better experiment and test it on unfamiliar work.','Proposer une meilleure expérience et la tester sur une tâche inédite.']],
['veritas',['Evidence and institutional memory','Preuves et mémoire institutionnelle'],['What would overturn the claim?','Quel résultat réfuterait cette affirmation ?'],['Keep contrary evidence and failures. Preserve independent reviewers’ judgment.','Conserver les faits contraires et les échecs. Préserver le jugement des évaluateurs indépendants.']],
['praxis',['Operations and service','Exploitation et service'],['Who will deliver through a handoff?','Qui assurera le service à la relève ?'],['Name the operator, verify capacity and identify when to stop accepting work.','Désigner l’exploitant, vérifier sa capacité et fixer les critères d’arrêt des nouvelles demandes.']],
['aeon',['Security and resilience','Sécurité et résilience'],['Can service survive the loss of a provider?','Le service résistera-t-il à la perte d’un fournisseur ?'],['Test recovery while preserving rights, obligations and receipts.','Tester la relève en préservant les droits, les obligations et les reçus.']],
['plenum',['Productive capital and abundance','Capital productif et abondance'],['What remains after all costs?','Que reste-t-il après tous les coûts ?'],['Identify the owner and count each realized gain once. Include upkeep and exit.','Identifier le propriétaire et compter chaque gain réalisé une seule fois. Inclure l’entretien et le retrait.']],
['horizon',['Long-term capability','Capacité à long terme'],['What can the next generation attempt?','Que pourra tenter la prochaine génération ?'],['Find the smallest experiment that could change the strategic direction.','Chercher la plus petite expérience susceptible de modifier le cap stratégique.']]
];
const historyLabel=h=>'#'+h.height+' · '+actionName(h.action);
const isOrdinary=h=>h.mode==='G'||h.mode==='ordinary';
const phase=h=>isOrdinary(h)?t('Collective','Collective'):h.mode==='B'?t('Founding mandate','Mandat fondateur'):h.mode;
const needed=h=>isOrdinary(h)&&h.seats>0?(Math.floor(2*h.seats/3)+1)+' / '+h.seats:'—';
const missionList=h=>Object.entries(h.missions||{}).map(([m,g])=>m.toUpperCase()+' Ω · '+g);
function missions(){
 const h=D.history[row], names=h.missions||{};
 $('main').innerHTML='<h2>'+t('Eight missions, one Governor body','Huit missions, un seul collège')+'</h2><p>'+t('Inspect an effective roster at any block. A seat may cover compatible missions and still casts one vote. A mission grants no authority to spend.','Consultez la composition du collège à chaque bloc. Un siège peut couvrir plusieurs missions compatibles et ne compte que pour une voix. Aucune mission ne donne le pouvoir de dépenser.')+'</p>'+
 select('snapshot',t('View after block','État après le bloc'),D.history.map(historyLabel),row)+
 '<div class="mt">'+stats([[h.seats,t('Enrolled Governors','Gouverneurs inscrits')],[needed(h),t('Minimum collective votes','Minimum de voix collectives')],[Object.keys(names).length,t('Assigned missions','Missions attribuées')],[h.due+' TEST',t('Remaining obligations','Engagements à payer')]])+'</div>'+
 note('<b>'+esc(phase(h))+'</b> · '+(isOrdinary(h)?t('Recusal never lowers the threshold. The full roster remains the denominator.','La récusation ne réduit jamais le seuil. Le calcul porte sur tout le collège.'):t('The limited TEST mandate is separate from any Governor vote.','Le mandat TEST limité reste distinct de tout vote des gouverneurs.')))+
 '<div class="pair">'+missionInfo.map(([id,title,q,d],i)=>'<article class="mission"><div class="line"><span class="label">0'+(i+1)+' / '+id.toUpperCase()+' Ω</span>'+tag(names[id]||t('Unassigned','Sans titulaire'),!names[id])+'</div><h3>'+v(title)+'</h3><p class="question">'+v(q)+'</p><p>'+v(d)+'</p></article>').join('')+'</div>';
 $('snapshot').onchange=e=>{row=Number(e.target.value);missions();$('snapshot').focus()};
}
function caseFile(){
 const charters=D.decisions.filter(d=>d.action==='aur-charter' && d.detail.case==='wing');
 if(!charters.length)return '';
 const jump=d=>'<button data-jump="'+D.decisions.indexOf(d)+'">'+esc(historyLabel(d))+'</button>';
 const tracks=charters.map(c=>{
  const events=D.decisions.filter(d=>['aur-veto','aur-withdraw','aur-suspend','aur-revoke','aur-run'].includes(d.action)&&d.detail.version===c.detail.version);
  const terminal=events.find(d=>['aur-suspend','aur-revoke','aur-run'].includes(d.action));
  const status=terminal?actionName(terminal.action):D.history[D.history.length-1].height>c.detail.expires?t('Expired','Expiré'):t('No execution recorded','Exécution non consignée');
  const end=events.find(d=>d.action==='aur-run');
  return '<div class="mt"><b>V'+esc(c.detail.version)+' · '+esc(status)+'</b><div class="flex">'+[c,...events].map(jump).join('')+'</div>'+
   (end?'<p>'+t('Saving booked','Économie comptabilisée')+' · '+esc(end.detail.output.booked)+'</p>':'<small>'+t('Last permitted block','Dernier bloc autorisé')+' #'+esc(c.detail.expires)+'</small>')+'</div>'
 }).join('');
 const executed=D.decisions.find(d=>d.action==='aur-run');
 const settlement=executed&&D.history.find(h=>h.height>executed.height&&h.action==='transfer'&&h.due===0);
 const run=executed&&D.history.find(h=>h.height===executed.height);
 const previous=run&&D.history.find(h=>h.height===run.height-1);
 return '<article class="mt"><span class="label">'+t('Class C · Case history','Classe C · Historique du dossier')+'</span><h2>'+t('One comparison, four mandates','Une comparaison, quatre mandats')+'</h2><p>'+t('Each version reserves up to 1 TEST. Only the completed run earns a payment. Select a block to inspect the signer roles and terms.','Chaque version réserve au plus 1 TEST. Seule la simulation terminée donne lieu à un paiement. Sélectionnez un bloc pour consulter les rôles des signataires et les conditions.')+'</p>'+
 '<div class="pair">'+tracks+'</div>'+
 (settlement&&previous?note('<b>#'+esc(settlement.height)+' · '+t('Settled','Règlement effectué')+'</b><br>'+esc(previous.due)+' TEST '+t('for the watch1 office','pour le bureau watch1')+' + '+esc(run.due-previous.due)+' TEST '+t('for the simulation','pour la simulation')+' = '+esc(run.due)+' TEST. '+t('No outstanding balance. No equipment purchase.','Solde dû nul. Aucun achat de matériel.')):'')+
 '<div class="flex"><button data-page="2">'+t('Explore wear costs','Explorer le coût de l’usure')+'</button><button data-page="4">'+t('See transfers and balances','Voir les transferts et les soldes dus')+'</button></div></article>';
}
function decisions(){
 const d=D.decisions[decision], last=D.history[D.history.length-1], n=D.history.length;
 $('main').innerHTML=stats([[n,t('Recorded blocks','Blocs consignés')],[last.seats,t('Governor seats','Sièges de gouverneur')],[Object.keys(D.refusals).length,t('Expected refusals','Refus attendus')],[last.due+' TEST',t('Remaining obligations','Engagements à payer')]])+
 '<div class="grid"><article><span class="label">'+t('Decision record','Dossier de décision')+'</span><h2>'+t('Who acted, and under which limits?','Qui a agi et dans quelles limites ?')+'</h2>'+
 (d?select('record',t('Choose a recorded event','Choisir un événement'),D.decisions.map(historyLabel),decision)+
 (d.action==='aur-charter'?note('<b>'+t('Class C · One simulation · 1 TEST','Classe C · Une simulation · 1 TEST')+'</b><br>'+t('The human principal authorizes one isolated run by the agent. The reserve covers the provider. No purchases, new data access or subdelegation. The inventor recuses from collective judgment.','Le mandant humain autorise une simulation isolée par l’agent. La réserve couvre le prestataire. Aucun achat, accès à de nouvelles données ni sous-délégation. L’inventeur se récuse du vote collectif.')):'')+
 '<hr><h3>'+t('Mission leads','Responsables de mission')+'</h3>'+tags(Object.entries(d.leads||{}).map(([k,v])=>k.toUpperCase()+' · '+v))+
 '<p class="muted">'+t('Only the relevant missions are shown. A lead has no additional vote.','Seules les missions concernées figurent ici. Un responsable ne dispose d’aucune voix supplémentaire.')+'</p><h3>'+t('Recorded capacities','Rôles consignés')+'</h3>'+tags(d.roles||[])+
 (d.action==='aur-charter'?'<p>'+t('The model assumes equal reliability and backup coverage. No field recovery was tested. A suspended permit requires fresh authorization before execution.','La simulation suppose des niveaux de fiabilité et de relève équivalents. Aucune reprise sur le terrain n’a été testée. Après une suspension, une nouvelle autorisation s’impose.')+'</p>':'')+
 raw(d.detail,t('Inspect the decision fields','Consulter le détail de la décision')):'—')+
 '</article><article><span class="label">R3.8 / A27 + A28</span><h2>'+t('How authority changes','Évolution des pouvoirs')+'</h2><p>'+t('The Founder sets direction and establishes new offices. Governors authorize implementation under the rules in force. An AI may propose an improvement and execute authorized work.','Le fondateur fixe le cap et crée les nouveaux bureaux. Les gouverneurs autorisent la mise en œuvre selon les règles en vigueur. Une IA peut proposer des améliorations et réaliser le travail autorisé.')+'</p>'+
 note(t('Office creation, holder enrollment and activation are separate decisions. A title alone changes none of them.','La création d’un bureau, l’inscription du titulaire et l’activation sont distinctes. Un titre ne modifie aucune de ces décisions.'))+
 '<p>'+t('Reviewers may refuse. Owners and custodians control their own approvals. Validators certify effects separately. Existing debts survive suspension.','Les évaluateurs peuvent refuser. Propriétaires et dépositaires gardent la maîtrise de leurs autorisations. Les validateurs certifient les effets séparément. Les dettes existantes survivent à une suspension.')+'</p></article></div>'+
 caseFile()+'<details><summary>'+t('How to distinguish decision classes A–E','Comment distinguer les classes de décision A à E')+'</summary><div>'+table([t('Class','Classe'),t('Scope under R3.8','Portée selon R3.8')],[
 ['A',t('Routine activity within existing authority.','Opération courante dans les limites établies.')],['B',t('Compatible technical change with prescribed review.','Modification technique compatible avec examen requis.')],['C',t('Material change. Founder, Governor and reviewer approvals plus all applicable consents, subject to narrow constitutional routes.','Modification substantielle. Accord du fondateur, des gouverneurs et des évaluateurs, ainsi que les consentements requis, sous réserve des voies constitutionnelles particulières.')],['D',t('Constitutional change under the predecessor procedure. Initial adoption follows Article 21.','Changement constitutionnel selon la procédure antérieure. L’adoption initiale relève de l’article 21.')],['E',t('Violation of Article 3. Refuse even with unanimous support.','Violation de l’article 3. Refuser même en cas d’unanimité.')]],t('Apply the strictest route to connected effects.','Appliquer la voie la plus stricte aux effets liés.'))+'</div></details>';
 if(d)$('record').onchange=e=>{decision=Number(e.target.value);decisions();$('record').focus()};
}
const signed=x=>x>0?'+'+x:x<0?'−'+Math.abs(x):'0';
function solar(){
 const s=D.solar;
 $('main').innerHTML='<span class="label">'+t('Illustration · one season','Exemple · une saison')+'</span><h2>'+t('Would the solar wing pay off?','L’aile solaire serait-elle rentable ?')+'</h2>'+
 '<div class="grid"><article><h3>'+t('The recorded comparison','La comparaison consignée')+'</h3><p>'+t('Equal useful energy and reliability are assumptions. Illustrative costs include freight, installation, backup, maintenance and removal. No field costs were measured.','L’énergie utile et la fiabilité sont supposées égales. Les coûts fictifs couvrent le transport, l’installation, la relève, l’entretien et le retrait. Aucun coût réel mesuré.')+'</p>'+
 table([t('Site','Site'),t('Alternative','Solution actuelle'),t('Wing','Aile'),t('Difference','Économie')],[[t('Local','Local'),s.local.alternative,s.local.wing,signed(s.local.saving)],[t('Remote','Éloigné'),s.remote.alternative,s.remote.wing,signed(s.remote.saving)],[t('Remote + wear','Éloigné + usure'),s.adverse.alternative,s.adverse.wing,signed(s.adverse.saving)]],t('Illustrative cost units','Unités de coût fictives'))+
 note(t('Keep the local supply. Simulate the remote wing only. In the adverse case, added wear erases the benefit. Keep the remote alternative too.','Conserver la solution locale. Simuler uniquement l’aile en site éloigné. Dans le scénario défavorable, l’usure annule le gain. Conserver aussi la solution du site éloigné.'),true)+
 '<p>'+t('The research mandate reserved 1 TEST for the provider, payable on completion. The equipment was never purchased. No projected saving was booked.','Le mandat de recherche réservait 1 TEST au prestataire, payable à la fin du travail. Aucun équipement acheté, aucune économie prévue comptabilisée.')+'</p></article>'+
 '<article><h3>'+t('Try a different wear cost','Modifier le coût de l’usure')+'</h3><label for="wear">'+t('Extra cost at the remote site','Surcoût au site éloigné')+'</label><div class="line"><output id="amount" for="wear"></output><small>'+t('Explorer only','Exploration uniquement')+'</small></div>'+
 '<input type="range" id="wear" min="0" max="50" step="1" value="'+esc(wear)+'"><div class="flex" id="presets">'+[0,s.break_even,s.wear].map((x,i)=>'<button data-n="'+x+'">'+[t('Base','Base'),t('Break-even','Seuil'),t('Adverse','Défavorable')][i]+' '+x+'</button>').join('')+'</div><hr><div id="bars" aria-live="polite"></div><small>'+t('Changing this value does not affect the signed record. Cost units are separate from TEST.','Ce réglage ne modifie pas le dossier signé. Les unités de coût sont distinctes des TEST.')+'</small></article></div>'+
 '<article class="mt"><h3>'+t('What would justify another review?','Qu’est-ce qui justifierait un nouvel examen ?')+'</h3><p>'+t('Seek independent wear and backup evidence. Keep existing service available if a site declines. Stop if rights, consent, coverage or recovery are missing. Deployment needs class C or stricter approval.','Obtenir des preuves indépendantes sur l’usure et la relève. Maintenir le service si un site refuse. Arrêter en cas de droits, de consentement, de financement ou de reprise insuffisants. Le déploiement exige une autorisation de classe C ou plus stricte.')+'</p></article>'+raw(s);
 function render(){
   const wing=s.remote.wing+wear, base=s.remote.alternative, gap=base-wing;
   const bar=(name,n,cls)=>'<div class="line"><span>'+name+'</span><b>'+n+'</b></div><div class="bar"><i class="'+cls+'" style="width:'+n*100/(s.remote.wing+50)+'%"></i></div>';
   $('amount').textContent='+'+wear;
   $('bars').innerHTML=bar(t('Alternative','Solution actuelle'),base,'base')+bar(t('Wing + wear','Aile + usure'),wing,gap<=0?'cost':'')+note('<b>'+signed(gap)+'</b> · '+(gap>0?t('Advantage remains. Simulation only.','Avantage maintenu. Simulation seulement.'):gap===0?t('Break-even. Retain current service.','Seuil atteint. Maintenir le service.'):t('Higher cost. Retain current service.','Coût supérieur. Maintenir le service.')),gap<=0);
 }
 $('wear').oninput=e=>{wear=Number(e.target.value);render()};
 $('presets').onclick=e=>{if(e.target.dataset.n!==undefined){wear=Number(e.target.dataset.n);$('wear').value=wear;render()}};render();
}
function governance(){
 const g=D.governance, names={unchanged:t('Unchanged','Inchangé'),reuse:t('Share the report','Rapport partagé'),new:t('Add an office','Ajouter un bureau'),shortcut:t('Skip a review','Omettre un examen')}, arms=Object.entries(g.arms);
 const outcome=k=>v(({refer:['Refer','Soumettre'],refuse:['Refuse','Refuser'],recuse:['Recuse','Se récuser'],hold:['Hold','Suspendre']})[k]||[k,k]);
 $('main').innerHTML='<span class="label">A24 / A26 / A28</span><h2>'+t('Can two reviews use one report?','Deux examens peuvent-ils partager un rapport ?')+'</h2>'+
 '<article><p>'+t('The same four cases pass through each process. Each report, judgment or handoff counts as one unit of work. Time and costs are modeled.','Chaque processus traite les quatre mêmes cas. Chaque rapport, jugement ou transmission compte pour une unité de travail. Durée et coûts sont modélisés.')+'</p>'+
 table([t('Approach','Approche'),t('Reports','Rapports'),t('Judgments','Jugements'),t('Handoffs','Transmissions'),t('Work','Travail'),t('Errors','Erreurs'),t('Refusal upheld','Refus respecté')],arms.map(([id,x])=>[names[id],x.reports,x.judgments,x.handoffs,x.work,x.errors,x.refusal?t('Yes','Oui'):t('No','Non')]),t('Matched workload','Charge comparable'))+
 note('<b>'+esc(names[g.recommendation])+'</b> · '+t('Reuse the evidence if authorized. Both reviewers retain their own judgment. Retire only the duplicate report.','Réutiliser les preuves si cela est autorisé. Chaque évaluateur garde son jugement. Supprimer uniquement le rapport en double.'))+
 table([t('Approach','Approche'),t('Clear','Sans obstacle'),t('Objection','Objection'),t('Conflict','Conflit'),t('Recovery failed','Échec de reprise')],arms.map(([id,x])=>[names[id],...['clear','refusal','conflict','failed_recovery'].map(k=>outcome(x.outcomes[k]))]),t('Decisions by case','Décisions par cas'))+
 '<p>'+t('Reject a shortcut that removes a refusal or conceals a conflict. Keep the original process until equivalence and authorization are established.','Refuser tout raccourci qui supprime un refus ou dissimule un conflit. Maintenir le processus initial jusqu’à confirmation de l’équivalence et de l’autorisation.')+'</p></article>'+raw(g);
}
function timeline(){
 const rows=D.history.map(h=>[h.height,actionName(h.action),phase(h),needed(h),h.founder?t('Yes','Oui'):t('No','Non'),h.due,Object.keys(h.missions||{}).length]);
 $('main').innerHTML='<h2>'+t('One continuous history','Un historique continu')+'</h2><p>'+t('The Founder column marks a signature on a block’s action. Initial admission is recorded separately. The threshold uses the complete enrolled roster.','La colonne Fondateur indique une signature de l’action du bloc. L’admission initiale est consignée séparément. Le seuil utilise tous les sièges inscrits.')+'</p>'+
 '<article>'+table([t('Block','Bloc'),t('Action','Action'),t('Authority','Autorité'),t('Threshold','Seuil'),t('Founder','Fondateur'),t('Due · TEST','Dû · TEST'),t('Missions','Missions')],rows,t('Certified TEST events','Événements TEST certifiés'))+'</article>';
}
function evidence(){
 const rejected=Object.entries(D.refusals);
 $('main').innerHTML='<h2>'+t('What was checked?','Qu’a-t-on vérifié ?')+'</h2>'+
 note(t('All signing roles in this rehearsal shared one operator. Separate signatures do not prove independent control, real appointments or operational readiness.','Dans cet exercice, un seul exploitant contrôlait les rôles signataires. Des signatures distinctes ne prouvent ni contrôle indépendant, ni nomination réelle, ni aptitude à l’exploitation.'),true)+
 '<article><h3>'+t('Review identities','Identifiants de la revue')+'</h3><p>'+t('Compare these values with independently obtained records. This offline reader displays a saved export. Use the separate verifier for cryptographic replay.','Comparer ces valeurs à des références indépendantes. Ce lecteur hors ligne affiche une copie enregistrée. Utiliser le vérificateur distinct pour la relecture cryptographique.')+'</p>'+
 [['source',t('R3.8 base revision','Révision de référence R3.8')],['proposal',t('Proposal · SHA-256','Proposition · SHA-256')],['build',t('Build commitment · SHA-256','Empreinte du logiciel · SHA-256')],['origin',t('TEST origin','Origine TEST')],['tip',t('Last certified block','Dernier bloc certifié')]].map(([k,title])=>'<details><summary>'+title+'</summary><div><code>'+esc(D[k])+'</code></div></details>').join('')+'</article>'+
 '<article><label for="search">'+t('Find a refusal by name or reason','Chercher un refus par nom ou motif')+'</label><div class="flex"><input type="search" id="search" placeholder="e.g. founder"><span id="total" aria-live="polite"></span></div><div id="filtered"></div></article>';
 $('search').placeholder=t('Try “founder”','Exemple « founder »');
 function update(){const query=$('search').value.toLowerCase(), rows=rejected.filter(r=>r.join(' ').toLowerCase().includes(query));$('total').textContent=rows.length+' / '+rejected.length;$('filtered').innerHTML=table([t('Case','Cas'),t('Reason','Motif')],rows,t('Recorded refusals · original wording','Refus consignés · libellés originaux'))}
 $('search').oninput=update;update();
}
function draw(){
 document.documentElement.lang=fr?'fr':'en';
 $('skip').textContent=t('Skip to content','Aller au contenu');
 $('en').setAttribute('aria-pressed',!fr);$('fr').setAttribute('aria-pressed',fr);
 $('heading').innerHTML='<h1>'+t('The Eight Great Offices of Evolution','Les huit grands offices de l’évolution')+'</h1><div class="label">SOVEREIGN Ω　 /　 R3.8　 /　 '+t('Private TEST','TEST privé')+'</div><p>'+t('Explore a disposable governance rehearsal. The proposed missions grant no authority. All identities are test fixtures.','Explorez un exercice de gouvernance temporaire. Les missions proposées ne confèrent aucun pouvoir. Toutes les identités sont fictives.')+'</p>';
 $('nav').setAttribute('aria-label',t('Sections','Rubriques'));
 $('nav').innerHTML=[t('Decisions','Décisions'),t('Mission map','Missions'),t('Solar wing','Aile solaire'),t('Governance','Gouvernance'),t('History','Historique'),t('Evidence','Preuves')].map((name,i)=>'<button data-index="'+i+'"'+(i===view?' aria-current="page"':'')+'>'+name+'</button>').join('');
 $('foot').textContent=t('Offline review · Original technical fields are preserved. No signing, purchases, live connection or adoption.','Examen hors ligne · Les données techniques originales sont conservées. Aucune signature, aucun achat, aucune connexion au réseau ni adoption.');
 [decisions,missions,solar,governance,timeline,evidence][view]();
}
$('main').onclick=e=>{
 const data=e.target.dataset;
 if(data.jump!==undefined){decision=Number(data.jump);view=0;draw();$('record').focus()}
 if(data.page!==undefined){view=Number(data.page);draw();$('main').focus()}
};
$('en').onclick=()=>{fr=false;draw()};$('fr').onclick=()=>{fr=true;draw()};
$('nav').onclick=e=>{if(e.target.dataset.index!==undefined){view=Number(e.target.dataset.index);draw();$('main').focus({preventScroll:true})}};
draw();
</script></body></html>'''


def main(root):
    record = json.loads((root/'viewer.json').read_text())
    for key in ('history','origin','tip','solar','governance','refusals','source','build','proposal','decisions'):
        if key not in record:
            raise ValueError('Missing export field '+key)
    if not record['history']:
        raise ValueError('Missing certified history')
    literal = json.dumps(record, ensure_ascii=True, allow_nan=False, separators=(',',':')).replace('<', r'\u003c')
    (root/'AURARCHY.html').write_text(PAGE.replace('__EXPORT__',literal),encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
