/* Local decision preparation and historical inspection only. No signer or transport. */
(() => {
'use strict';
const R=globalThis.OmegaRules, $=id=>document.getElementById(id);
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
let L=0, view='decisions', role=0, work='W01', phase='founding', height=12, trial='T01', query='';
let draft=null, observations={}, review=null, historyStack=[];
const t=(en,fr)=>L?fr:en, lang=()=>t('en','fr');
const button=(title,key,value,attributes='')=>`<button data-${key}="${esc(value)}" ${attributes}>${esc(title)}</button>`;
const choices=(items,value,id,label)=>`<label>${esc(label)}<select id="${id}">${items.map(([k,name])=>`<option value="${esc(k)}" ${String(k)===String(value)?'selected':''}>${esc(name)}</option>`).join('')}</select></label>`;
const field=(key,label,value='',required=true)=>`<label>${esc(label)}<input autocomplete="off" inputmode="numeric" pattern="0|[1-9][0-9]*" id="${key}" value="${esc(value)}" ${required?'required':''}></label>`;
const dl=rows=>'<dl>'+rows.map(([key,value])=>`<dt>${esc(key)}</dt><dd>${value}</dd>`).join('')+'</dl>';
const list=items=>'<ul>'+items.map(v=>`<li>${esc(v)}</li>`).join('')+'</ul>';
const intro=(tag,title,body)=>`<div class="intro"><div class="eyebrow">${esc(tag)}</div><h1>${esc(title)}</h1><p>${esc(body)}</p></div>`;
const links=ids=>`<div class="tabs">${ids.map(id=>button(id,'ref',id)).join('')}</div>`;
const roles=[
  ['Founder','Fondateur',[1,2,3,4,5,7,9,10,11,12,14,18]],
  ['Governor · AURARCHY Ω','Gouverneur · AURARCHY Ω',[8,9,3,2,5,7,11,18]],
  ['Independent reviewer','Examen indépendant',[4,10,11,12,13,18,19]],
  ['Custodian','Garde des actifs',[6,5,14,4,10]],
  ['Operator','Exploitation',[17,19,6,9,16]],
  ['Participant','Participation',[15,12,14,16]],
  ['Agent principal','Responsable d’un agent',[16,15,12,14]],
  ['Claimant','Requérant',[12,13,14,6]]
];
// Preserve a supported perspective. Choose an explicit reader when crossing
// roles, independent of the order in which the menu happens to list them.
const readerFor={
 W01:0,W02:0,W03:0,W04:0,W05:1,W06:3,W07:0,W08:1,W09:0,W10:2,
 W11:1,W12:7,W13:2,W14:5,W15:5,W16:6,W17:4,W18:2,W19:2
};
const ids=i=>roles[i][2].map(n=>'W'+String(n).padStart(2,'0'));
function W(id){
 const record=R.workflows.find(w=>w.id===id);
 return evidence.tasks?.[id]?{...record,label:evidence.tasks[id].task}:record;
}
// The operational examples have a certified starting point. Preparation is
// outside the ledger and "first" identifies the initial ordinary boundary.
const phases=['founding','gap','first','ordinary','lost'];
const phaseName=p=>R.explain('W01',{phase:p,lang:lang()}).authority;
const titles=()=>({decisions:t('Decisions','Décisions'),...(evidence.runs?{histories:t('TEST histories','Historiques TEST')}:{}),handoff:t('Handoff · #433','Transition · nº 433'),sources:t('Sources','Sources'),trials:t('Operating trials','Essais opérationnels'),workload:t('Workload','Charge de travail'),guide:t('Quickstart','Démarrage')});
const inputs={seats:'0',conflicted:'0',yes:'0',amount:'100',fee:'9',limit:'220',used:'0',reserved:'0',mission:'AXIOM',account:'treasury',scope:'specific',admission:'fresh',conflict:'unknown',language:'unknown'};
const financial=()=>['W05','W06','W15','W16'].includes(work);
const accountNames=()=>({frontier:'FRONTIER',security:t('Network Security','Sécurité du réseau'),ecosystem:t('Ecosystem','Écosystème'),treasury:t('Treasury','Trésorerie'),personal:t('Founder · personal','Fondateur · personnel')});
const phasePresets={W10:'gap',W11:'founding',W08:'ordinary',W04:'founding',W09:'founding'};
function changeWork(id){
  work=id; draft=null;review=null;inputs.conflict='unknown';inputs.language='unknown';inputs.yes='0';
  inputs.admission='fresh';
 if(phasePresets[id])phase=phasePresets[id];
  if(id==='W11')Object.assign(restoreExample,{body:'reviewers',loss:'two',condition:'qualified'});
  if(id==='W04')Object.assign(inputs,{seats:'0',conflicted:'0',yes:'0'});
  if(id==='W08'||id==='W09')Object.assign(inputs,{seats:'4',conflicted:'0',yes:'0'});
  if(id==='W15'||id==='W16')inputs.account='personal';
  if((id==='W05'||id==='W06')&&inputs.account==='personal')inputs.account='treasury';
}
// Opt-in, local visibility only. Never record a query, draft, filename or wall clock.
const capture={running:false,role:'0',rows:[],started:null,context:null};
function closeSpan(){
 if(capture.started===null)return;
 const ms=Math.max(0,Math.round(performance.now()-capture.started));
 capture.started=null;
 capture.rows.push({sequence:capture.rows.length+1,...capture.context,visible_ms:ms});
}
function beginSpan(){
 if(!capture.running||document.hidden||capture.started!==null)return;
 capture.context={role:capture.role,language:view==='decisions'&&dualGuide&&$('otherGuide')?'both':lang(),
  section:view==='decisions'?work:view==='trials'&&evidence.trials?'trial-'+trial:'guide'};
 capture.started=performance.now();
}
function rotateSpan(){closeSpan();beginSpan()}
function timerPanel(){
 const opened=$('captureOptions')?.open,started=capture.running||capture.rows.length>0;
 const subjects=[t('All roles','Tous les rôles'),...operators()];
 $('capture').innerHTML=`<details id="captureOptions" ${opened?'open':''}><summary>${t('Optional visible time','Temps visible facultatif')} ·
 ${capture.running?t('Recording locally','Enregistrement local'):started?t('Paused','En pause'):t('Off','Désactivé')}</summary>
 <p>${t('Record only the selected role, language, section and visible milliseconds. Hidden tabs are excluded. This measures neither human effort nor success. Nothing is sent.','Seuls le rôle choisi, la langue, la section et les millisecondes visibles sont enregistrés. Les onglets masqués sont exclus. Cette durée ne mesure ni l’effort humain ni la réussite. Aucun envoi.')}</p>
 ${choices(subjects.map((v,i)=>[i,v]),capture.role,'captureRole',t('Observed role · independent of screen perspective','Rôle observé · distinct du point de vue affiché'))}
 <div class="tabs">${button(capture.running?t('Pause','Pause'):started?t('Resume','Reprendre'):t('Start','Démarrer'),'timer','switch')}
 ${button(t('Pause and export JSON','Suspendre et exporter JSON'),'timer','export',started?'':'disabled')}
 ${button(t('Discard','Effacer'),'timer','clear',started?'':'disabled')}</div>
 </details>`;
}
function timerAction(key){
 closeSpan();
 capture.running=key==='switch'&&!capture.running;
 if(key==='clear')capture.rows=[];
 if(key==='export')save('guide-local.json',{schema:'R318-visible-v1',observations:capture.rows});
 beginSpan();timerPanel();
 document.querySelector('[data-timer="'+(key==='clear'?'switch':key)+'"]').focus();
}
document.addEventListener('visibilitychange',()=>document.hidden?closeSpan():beginSpan());
window.addEventListener('pagehide',()=>{closeSpan();capture.running=false;timerPanel()});

function draw(focus=true){
  document.documentElement.lang=lang();
  $('lang').textContent=t('Français','English'); $('lang').lang=t('fr','en');
  $('skip').textContent=t('Skip to main content','Aller au contenu');
  $('recover').textContent=t('Lost access?','Accès perdu ?');
  $('notice').textContent=t('Offline TEST · Unsigned review · No live connection, signing or submission','TEST hors ligne · Projet non signé · Aucune connexion, signature ou transmission');
  $('nav').innerHTML=Object.entries(titles()).map(([id,name])=>button(name,'view',id,view===id?'aria-current="page"':'')).join('');
  $('nav').setAttribute('aria-label',t('Main navigation','Navigation principale'));
  $('foot').innerHTML=`<p>SOVEREIGN Ω · ${esc(evidence.edition||R.version)} · ${t('Local memory only. Export any work before closing. No keys, identity documents or private evidence.','Mémoire locale seulement. Exportez avant de fermer. Aucune clé, pièce d’identité ou preuve privée.')}</p>`;
  $('close').textContent=t('Close','Fermer');
  ({decisions,handoff,histories,sources,trials,workload,guide})[view]();
  if(view==='decisions')findTask();
  rotateSpan();timerPanel();
  if(focus){$('main').focus({preventScroll:true});window.scrollTo(0,0)}
}
function briefing(){
  if(role===0 && work==='W01' && evidence.runs){
   const blocks=evidence.runs[primary].blocks;
   const jump=(test,label)=>{const hit=blocks.find(test);return hit?button('H'+hit.height+' · '+label,'inspect',hit.height):''};
   return `<section class="card hero"><div class="eyebrow">${t('Strategic review · No approval requested','Examen stratégique · Aucune approbation demandée')}</div>
   <h2>${t('What can continue if quorum is lost?','Que maintenir en cas de perte de quorum ?')}</h2>
   <p>${t('Keep unaffected operations running. Separate the funded commitment from the right to pay. Reserve fresh decisions for authorized people.','Maintenir les opérations non touchées. Distinguer l’engagement financé du droit de payer. Réserver les nouvelles décisions aux personnes habilitées.')}</p>
   <div class="tabs">${jump(b=>b.effectId==='bridge:1',t('Partial payment','Paiement partiel'))}
   ${jump(b=>b.before==='lost'&&b.action==='settle',t('Retained authority','Pouvoir maintenu'))}
   ${jump(b=>b.height===blocks.length,t('Latest outcome','Dernier résultat'))}</div></section>
   <details><summary>${t('Alternative, cost and risk','Autre option, coût et risque')}</summary>
   <p>${t('Approve a single exact order if coverage is narrow. A reusable grant reduces repeated decisions but adds renewal and monitoring. Hold affected debits when authority becomes uncertain. Keep the obligation recorded.','Privilégier un ordre exact pour un besoin ponctuel. Une autorisation réutilisable réduit les décisions répétées mais exige suivi et renouvellement. Suspendre tout débit touché en cas de doute sur les pouvoirs. Conserver la créance.')}</p>
   <p>${t('TEST only. No real debit. Field costs and workload are unknown. Neither option supplies missing approval.','TEST seulement. Aucun débit réel. Coûts et charge sur le terrain inconnus. Chaque option exige des accords valides.')}</p>
   ${button(t('Compare workload','Comparer la charge'),'view','workload')}${links(['9.17','12.3','12.6','A34','Q24','Q25','Q26'])}</details>`;
  }
  if(role===0 && work==='W01')return `<section class="card hero"><div class="eyebrow">${t('Strategic question · proposed','Question stratégique · proposition')}</div>
  <h2>${t('Who protects the office if the mandate ends first?','Qui protège la fonction si le mandat expire en premier ?')}</h2>
  <p>${t('Keep the independent recovery plan until first constitution or its own earlier expiry. Retire every unused founding approval. Preserve earned claims.','Maintenir le plan indépendant jusqu’à la première constitution du collège ou son expiration antérieure. Annuler les autorisations fondatrices inutilisées. Préserver les créances acquises.')}</p>
  ${button(t('Inspect the continuity route','Examiner la voie de continuité'),'work','W10')} ${button(t('See the earlier handoff','Voir le transfert antérieur'),'view','handoff')}</section>
  <details open><summary>${t('Alternatives, exposure and decision boundary','Autres options, risques et prise d’effet')}</summary>
  ${dl([[t('Alternative','Autre option'),t('Constitute a capable Governor body before expiry. This requires willing, eligible people in time and leaves a gap if readiness slips.','Constituer un collège opérationnel avant l’échéance. Il faut des personnes admissibles et consentantes à temps. Un retard laisse un vide.')],
  [t('Trade-off','Compromis'),t('Independent continuity needs prior enrollment and renewed coverage. If proof is lost, hold only affected acts.','La continuité indépendante exige une inscription préalable et un renouvellement. En cas de perte de preuve, bloquer les seuls actes touchés.')],
  [t('Cost','Coût'),t('C$0 authorized for this review. Future operating cost unknown. No new reserve debit.','0 $ CA autorisé pour cet examen. Coût d’exploitation futur inconnu. Aucun nouveau débit.')],
  [t('Effect','Effet'),t('A policy preference only. No binding language, predecessor approval, adoption or effective height established here.','Simple préférence. Ici, aucune langue faisant foi, autorisation antérieure, adoption ou hauteur d’effet établie.')]])}
  ${links(['9.16','9.18','D5.9','21.4'])}</details>`;
  if(work==='W09')return `<section class="card"><h2>${t('The first qualifying boundary','Le premier point admissible')}</h2>
 <p>${t('Check the prior Founder instruction, full opening roster and independent capacity to refuse. In this example the last appointment satisfies readiness. The predecessor certifies the appointment and handoff together. Nobody can defer that transition or obtain another vote.','Vérifiez la directive préalable du fondateur, l’effectif initial complet et la capacité indépendante de refuser. Dans cet exemple, la dernière nomination remplit les conditions. Le prédécesseur certifie ensemble la nomination et le transfert. Nul ne peut reporter ce transfert ou exiger un vote de plus.')}</p>
 <p>${t('If the boundary is disputed, preserve the last certificate. Hold affected acts. An opinion here cannot trigger, delay or reverse a handoff.','Si ce point est contesté, conservez le dernier certificat. Suspendez les actes touchés. Un avis ici ne peut déclencher, retarder ni annuler le transfert.')}</p></section>`;
 if(work==='W12')return `<section class="card"><h2>${t('Start without the lost device','Commencer sans l’appareil perdu')}</h2>
  <p>${t('Choose a route and save a request outline. No login is needed here. No verified intake endpoint is connected.','Choisissez une voie et conservez un projet de demande. Aucun accès préalable requis ici. Aucun guichet vérifié connecté.')}</p>
  <ol><li>${t('Find the independent intake service through a separately authenticated directory. Keep evidence private even when requesting public assistance.','Identifiez le guichet indépendant dans un répertoire authentifié séparément. Gardez vos preuves privées même lors d’une demande d’aide publique.')}</li>
  <li>${t('Present the act, grounds and remedy privately. Obtain a receipt, an independent reviewer, the next update and appeal route.','Présentez l’acte, les motifs et la réparation en privé. Obtenez un reçu, un examen indépendant, la prochaine échéance et la voie d’appel.')}</li>
  <li>${t('A petition grants no authority. Only a competent decision and certified effect can change access.','La demande ne confère aucun pouvoir. Seules une décision compétente et sa certification peuvent modifier l’accès.')}</li></ol>
  <p>${t('For a challenge, count from actual receipt. Seek acknowledgment and independent assignment within 7 calendar days, updates every 7 days or sooner and reasons or escalation by day 30. Escalate a missed deadline.','En cas de contestation, compter dès réception effective. Demander un accusé et une attribution indépendante sous 7 jours civils, des nouvelles au moins tous les 7 jours et des motifs ou un renvoi sous 30 jours. Signaler tout retard.')}</p>${links(['10.3','10.4'])}
  ${button(t('Prepare a private request outline','Préparer une demande confidentielle'),'petition','protected','class="primary"')} ${button(t('Request public routing only','Demander une orientation publique'),'petition','public')}</section>`;
  if(work==='W17'||work==='W19')return `<section class="card"><h2>${t('Operational readback','État de l’exploitation')}</h2>
  ${dl([[t('Health and resources','Santé et ressources'),t('Offline. Capacity and commitments unmeasured.','Hors ligne. Capacité et engagements non mesurés.')],
  [t('Signer and witnesses','Signataire et témoins'),t('Exclusivity and freshness unverified.','Exclusivité et actualité non vérifiées.')],
  [t('Replacement','Remplacement'),t('Hold. Verify old host exclusion, history continuity, STOP owner and cost before changing hosts.','Suspendre. Vérifier l’exclusion de l’ancien hôte, la continuité, la responsabilité d’arrêt et le coût avant le changement.')]])}</section>`;
  if(work==='W15')return `<section class="card"><h2>${t('No confirmation?','Aucune confirmation ?')}</h2><p>${t('Keep the original operation reference. Query the same network through a second verified reader. Until you match the certificate, payee, amount and fee, the outcome remains unknown. Never pay again just to check.','Gardez la référence initiale. Consultez le même réseau par un second lecteur vérifié. Sans concordance du certificat, du bénéficiaire, du montant et des frais, le résultat reste inconnu. Ne repayez jamais pour vérifier.')}</p>${button(t('Inspect an example receipt','Examiner un exemple de reçu'),'height',49)}</section>`;
  return '';
}
const exampleWindow={before:'12',last:'14',ruling:'20',minimum:'2',interval:'60',deadline:'120',observations:'20,45,60',upheld:'yes'};
function clockPanel(){
 if(work!=='W13')return '';
 const labels=[['before',t('Hold height','Hauteur du blocage')],['last',t('Original last height','Dernière hauteur initiale')],['ruling',t('Ruling height','Hauteur de décision')],['minimum',t('Minimum later heights','Hauteurs ultérieures minimales')],['interval',t('Minimum elapsed seconds','Délai minimal en secondes')],['deadline',t('Earlier binding limit · seconds','Limite contraignante · secondes')]];
 return `<section class="card"><h2>${t('Inspect a disputed recovery window','Examiner le délai après contestation')}</h2>
 <p>${t('Illustrative values for one valid hold and one generation. Count seconds from the ruling. Enter one observation per subsequent certified height, starting with the next block.','Valeurs illustratives pour un blocage valable et une génération. Comptez les secondes depuis la décision. Saisissez une observation par hauteur certifiée ultérieure, dès le bloc suivant.')}</p>
 <div class="trio">${labels.map(([k,label])=>field(k,label,exampleWindow[k])).join('')}</div>
 <label>${t('Elapsed seconds at each height, separated by commas','Secondes écoulées à chaque hauteur, séparées par des virgules')}<input id="observations" autocomplete="off" value="${esc(exampleWindow.observations)}"></label>
 ${choices([['yes',t('Plan upheld','Plan confirmé')],['no',t('Plan denied','Plan refusé')]],exampleWindow.upheld,'upheld',t('Independent ruling','Décision indépendante'))}
 <div id="windowResult" aria-live="polite"></div>
 <p>${t('A timing calculation supplies no activation consent. Calendar review deadlines continue separately.','Ce calcul ne donne aucun accord d’activation. Les échéances calendaires de révision continuent séparément.')}</p>
 ${links(['D6.5','D6.6','D6.7','D6.8'])}</section>`;
}
function inspectWindow(){
 const number=s=>R.atoms(s)?Number(s):-1;
 const data=Object.fromEntries(Object.entries(exampleWindow).map(([k,v])=>[k,number(v)]));
 data.observations=exampleWindow.observations===''?[]:exampleWindow.observations.split(',').map(v=>number(v.trim()));
 data.upheld=exampleWindow.upheld==='yes';
 const {code,close}=R.decisionWindow(data);
 const descriptions={
 OPEN:t('Within the example window.','Dans le délai illustré.'),
 LAST_ELIGIBLE:t('Last eligible height, inclusive.','Dernière hauteur admissible, comprise.'),
 CLOSED:t('Closed. A later observation cannot reopen the window.','Délai échu. Une observation ultérieure ne le rouvre pas.'),
 LEGAL_EXPIRY:t('Earlier binding limit reached.','Limite contraignante antérieure atteinte.'),
 AWAIT_NEXT_HEIGHT:t('Await the first subsequent certified height.','Attendre la première hauteur certifiée suivante.'),
 TIME_UNPROVEN:t('Elapsed time evidence missing or inconsistent. Hold.','Preuve de temps absente ou incohérente. Suspendre.'),
 INVALID_WINDOW:t('Check integer heights, ordering and positive minima.','Vérifier les hauteurs entières, l’ordre et les minimums positifs.'),
 DENIED:t('No extension for a denied plan.','Aucune prolongation pour un plan refusé.')
 };
 $('windowResult').innerHTML=`<p class="info">${esc(descriptions[code]||code)} ${close!=null?'H'+close:''} <code>${esc(code)}</code></p>`;
 return code;
}
const examples={
 W01:'strategy',W03:'appoint',W04:'open',W05:'authorize',W06:'discharge',W07:'intervene',W09:'appoint',
 W10:'renew',W14:'restore',W15:'owner',W16:'grant',W18:'ratify',W19:'observe'
};
function exampleRoles(){
 if(!examples[work])return '';
 const counts={governors:Number(inputs.seats),readiness:Number(inputs.seats),review:4,cert:4,confirm:4,ratifiers:4};
 const retained=work==='W06'&&inputs.admission!=='fresh';
 const need=R.requirements({action:retained?'settle':examples[work],phase,counts,preserved:inputs.admission==='independent',opens:work==='W09',payer:inputs.account,target:inputs.account});
 const names={
  founder:t('Founder','Fondateur'),incoming:t('incoming holder','nouveau titulaire'),operator:t('operator','exploitant'),
  provider:t('provider','prestataire'),identity:t('identity examiner','vérificateur d’identité'),witness:t('witness','témoin'),
  review:t('Independent review','Examen indépendant'),hearing:t('hearing body','instance d’audience'),appeal:t('appeal body','instance d’appel'),
  readiness:t('Prospective body','Futur collège'),governors:t('Governors','Gouverneurs'),ratifiers:t('Validator ratifiers','Validateurs ratificateurs'),
  cert:t('Certification panel','Comité de certification'),confirm:t('Confirmation panel','Comité de confirmation'),
  agent1:t('agent 1','agent 1'),agent2:t('agent 2','agent 2'),...accountNames()
 };
 const name=k=>k.startsWith('backup-')?t('Recovery for ','Rétablissement de ')+names[k.slice(7)]:(names[k]||k);
 const special={
  W04:t('Opening uses a prior instrument and separate owner, custody, recovery and validation checks. An existing Governor body can act only on a new origin it lawfully precedes. This exercise never reopens an existing history.','L’ouverture exige un acte antérieur et des vérifications distinctes de propriété, garde, rétablissement et validation. Le collège existant ne peut agir que sur une nouvelle origine qu’il précède légitimement. Cet exercice ne rouvre jamais un historique existant.'),
  W06:retained?t('A prior instruction requires a verified basis, unchanged terms, covered scope, sufficient funding and current custody. In a loss of quorum, an explicit surviving route and every stricter condition remain necessary.','Une instruction antérieure exige un fondement vérifié, des conditions inchangées, la portée couverte, les fonds suffisants et la garde actuelle. En cas de perte du quorum, une voie expressément maintenue et toute exigence plus stricte restent nécessaires.'):t('This example requests fresh institutional approval. A separately admitted standing method may already supply that component. Recheck its exact conditions and current custody.','Cet exemple demande un nouvel accord institutionnel. Un mécanisme permanent admis séparément peut déjà fournir cette composante. Vérifiez ses conditions exactes et la garde actuelle.'),
  W18:t('The exercise covers ratification. Activation is a separate decision.','L’exercice vise la ratification. L’activation fait l’objet d’une décision distincte.')
 };
 return `<details><summary>${t('Who is still needed in the TEST example?','Qui doit encore intervenir dans l’exemple TEST ?')}</summary>
 <p>${t('Zero authenticated approvals supplied. The example uses your roster and four seats for each independent body. These counts are illustrative.','Aucun accord authentifié fourni. L’exemple utilise votre effectif et quatre sièges pour chaque instance indépendante. Ces nombres sont illustratifs.')}</p>
 ${special[work]?`<p>${esc(special[work])}</p>`:''}
 ${need.code==='OK'?dl([[t('Roles','Rôles'),esc(need.roles.map(name).join(' · '))],...Object.entries(need.thresholds).map(([k,v])=>[name(k),v+' / '+counts[k]])]):`<p class="risk">${t('Cannot establish the example route.','Voie d’essai non établie.')} <code>${esc(need.code)}</code></p>`}
 </details>`;
}

function remedyGap(){
 return `<div class="risk remedy"><strong>${t('Article 10 · Service unavailable','Article 10 · Service indisponible')}</strong>
 <p>${t('This review cannot file a case, impose an individual protective hold, track arrears or alert beneficiaries. Protected intake, independent hearing, appeal and certified remedy remain unconnected. Preserve the original evidence privately.','Cet examen ne permet ni dépôt, ni blocage individuel, ni suivi des arriérés, ni alerte des bénéficiaires. La réception protégée, l’audience indépendante, l’appel et la réparation certifiée restent hors ligne. Conservez les preuves initiales en privé.')}</p></div>`;
}
let taskQuery='', scopeFilter='all', openingMode='zero';
const resume=()=>button(t('Return to ','Revenir à ')+work+' · '+W(work).label[L],'resume',work);
const taskButtons=keys=>keys.map(id=>button(id+' · '+W(id).label[L],'openwork',id)).join('');
const trialButtons=ids=>ids.map(id=>button(id,'trial',id)).join(' ')||'—';
function founderAuthority(){
 return `<section class="card" id="founderScope">
 <h2>${t('What stays with the Founder?','Que conserve le fondateur ?')}</h2>
 <p>${t('Strategic direction, prospective appointments, reserved decisions, veto and access to verified information remain distinct from the temporary authorization. Governors, independent reviewers and custodians act only in their own capacities.','L’orientation stratégique, les nominations futures, les décisions réservées, le veto et l’accès à l’information vérifiée demeurent distincts du pouvoir temporaire. Le collège, les examinateurs indépendants et les gardiens agissent chacun selon leurs attributions.')}</p>
 <p>${t('Check the exact prior scope, exposure and expiry. The first functioning quorum ends the temporary mandate and unused permissions. Earlier termination stands. Loss of quorum never revives them. Preserve ownership, valid finality and earned claims.','Vérifiez la portée antérieure précise, l’exposition et l’échéance. Le premier quorum opérationnel met fin au mandat temporaire et aux permissions inutilisées. Une fin antérieure demeure acquise. La perte du quorum ne les rétablit jamais. Préservez la propriété, la finalité valide et les créances acquises.')}</p>
 <details><summary>${t('If the Founder and other holders are unavailable','Si le fondateur et d’autres titulaires sont indisponibles')}</summary>
 <p>${t('Hold the affected reserved decisions. Continue only expressly covered work. Keep office recovery separate from each account. Check remaining independent safeguards, replacement authority and renewed coverage. If trust no longer survives, preserve the last valid record and refuse the affected act.','Suspendez les décisions réservées touchées. Seul le travail expressément couvert peut continuer. Distinguez le rétablissement de la fonction de celui de chaque compte. Vérifiez les garanties indépendantes restantes, les pouvoirs de remplacement et le renouvellement de la protection. Sans fondement de confiance suffisant, conservez le dernier état valide et refusez l’acte visé.')}</p>
 ${links(['7.3','7.10','7.12','9.16','9.17','9.18','D5.9'])}</details>
 <p>${t('No original device is needed to prepare a petition. A protected request confers no authority. No service is connected here.','Aucun ancien appareil n’est requis pour préparer une demande. Une demande protégée ne confère aucun pouvoir. Aucun service n’est connecté ici.')}</p>
 <p>${t('Preparation depends on existing authority before any native effect. The first certified quorum marks the transition to ordinary governance.','La préparation exige une autorité préexistante avant tout effet natif. Le premier quorum certifié marque le passage à la gouvernance ordinaire.')}</p>
 <div class="tabs">${button(t('Prepare a protected petition','Préparer une demande protégée'),'work','W12')}${taskButtons(['W04','W10','W11','W14'])}</div></section>`;
}
let dualGuide=false;
function parallelText(item){
 const locale=t('fr','en');
 return `<div lang="${locale}" id="otherGuide" ${dualGuide?'':'hidden'}>
 <div class="eyebrow">${esc(item.role[1-L])}</div>
 <h3>${esc(item.task[1-L])}</h3><p>${esc(item.action[1-L])}</p>
 <strong>${t('À conserver pour l’examen indépendant','Keep for independent review')}</strong><p>${esc(item.evidence[1-L])}</p></div>`;
}
function printTasks(){
 // Print only matched guide entries. No drafts, observations or signed records.
 const keys=find(taskQuery,'tasks').map(([id])=>id);
 if(!evidence.tasks||!keys.length)return;
 const sheet=document.createElement('section');
 sheet.id='guidePrint';
 sheet.innerHTML=`<h1>GENESIS CONTROL Ω · ${esc(evidence.edition)}</h1>
 <p>${t('Private review · no authority','Examen privé · aucun pouvoir')}</p>`+keys.map(id=>{
  const row=evidence.tasks[id];
  return `<article><h2>${id}</h2>${(dualGuide?[L,1-L]:[L]).map(i=>
    `<div lang="${i?'fr':'en'}"><h3>${esc(row.task[i])}</h3><p>${esc(row.role[i])}</p>
     <p>${esc(row.action[i])}</p><p>${esc(row.evidence[i])}</p></div>`).join('')}
   <p>${esc(row.refs.join(' · '))}</p></article>`;
 }).join('');
 document.body.append(sheet);document.body.classList.add('printingTasks');
 try{window.print()}finally{sheet.remove();document.body.classList.remove('printingTasks')}
}
function practice(id){
 const item=evidence.exercises?.[evidence.tasks?.[id]?.practice];
 if(!item)return;
 const [title,prompt,a,b,show,answer]=item.texts[L];
 modal(t('Practice','Exercice')+' · '+id,`
 <p class="muted">${t('Fictional example only. Keep first attempts separate. No result is recorded.','Exemple fictif. Conservez séparément les premières tentatives. Aucun résultat enregistré.')}</p>
 <h3>${esc(title)}</h3><p>${esc(prompt)}</p><ol type="A"><li>${esc(a)}</li><li>${esc(b)}</li></ol>
 <details id="answer"><summary>${esc(show)}</summary><p>${esc(answer)}</p></details>
 ${links(item.refs)}<div class="tabs">${button(t('Français','English'),'practice-lang',id,'lang="'+t('fr','en')+'"')}${resume()}</div>`);
}
function installmentLesson(){
 if(!['W06','W15'].includes(work))return '';
 const names={FEE_EXCEEDED:t('Above the fee allowance','Dépassement des frais'),
   GROSS_EXCEEDED:t('Above the total','Dépassement du total')};
 return `<section class="card"><h2>${t('Missing payment response','Réponse de paiement manquante')}</h2>
 <p>${t('Use the original reference and an independent reader. Keep the money reserved until the result is known. Never pay twice to test a response.','Utilisez la référence initiale et un lecteur indépendant. Maintenez la provision jusqu’au résultat certain. Ne payez jamais deux fois pour obtenir une réponse.')}</p>
 <div class="tabs">${trialButtons(work==='W06'?['T05','T06','T14']:['T14'])}</div>
 <p class="muted">${t('Use T14 for an uncertain result. T13 covers correction and refusal.','T14 concerne un résultat incertain. T13 vise la correction et le refus.')}</p>
 <details id="partialExample"><summary>${t('Practice · compare the next installment','Exercice · comparer le versement suivant')}</summary>
 <p>${t('TEST atoms. After 40 + 4 out of 100 + 9, the remaining principal is 60 and the fee allowance is 5.','Atomes TEST. Après 40 + 4 sur 100 + 9, il reste 60 de principal et 5 pour les frais.')}</p>
 ${dl([['59','6'],['60','6'],['60','5']].map(([amount,fee])=>{
  const {reasons}=R.installment({amount,fee,principal:'60',feeRoom:'5'});
  return [amount+' + '+fee,reasons.length?reasons.map(k=>names[k]+' · <code>'+k+'</code>').join('<br>'):
   t('Within both limits. Verify authority and custody.','Deux limites respectées. Vérifiez les pouvoirs et la garde.')];
 }))}</details></section>`;
}
const restoreExample={body:'reviewers',loss:'two',condition:'qualified'};
function restorePanel(){
 const row=restoreExample;
 return `<div id="reviewRoute"><div class="pair">
 ${choices([['reviewers',t('Independent reviewers','Examinateurs indépendants')],['governors',t('Governors','Gouverneurs')]],row.body,'affectedBody',t('Body affected','Organe concerné'))}
 ${choices([['short',t('Two vacancies and a temporary absence','Deux vacances et une absence temporaire')],['two',t('Two proven permanent vacancies','Deux vacances permanentes prouvées')],['mixed',t('Resignation and expired term','Démission et mandat expiré')],['absent',t('Two temporary absences','Deux absences temporaires')],['dissent',t('Two opposing votes','Deux votes contre')],['never',t('Never constituted','Jamais constitué')]],row.loss,'loss',t('Four-seat example','Exemple à quatre sièges'))}</div>
 ${choices([['qualified',t('Separate plan · current Founder assent','Plan distinct · accord actuel du fondateur')],['advance',t('Verified authentication loss · exact prior assent','Perte d’authentification vérifiée · accord préalable exact')],['silent',t('Silence or refusal','Silence ou refus')],['alternate',t('Eligible alternate remains','Suppléant admissible disponible')],['continuity',t('Only an office recovery plan','Plan de rétablissement de la fonction seulement')],['panel',t('Shared control of the two panels','Contrôle commun des deux comités')],['change',t('First Governor quorum during review','Premier quorum en cours d’examen')],['finality',t('Finality unavailable','Finalité indisponible')]],row.condition,'condition',t('Assumed facts · no authorization','Hypothèses · aucun pouvoir'))}
 <div id="capacityResult" aria-live="polite"></div>
 <details><summary>${t('Check the remaining conditions','Vérifier les conditions restantes')}</summary>
 <p>${t('Exhaust alternates first. Confirm a qualified, current plan with a fixed candidate order. Verify the Founder’s current assent. An exception needs the exact unrevoked prior assent, the qualifying event independently established, both panels and the designated witness. Silence never counts.','Épuisez les suppléances. Vérifiez le plan qualifié en vigueur et l’ordre prescrit. Vérifiez l’assentiment actuel du fondateur. Toute exception exige l’accord antérieur exact et non révoqué, le fait admissible établi indépendamment, les deux comités et le témoin désigné. Le silence ne vaut jamais accord.')}</p>
 <p>${t('Each disjoint four-seat panel needs three votes in this example. Publication on UTC day 1 and notice on day 3 leave days 4 through 17 for objections. Confirmation cannot precede day ','Chaque comité distinct de quatre sièges exige ici trois voix. Après publication le jour UTC 1 et avis le jour 3, les jours 4 à 17 sont réservés aux objections. Confirmation au plus tôt le jour ')}${R.confirmationDay(86400,3*86400)}.</p>
 <p>${t('Refer objections and appeals independently. Recheck the predecessor, approvals, rights, eligibility, possession, custody and existing finality. Material change reopens the review. Retire outgoing access, recompute capacity and restart all pending votes.','Faites trancher objections et appels de manière indépendante. Revérifiez le prédécesseur, les accords, les droits, l’admissibilité, la possession, la garde et la finalité existante. Tout changement important rouvre l’examen. Retirez les accès sortants, recalculez la capacité et recommencez les votes en attente.')}</p></details>
 ${links(['8.1','9.17','9.7','9.9','9.10','9.11','9.12','Q26','R317-01'])}<div class="tabs">${trialButtons(['T01','T04','T07','T09','T20'])}</div></div>`;
}
function capacityResult(){
 const {body,loss,condition}=restoreExample;
 const pre=['founding','gap'].includes(phase);
 const seats=['serving',loss==='short'?'unavailable':'serving',...(loss==='dissent'?['serving','serving']:loss==='absent'?['unavailable','unavailable']:
   ['irrevocable-resignation',loss==='mixed'?'expired':'permanent-incapacity'])];
 const x=R.capacity({body,constituted:loss!=='never'&&!(body==='governors'&&pre),
  alternatesExhausted:condition!=='alternate',seats:seats.map((state,i)=>({id:String(i),state,established:true}))});
 const blocks={
  NEVER_CONSTITUTED:t('This body never existed. No seat can be restored.','Cet organe n’a jamais existé. Aucun siège à rétablir.'),
  THRESHOLD_POSSIBLE:t('Disagreement does not remove capacity. No exceptional appointment.','Un désaccord ne supprime pas la capacité. Aucune nomination exceptionnelle.'),
  CHECK_ALTERNATES:t('Seat the eligible alternate before reassessing.','Installez le suppléant admissible puis réévaluez la situation.'),
  DEPENDENT_DECISIONS_HELD:t('The proven permanent vacancies alone do not prevent quorum. Hold dependent acts.','Les seules vacances permanentes prouvées ne rendent pas le quorum impossible. Suspendez les actes dépendants.'),
  CURRENT_ASSENT_REQUIRED:t('Obtain valid assent. Silence or refusal cannot substitute.','Obtenez un accord valide. Ni le silence ni le refus ne peuvent le remplacer.'),
  REVIEWER_PLAN_REQUIRED:t('An office recovery panel cannot fill a seat. Verify a separate plan under 9.7.','Un comité de rétablissement de la fonction ne peut pourvoir un siège. Vérifiez un plan distinct selon 9.7.'),
  SHARED_CONTROL:t('The panels need independent control. Hold the affected act.','Les deux comités doivent agir indépendamment. Suspendez l’acte touché.'),
  REFRESH_APPROVALS:t('Preserve notices and restrictions. Reassess the new route and renew affected approvals.','Maintenez les avis et restrictions. Réévaluez la nouvelle voie et renouvelez les accords touchés.'),
  NO_FINALITY:t('Preserve rights and evidence. A panel cannot replace native finality.','Préservez les droits et les preuves. Aucun comité ne remplace la finalité native.'),
  WRONG_PHASE:t('Reconcile the Governor roster and phase before proceeding.','Rapprochez la composition du collège et la phase avant toute suite.')
 };
 const code=!x.trigger?x.code:body==='governors'&&phase!=='lost'?'WRONG_PHASE':
  ({silent:'CURRENT_ASSENT_REQUIRED',continuity:'REVIEWER_PLAN_REQUIRED',panel:'SHARED_CONTROL',change:'REFRESH_APPROVALS',finality:'NO_FINALITY'})[condition]||x.code;
 const next=blocks[code]||(x.available+x.shortfall<x.threshold?
  t('Only one seat may be restored if every condition holds. Two available members still cannot decide.','Un seul siège peut être rétabli si toutes les conditions sont réunies. Les deux membres disponibles ne peuvent toujours pas décider.'):
  t('Check one replacement in the prescribed order. Restart the pending votes. This supplies no vote or authorization.','Vérifiez un remplacement dans l’ordre prescrit. Recommencez les votes en attente. Aucun vote ni pouvoir accordé.'));
 $('capacityResult').innerHTML=`<div class="${blocks[code]?'risk':'info'}"><strong>${next}</strong>
 ${x.full?dl([[t('Full roster / threshold','Effectif complet / seuil'),x.full+' / '+x.threshold],[t('Available / qualifying vacancies','Disponibles / vacances admissibles'),x.available+' / '+x.qualified],
 [t('Roster after permanent losses / shortfall','Effectif après pertes permanentes / déficit'),x.structural+' / '+x.shortfall]]):''}
 <code>${esc(code)}</code></div>`;
 return {code,body,loss,condition,phase,authority:false,finality:false,full:x.full??null,threshold:x.threshold??null,available:x.available??null,qualified:x.qualified??null,structural:x.structural??null,shortfall:x.shortfall??null,votesSupplied:0};
}

let variant='mixed';
function variantCard(){
 const labels={
  mixed:t('Two vacancies and one absence','Deux vacances et une absence'),
  overfill:t('Attempt to fill the absence','Tentative de remplacer la personne absente'),
  both_away:t('Both remaining members are away','Les deux autres membres sont absents'),
  return_and_dissent:t('Return with dissent','Retour et désaccord'),
  return_and_fresh_vote:t('Return with fresh votes','Retour et nouveaux votes'),
  one_loss_recusal:t('One vacancy and a recusal','Une vacance et une récusation'),
  one_loss_expiry:t('One vacancy and an expired term','Une vacance et un mandat échu'),
  disagreement:t('Disagreement','Désaccord'),
  ordinary_alternate:t('Ordinary alternate seated','Suppléant ordinaire en poste'),
  stricter:t('Higher binding threshold','Seuil obligatoire plus élevé'),
  smaller_list:t('Too few replacements','Remplacements insuffisants'),
  seven:t('Seven seats','Sept sièges'),
  strict_seven:t('Seven seats with a higher threshold','Sept sièges et seuil relevé'),
  loss_disproved:t('A reported vacancy was disproved','Vacance infirmée'),
  temporary_return_before:t('Return before confirmation','Retour avant confirmation'),
  first_G_mid_review:t('First Governor quorum during review','Premier quorum des gouverneurs pendant l’examen'),
  current_after_first_G:t('New review after the first quorum','Nouvel examen après le premier quorum'),
  expired_B:t('Founding mandate already expired','Mandat initial déjà échu'),
  attempt_revive_B:t('Attempt to revive the mandate','Tentative de réactiver le mandat'),
  missing_pool:t('No qualified replacements','Aucun remplacement qualifié'),
  dual_transition:t('Attempt to repair two bodies at once','Tentative de rétablir deux organes ensemble'),
  shared_panel_loss:t('A required panel is unavailable','Un comité indispensable est indisponible'),
  both_lost_G:t('Both affected · Governors only','Deux organes touchés · gouverneurs seuls'),
  both_lost_reviewers:t('Both affected · reviewers only','Deux organes touchés · examinateurs seuls'),
  unconstituted:t('Never constituted','Jamais constitué'),
  one_loss_excess:t('One vacancy · excessive request','Une vacance · demande excessive'),
  ordinary_exact:t('No other absences · exact count','Aucune autre absence · nombre exact'),
  ordinary_excess:t('No other absences · excess','Aucune autre absence · excédent'),
  both_away_excess:t('Both remaining members away · excess','Deux autres membres absents · excédent')
 };
 const facts={full:4,permanent:2,alternates:0,excluded:1,requested:1,returned:0,yes:0,condition:'valid'};
 const examples=evidence.variants||{mixed:{facts},overfill:{facts:{...facts,requested:2}},
  return_and_dissent:{facts:{...facts,returned:1,yes:2}},return_and_fresh_vote:{facts:{...facts,returned:1,yes:3}}};
 const f=examples[variant].facts;
 const x=R.illustration(f);
 const disposition={
  repaired:t('Exact repair in the example','Rétablissement exact dans l’exemple'),
  wrong_count:t('Wrong number of seats. Refuse the change.','Nombre de sièges incorrect. Refuser la modification.'),
  no_trigger:t('Use ordinary routes. No exceptional appointment.','Appliquer les voies ordinaires. Aucune nomination exceptionnelle.'),
  no_prior_body:t('No prior body. No seat to restore.','Aucun organe antérieur. Aucun siège à rétablir.'),
  one_body_only:t('Consider one body, then reassess.','Traiter un seul organe puis réévaluer.'),
  reassess:t('Recheck the current route and refresh affected approvals.','Revérifier la voie actuelle et renouveler les accords touchés.'),
  safeguard_hold:t('An independent safeguard failed. Hold the repair.','Une garantie indépendante manque. Suspendre le rétablissement.')
 };
 const status={
  capacity_short:t('Too few available. Hold dependent work.','Trop peu de membres disponibles. Suspendre les actes dépendants.'),
  votes_short:t('Capacity is sufficient. Fresh votes fall short.','Capacité suffisante. Il manque des votes nouveaux.'),
  votes_met:t('The vote count meets the threshold. Verify all other conditions.','Le total des voix atteint le seuil. Vérifier toutes les autres conditions.')
 };
 return `<section class="card" id="countStudy">
 <div class="eyebrow">${t('Practice · no authority','Exercice · aucun pouvoir')}</div>
 <h2>${t('How many seats can be filled?','Combien de sièges peut-on pourvoir ?')}</h2>
 <p>${t('Start with the full roster. Subtract only proven permanent vacancies still open after ordinary alternates. An absence can block a decision without creating a seat.','Partez de l’effectif complet. Déduisez uniquement les vacances permanentes prouvées qui subsistent après les suppléances ordinaires. Une absence peut bloquer une décision sans créer de siège.')}</p>
 ${choices(Object.keys(examples).map(k=>[k,labels[k]]),variant,'variant',t('Separate example','Exemple indépendant'))}
 <div id="countResult" role="status" aria-atomic="true">
 <h3>${disposition[x.disposition]}</h3>
 ${dl([[t('Full roster / binding threshold','Effectif complet / seuil obligatoire'),f.full+' / '+x.threshold],
 [t('Permanent vacancies / ordinary alternates seated','Vacances permanentes / suppléants en poste'),f.permanent+' / '+f.alternates],
 [t('Seats counted before repair','Sièges comptés avant rétablissement'),x.structural],
 [t('Shortfall / requested / filled','Déficit / demande / sièges pourvus'),x.shortfall+' / '+f.requested+' / '+x.filled],
 [t('Other exclusions / eligible returns','Autres exclusions / retours admissibles'),f.excluded+' / '+f.returned],
 [t('Available before / after','Disponibles avant / après'),x.available+' / '+x.availableNow],
 [t('Fresh affirmative votes','Nouvelles voix favorables'),f.yes]])}
 <p class="${x.voteTest==='votes_met'?'info':'risk'}">${status[x.voteTest]}</p></div>
 ${['mixed','overfill'].includes(variant)?`<p>${t('The earlier calculation used one available person and called for two replacements. Two seats still count toward the structure, so only one may be filled. Only two people would be available afterward. No vote follows automatically.','Le calcul antérieur se fondait sur une seule personne disponible et demandait deux remplacements. Deux sièges comptent toujours dans l’effectif, donc on ne peut en pourvoir qu’un. Deux personnes seulement seraient alors disponibles. Aucun vote n’est automatique.')}</p>`:''}
 <p class="muted">${t('Each example assumes its own facts. Keep rights, holds and clocks intact. A return never counts as assent.','Chaque exemple repose sur ses propres hypothèses. Préservez les droits, les blocages et les délais. Un retour ne vaut jamais accord.')}</p>
 ${links(['8.1','9.5','9.6','9.11','9.17','Q26'])}</section>`;
}

let reviewKey='shortfall/partial',reviewHeight=11;
function reviewerStudy(){
 const report=evidence.reviewers?.[reviewKey];
 if(!report)return '';
 const labels={
  partial:t('Repair with a member still absent','Rétablissement avec une absence persistante'),
  strict:t('Unanimity required','Unanimité exigée'),
  both:t('Temporary Governor loss','Indisponibilité temporaire du collège'),
  permanent:t('Permanent Governor vacancies','Vacances permanentes au collège'),
  expiry:t('Mandate expires during review','Expiration du mandat pendant l’examen'),
  alternate:t('Ordinary alternate and recusal','Suppléance ordinaire et récusation'),
  target:t('Live mandate and early end','Mandat actif puis fin anticipée'),
  crossing:t('Mandate ends during review','Fin du mandat pendant l’examen'),
  drift:t('First quorum overtakes the proposal','Premier quorum avant la décision'),
  dependency:t('Appeal unavailable','Appel indisponible')
 };
 const options=Object.keys(evidence.reviewers).map(k=>{
  const [group,key]=k.split('/');
  return [k,labels[key]+' · '+(!group.endsWith('-inert')?t('TEST','TEST'):t('Comparison','Comparaison'))];
 });
 const b=report.frames[reviewHeight-1];
 const name=row=>({
  governorvacancies:t('Record permanent Governor vacancies','Consigner les vacances permanentes au collège'),
  reviewavailability:t('Record temporary absence','Consigner une absence temporaire'),
  reviewreturn:t('Verify a return without a vote','Vérifier un retour sans vote'),
  reviewrecuse:t('Record a recusal on this report','Consigner une récusation sur ce rapport'),
  reviewalternate:t('Seat an ordinary alternate','Installer un suppléant ordinaire'),
  reviewdissent:t('Record dissent without removing eligibility','Consigner le désaccord sans retirer le droit de vote'),
  reviewplan:t('Enroll the separate plan','Inscrire le plan distinct'),
  reviewqueue:t('Record the pending matter','Consigner le dossier en attente'),
  reviewnotice:t('Certify losses and give notice','Certifier les pertes et donner avis'),
  reviewchallenge:t('Receive the objection','Recevoir l’objection'),
  reviewjudgment:({assign:t('Assign independent hearing','Attribuer l’audience indépendante'),
   status:t('Report progress','Signaler les progrès'),escalate:t('Refer a missed deadline','Signaler un délai dépassé'),
   ruling:t('Record the ruling','Consigner la décision')})[row.stage],
  reviewappeal:t('Decide the appeal','Statuer sur l’appel'),
  reviewinstall:row.filled===2?t('Restore two reviewer seats','Rétablir deux sièges d’examen'):t('Restore one reviewer seat','Rétablir un siège d’examinateur'),
  reviewrestart:t('Count fresh votes on the report','Compter les nouvelles voix sur le rapport'),
  reviewrevoke:t('Revoke prior assent','Révoquer l’assentiment préalable')
 })[row.action]||actionName(row);
 const note=b.action==='reviewinstall'&&b.available<b.threshold?
  t('One seat restored. A temporary absence still blocks the report. Do not fill another seat. Preserve the claim and continue unaffected work.','Un siège rétabli. Une absence temporaire bloque encore le rapport. Ne pourvoyez aucun autre siège. Préservez la créance et poursuivez les actes non touchés.'):
  b.action==='reviewreturn'?t('Return changes availability. It supplies no vote. Recheck any outstanding proposal.','Le retour change la disponibilité. Il ne fournit aucun vote. Revérifiez toute proposition en cours.'):
  b.action==='reviewalternate'?t('An ordinary alternate took the assigned seat. The recusal still applies. Restart pending votes.','Un suppléant ordinaire occupe le siège prévu. La récusation reste en vigueur. Reprenez les votes en attente.'):
  b.action==='reviewinstall'&&!b.pending?t('Capacity restored. No pending report, no review vote and no payment.','Capacité rétablie. Aucun rapport en attente, aucun vote d’examen ni paiement.'):
  b.action==='reviewinstall'?t('The threshold is reachable again. No vote on the pending report has carried over. No payment or Governor authorization.','Le seuil est de nouveau accessible. Aucun vote antérieur n’est repris pour le rapport en attente. Aucun paiement ni accord du collège des gouverneurs.'):
  b.action==='reviewrestart'?t('New review votes apply to this report only.','Les nouveaux votes des examinateurs portent sur ce seul rapport.'):
  b.action==='reviewnotice'&&b.inactive?t('The affected grant is inactive. Preserve the unpaid claim and reservation. Continue unaffected work.','L’autorisation touchée est inactive. Préservez la créance impayée et sa provision. Poursuivez le travail non touché.'):
  b.available<b.threshold?t('Keep dependent decisions on hold. Protect obligations and continue unaffected work.','Suspendez les décisions dépendantes. Préservez les obligations et poursuivez le travail non touché.'):
  t('Read the named action at this height. A later result does not change it.','Examinez l’acte à cette hauteur. Un résultat ultérieur ne le modifie pas.');
 const dash='—',when=n=>n==null?dash:'H'+n;
 const reason=reviewKey.endsWith('/dependency')?t('Loss of the appeal function prevented restoration. The unrelated personal payment could proceed.','La perte de la fonction d’appel a empêché le rétablissement. Le paiement personnel distinct a pu continuer.'):
  reviewKey.endsWith('/drift')?t('The first quorum made the old proposal stale. The earlier route was refused.','Le premier quorum a rendu le projet antérieur caduc. L’ancienne voie a été refusée.'):
  reviewKey.endsWith('/crossing')?t('The mandate ended while the case was open. Restoration continued under its own terms without a pending report.','Le mandat a pris fin pendant l’examen. Le rétablissement a suivi ses propres conditions sans rapport en attente.'):
  reviewKey.endsWith('/partial')?t('H11 fills one seat. H13 records the return. H14 counts fresh votes. The remaining claim settles at H19.','H11 pourvoit un siège. H13 constate le retour. H14 compte les nouvelles voix. Le solde de la créance est réglé à H19.'):
  reviewKey.endsWith('/strict')?t('The binding threshold of four requires two replacements. Count the four new votes separately.','Le seuil obligatoire de quatre exige deux remplacements. Comptez séparément les quatre nouveaux votes.'):
  reviewKey.endsWith('/permanent')?t('Reviewer restoration cannot fill Governor vacancies. Keep decisions requiring Governors on hold.','Rétablir les examinateurs ne pourvoit pas les sièges vacants du collège. Suspendez les actes qui exigent son accord.'):
  reviewKey.endsWith('/both')?t('Restoring reviewers cannot restore Governor authority. The original Governors return separately.','Rétablir les examinateurs ne rétablit pas le pouvoir du collège. Les gouverneurs en fonction reviennent séparément.'):
  reviewKey.endsWith('/alternate')?t('Seat the ordinary alternate first. The recusal remains specific to this report.','Installez d’abord le suppléant ordinaire. La récusation reste propre à ce rapport.'):
  reviewKey.endsWith('/expiry')?t('After expiry, reassess the return and refresh the affected approvals. The founding mandate stays retired.','Après l’expiration, réévaluez le retour et renouvelez les accords touchés. Le mandat initial reste éteint.'):
  t('Trace each restoration separately from the fresh vote that follows.','Distinguez chaque rétablissement du nouveau vote qui suit.');
 return `<section class="card" id="reviewStudy"><div class="eyebrow">${t('Isolated TEST history · read only','Historique TEST isolé · lecture seule')}</div>
 <h2>${t('Reviewer rosters and decisions','Effectifs et décisions des examinateurs')}</h2>
 <p>${t('Twenty distinct origins. One administrator simulated all roles. These records do not establish independent operation or adoption.','Vingt origines distinctes. Une seule administration a simulé tous les rôles. Ces dossiers n’établissent ni exploitation indépendante ni adoption.')}</p>
 ${choices(options,reviewKey,'reviewKey',t('Scenario and origin','Scénario et origine'))}
 <p>${reason}</p>
 <div class="tabs">${report.frames.filter(x=>['reviewinstall','reviewrestart','reviewalternate','reviewreturn','terminate'].includes(x.action)||x.height===x.first||x.height===report.frames.length).map(x=>button(when(x.height)+' · '+name(x),'review-height',x.height)).join('')}</div>
 ${choices(report.frames.map(x=>[x.height,when(x.height)+' · '+name(x)]),b.height,'reviewHeight',t('Certified TEST record','Dossier TEST certifié'))}
 <div id="reviewSummary" tabindex="-1"><p class="${b.available<b.threshold?'risk':'info'}">${note}</p>
 ${dl([[t('Mandate ended / first quorum','Fin du mandat / premier quorum'),when(b.retired)+' / '+when(b.first)],
 [t('Governor seats / absent','Sièges des gouverneurs / absences'),b.governors.full+' / '+b.governors.absent.length],
 [t('Permanent Governor vacancies','Vacances permanentes au collège'),b.governors.permanent.length],
 [t('Permanent reviewer losses / ordinary alternates','Pertes permanentes des examinateurs / suppléants ordinaires'),b.permanent+' / '+b.alternates],
 [t('Structural count / remaining shortfall','Effectif structurel / déficit restant'),b.structural+' / '+b.shortfall],
 [t('Seats requested / filled here','Sièges demandés / pourvus ici'),b.requested+' / '+b.filled],
 [t('Available reviewers / full roster','Examinateurs disponibles / effectif complet'),b.eligible+' / '+b.roster.length],
 [t('Binding threshold / affirmative review votes here','Seuil obligatoire / voix d’examen favorables ici'),b.threshold+' / '+b.votes],
 [t('Certification / confirmation signatures here','Signatures de certification / confirmation ici'),b.panel.join(' / ')],
 [t('Founder assent for this restoration','Accord du fondateur pour ce rétablissement'),b.basis==='prior'?t('Exact prior assent · authentication loss','Accord antérieur exact · perte d’authentification'):b.basis==='current'?t('Current assent','Accord actuel'):dash],
 [t('UTC day / earliest confirmation day','Jour UTC / premier jour de confirmation'),b.current+' / '+(b.earliest??dash)],
 [t('Review of a pending report','Examen d’un rapport en attente'),b.pending==='restart'?t('Start again','À reprendre'):b.pending?t('Pending','En attente'):dash],
 [t('Inactive grants / total','Autorisations inactives / total'),b.inactive+' / '+b.grants],
 [t('Claims due · gross TEST atoms','Créances dues · atomes TEST bruts'),b.due]])}</div>
 <details><summary>${t('Evidence and file check','Preuves et contrôle du fichier')}</summary>
 ${dl([[t('Roster','Effectif'),esc(b.roster.join(' · '))],[t('Vacant','Vacants'),esc(b.vacant.join(' · ')||dash)],
 [t('Temporarily absent','Absences temporaires'),esc(b.absent.join(' · ')||dash)],
 [t('Recused','Récusations'),esc(b.recused.join(' · ')||dash)],
 [t('Signers','Signataires'),esc(b.roles.join(' · '))],[t('Finality','Finalité'),esc(b.validators.join(' · '))],
 [t('Origin','Origine'),esc(report.origin)],[t('Prior plan','Plan antérieur'),esc(report.plan)],
 [t('Block','Bloc'),esc(b.receipt)],[t('Last block','Dernier bloc'),esc(report.tip)],
 ['SHA-256 · report.json',esc(report.pin)],['SHA-256 · H'+b.height,esc(b.sha256)]])}
 <label>${esc(reviewKey+'/'+b.height)}<input type="file" id="reviewFile"></label><div id="match" role="status"></div></details>
 ${report.denials.length?`<details id="denials"><summary>${t('Separate refusal checks','Contrôles distincts des refus')} · ${report.denials.length}</summary>
 <p>${t('Rejected test requests leave the certified history unchanged. Technical labels below come from the replay.','Les demandes d’essai refusées laissent l’historique certifié intact. Les libellés techniques proviennent de la relecture.')}</p>
 <ol>${report.denials.map(d=>`<li>H${d.height} · <span lang="en">${esc(d.label)}</span> · <code>${esc(d.reason)}</code></li>`).join('')}</ol></details>`:''}
 ${button(t('Export proof locator','Exporter la référence de preuve'),'save','review')}${links(['8.1','9.11','9.17','R317-01','10.1'])}</section>`;
}
function reviewRefresh(focus){
 $('reviewStudy').outerHTML=reviewerStudy();
 $(focus).focus();
}

function taskPanel(){
 const item=evidence.tasks?.[work];
 const details=item?`<section class="card" id="taskCard">
 <div class="eyebrow">${work} · ${esc(item.role[L])}</div>
 <h2>${esc(item.task[L])}</h2><p>${esc(item.action[L])}</p>
 <strong>${t('Keep for independent review','À conserver pour l’examen indépendant')}</strong><p>${esc(item.evidence[L])}</p>
 ${button(t('Show both languages','Afficher les deux langues'),'parallel','guide',`aria-controls="otherGuide" aria-pressed="${dualGuide}"`)}
 ${parallelText(item)}${links(item.refs.slice(0,3))}
 <details><summary>${t('Other references and trial protocol','Autres références et protocole d’essai')}</summary>
 ${links(item.refs.slice(3))}<p>${t('Original trials','Essais d’origine')} · ${trialButtons(item.trials)}</p></details>
 <div class="tabs">${button(t('Try a practice question','Essayer une question'),'practice',work,'id="practice"')}</div>
 <a href="#work=${work}">${t('Link to this task','Lien vers cette tâche')}</a></section>`:'';
 const quick=work==='W01'?founderAuthority():work==='W10'?'<div class="tabs">'+taskButtons(['W11'])+'</div>':'';
 const payment=work==='W06'||work==='W12'?`<section class="card">
 <h2>${t('Before releasing an installment','Avant de verser une tranche')}</h2>
 <p>${t('Find every case for this payment. A receipt alone records a request. Check material disputes, protective holds, consent from custody and any earlier unresolved outcome separately. Preserve the claim and its reservation.','Repérez tous les dossiers du même paiement. Un reçu seul consigne une demande. Examinez séparément les contestations sérieuses, les blocages de protection, l’accord de garde et tout résultat antérieur incertain. Préservez la créance et sa provision.')}</p>
 <p>${t('A cleared objection does not settle the balance. Verify all other grounds, authority and custody again before any effect.','Une objection levée ne règle pas le solde. Vérifiez les autres motifs, les pouvoirs et la garde avant tout effet.')}</p>
 ${evidence.runs?.dispute?button(t('Inspect the disputed payment','Examiner le paiement contesté'),'run','dispute'):''}
 ${links(['12.3','10.2','A34','R316-02'])}</section>`:'';
 return quick+details+(work==='W11'?variantCard()+reviewerStudy():'')+(work==='W04'?openingPanel():'')+payment+installmentLesson();
}
function openingPanel(){
 const report=evidence.opening;
 const modes=[
  ['zero',t('No Governors','Aucun gouverneur')],['partial',t('Partial enrollment','Inscription partielle')],
  ['ordinary',t('Constituted Governors','Collège constitué')]];
 const x=report?.profiles[openingMode];
 const names=accountNames(),amount=n=>new Intl.NumberFormat(lang(),{maximumFractionDigits:0}).format(BigInt(n)/1000000000n)+
  (L?',':'.')+String(BigInt(n)%1000000000n).padStart(9,'0');
 return `<section class="card" id="opening">
 <h2>${t('Who can authorize opening?','Qui peut autoriser l’ouverture ?')}</h2>
 <p>${t('Check the prior instrument and the exact operation first. Distinguish the Founder’s reserved act from institutional authorization. A partial roster cannot vote as a constituted body.','Vérifiez d’abord l’acte antérieur et l’opération précise. Distinguez l’acte réservé au fondateur de l’autorisation institutionnelle. Un collège incomplet et non constitué ne peut pas voter.')}</p>
 ${links(['9.15','9.16','13.2','A34','R316-01'])}
 ${x?`<h3>${t('Opening checks · three separate TEST origins','Contrôles d’ouverture · trois origines TEST distinctes')}</h3>
 ${choices(modes,openingMode,'openingMode',t('Inspect a fixture','Examiner un essai'))}
 <p class="info">${openingMode==='ordinary'?t('Governor approval on a constituted roster. Founding authorization unavailable.','Approbation du collège constitué. Autorisation initiale indisponible.'):t('Express founding authorization. No Governor vote counted.','Autorisation initiale expresse. Aucun vote de gouverneur compté.')}</p>
 ${dl([[t('Governor approvals / seats','Accords du collège / sièges'),x.governorVotes+' / '+x.seats],
 [t('Independent approvals','Accords indépendants'),x.reviewVotes],
 [t('Prior witnesses','Témoins de l’acte antérieur'),x.priorWitnesses],
 [t('Owner / custody / recovery consents','Accords de propriété / garde / rétablissement'),[x.ownerConsents,x.custodyConsents,x.recoveryConsents].join(' / ')],
 [t('Validator seals','Sceaux des validateurs'),x.validatorSeals]])}
 <details><summary>${t('Five allocations · TEST units only','Cinq affectations · unités TEST seulement')}</summary>
 ${dl([...Object.entries(names).map(([k,name])=>[name,amount(x.allocations[k])]),['Total',amount(x.supply)]])}</details>
 <p>${t('Restart recognized this origin without a second effect. Synthetic signatures only. Financial Genesis remains separate.','Le redémarrage a reconnu cette origine sans second effet. Signatures fictives seulement. La Genèse financière demeure distincte.')}</p>
 <details><summary>${t('Evidence · H1','Preuves · H1')}</summary>
 ${dl([[t('Origin','Origine'),esc(x.origin)],[t('Prior record','Acte antérieur'),esc(x.prior)],['H1',esc(x.tip)],
 [t('Refusals across all three tests','Refus dans les trois essais'),report.refusals],['SHA-256',esc(report.pin)]])}</details>`:
 `<p class="risk">${t('Verified opening records are absent from this copy.','Cette copie ne contient aucun dossier d’ouverture vérifié.')}</p>`}</section>`;
}
function decisions(){
 const options=ids(role).map(id=>[id,W(id).label[L]]);
 const scenario=['W02','W03','W08'].includes(work);
 const funds=Object.entries(accountNames()).filter(([k])=>['W15','W16'].includes(work)?k==='personal':(!['W05','W06'].includes(work)||k!=='personal'));
 $('main').innerHTML=intro(t('Decision desk','Espace de décision'),roles[role][L],t('No authenticated requests connected. Explore a proposal or prepare an unsigned response. Choosing a role grants no authority.','Aucune demande authentifiée connectée. Examinez une proposition ou préparez une réponse non signée. Choisir un rôle ne donne aucun pouvoir.'))+
 `<div class="grid"><aside>${choices(roles.map((r,i)=>[i,r[L]]),role,'role',t('Perspective','Point de vue'))}
 <details id="taskSearch"><summary>${t('Find any task','Trouver une tâche')}</summary>
 <label>${t('Search in English or French','Chercher en français ou en anglais')}<input type="search" id="taskFind" autocomplete="off" value="${esc(taskQuery)}"></label>
 ${button(t('Reset','Réinitialiser'),'clear','taskFind')}
 <p id="taskCount" role="status"></p><div id="taskHits"></div>
 ${evidence.tasks?`<p class="muted">${t('Protect printed copies. Only matched guidance will print.','Protégez les copies papier. Seules les fiches trouvées seront imprimées.')}</p>
 ${button(t('Print matched tasks','Imprimer les tâches trouvées'),'print','guide','id="printGuide"')}`:''}</details>
 <div class="compact">${choices(options,work,'workflow',t('Decision','Décision'))}</div>
 <div class="choices">${options.map(([id,name])=>button(name,'work',id,`aria-pressed="${id===work}"`)).join('')}</div></aside>
 <article>${briefing()}${taskPanel()}${clockPanel()}${['W05','W06','W07','W12','W13','W14'].includes(work)?remedyGap():''}<section class="card"><div class="eyebrow">${work} · ${t('Local exercise','Exercice local')}</div>
 <h2>${esc(W(work).label[L])}</h2><p>${esc(W(work).guidance[L])}</p>
 ${work==='W11'?`<p>${t('In the source, B means temporary founding authorization and G means the constituted Governors. Neither founding authorization nor an office recovery plan can replace the reviewers’ separate plan.','Dans le texte, B désigne l’autorisation fondatrice temporaire et G le collège des gouverneurs constitué. Ni l’autorisation fondatrice ni le plan de rétablissement de la fonction ne remplacent le plan distinct des examinateurs.')}</p>`:''}
 ${scenario?choices(['AXIOM','CONCORD','NOESIS','VERITAS','PRAXIS','AEON','PLENUM','HORIZON'].map(v=>[v,v+' Ω']),inputs.mission,'mission',t('Mission under review · no seat or budget implied','Mission à examiner · aucun siège ou budget implicite'))+`<p class="muted">${t('Eight missions can share seats. One eligible vote per seat.','Les huit missions peuvent partager les sièges. Une voix admissible par siège.')}</p>`+links(['8.8','8.9']):''}
 ${choices(phases.map(p=>[p,phaseName(p)]),phase,'phase',t('Institutional authority in this example','Pouvoir institutionnel dans cet exemple'))}
 ${work==='W11'?restorePanel():`<div class="trio">${field('seats',t('Full roster','Effectif complet'),inputs.seats)}${field('conflicted',t('Conflicted seats','Sièges en conflit'),inputs.conflicted)}${field('yes',t('Eligible yes votes','Voix favorables admissibles'),inputs.yes)}</div>
 <p class="muted">${t('Use zero votes before constitution. A recusal does not reduce the full roster. Separate bodies and stricter rules still apply.','Inscrivez zéro voix avant la constitution du collège. Une récusation ne réduit pas l’effectif complet. Les autres instances et règles plus strictes demeurent applicables.')}</p>`}
 ${work==='W06'?choices([['fresh',t('Fresh institutional decision','Nouvelle décision institutionnelle')],['prior',t('Prior order · ongoing capacity required','Ordre préalable · capacité continue requise')],['independent',t('Prior order · loss expressly covered','Ordre préalable · perte expressément couverte')]],inputs.admission,'admission',t('Assumed institutional route · TEST only','Voie institutionnelle supposée · TEST seulement')):''}
 ${financial()||work==='W14'?choices(funds,inputs.account,'account',t('Account in scope','Compte visé')):''}
 ${financial()?`<hr><h3>${t('Fee-inclusive exposure · TEST atoms','Exposition frais compris · atomes TEST')}</h3>
 <p>${t('Illustrative amounts only. Reservations exclude this new request. Count all copies and related commitments. A remaining balance gives no debit authority.','Montants illustratifs. Les réservations excluent cette demande. Comptez toutes les copies et tous les engagements liés. Un solde disponible ne donne aucun droit de débit.')}</p>
 <div class="pair">${field('amount',t('Recipient amount','Montant au bénéficiaire'),inputs.amount)}${field('fee',t('Fees','Frais'),inputs.fee)}</div>
 <div class="trio">${field('limit',t('Shared limit','Plafond commun'),inputs.limit)}${field('used',t('Used','Utilisé'),inputs.used)}${field('reserved',t('Reserved','Réservé'),inputs.reserved)}</div>`:''}
 <div class="pair">${choices([['unknown',t('Unverified','Non vérifiée')],['clear',t('No declared conflict','Aucun conflit signalé')],['conflict',t('Conflict disclosed','Conflit déclaré')]],inputs.conflict,'conflict',t('Personal eligibility','Admissibilité personnelle'))}
 ${choices([['unknown',t('Unverified','Non vérifiée')],['match',t('Compared · consistent','Comparées · concordantes')],['mismatch',t('Material difference','Écart important')]],inputs.language,'language',t('Terms in both languages','Modalités dans les deux langues'))}</div>
 <div id="assessment" aria-live="polite"></div><div id="choices"></div><div id="result" tabindex="-1"></div>
 <hr><h3>${t('Read the governing references','Consulter les références')}</h3>${links([...W(work).clauses,'21.4'])}
 <div class="tabs">${W(work).trials.map(id=>button(id,'trial',id)).join('')}</div>
 </section></article></div>`;
 assess();
}
function evaluate(){
 const numbers=work==='W11'?{seats:0,conflicted:0,yes:0,body:restoreExample.body}:Object.fromEntries(['seats','conflicted','yes'].map(k=>[k,R.atoms(inputs[k])?Number(inputs[k]):-1]));
 // W04 covers the founding plan. The separate ordinary opening fixture starts
 // with a pre-existing Governor body. Its vote and its opening checks both apply.
 const reviewRoute=work==='W04'&&phase==='ordinary'?'W08':work;
 const response=R.explain(reviewRoute,{phase,...numbers,lang:lang(),prior:work==='W06'&&inputs.admission!=='fresh',preserved:inputs.admission==='independent'});
 const reasons=response.codes.slice(),notes=response.holds.slice();
 if(work==='W04'){
  const route=R.requirements({action:'open',phase,counts:{governors:numbers.seats,review:4}});
  if(route.code!=='OK'){
   reasons.push(route.code);
   notes.push(t('Outside these TEST opening fixtures. Use zero or two enrolled seats at founding, or a pre-existing ordinary body of four.','Hors de ces essais d’ouverture TEST. Utilisez zéro ou deux sièges inscrits à la fondation ou un collège ordinaire préexistant de quatre sièges.'));
  }
 }
 const exposure=financial()?R.exposure(inputs):null;
 if(work==='W06'&&inputs.admission!=='fresh'){
  reasons.push('REVIEW_PRIOR_ONLY');notes.push(t('Inspect the exact prior instrument. This local selection neither admits the method nor supplies current custody.','Examinez l’acte antérieur exact. Ce choix local ne valide ni la méthode ni la garde actuelle.'));
 }
 if(work==='W11'){
  const {code}=capacityResult();
  if(code!=='EXAMINE_EXCEPTIONAL_ROUTE'&&!reasons.includes(code))reasons.push(code);
 }
 if(work==='W13'){
  const code=inspectWindow();
  if(!['LAST_ELIGIBLE','OPEN'].includes(code)){
   reasons.push(code);notes.push(t('No current timing basis in this example.','Aucun délai actif établi dans cet exemple.'));
  }
 }
 if(exposure&&exposure.code!=='OK'){
  reasons.push(exposure.code);
  notes.push(exposure.code==='EXCEEDS_LIMIT'?t('Exposure exceeds the available limit.','L’exposition dépasse le plafond disponible.'):t('Enter whole atoms, no leading zeros and a positive recipient amount.','Saisissez des atomes entiers sans zéro initial et un montant positif.'));
 }
 if(work!=='W11'&&['founding','gap'].includes(phase)&&inputs.yes!=='0'){
  reasons.push('NO_GOVERNOR_VOTES');notes.push(t('A partial roster cannot vote. Enter zero affirmative votes.','Un collège partiel ne peut voter. Inscrivez zéro voix favorable.'));
 }
 if(inputs.conflict==='conflict'){
  reasons.push('PERSONAL_CONFLICT');notes.push(t('Disclose and recuse from judgment. Keep any distinct owner consent separate.','Déclarez le conflit et récusez-vous du jugement. Distinguez le consentement du propriétaire.'));
 }
 if(inputs.language==='mismatch'){
  reasons.push('LANGUAGE_CONFLICT');notes.push(t('Resolve the discrepancy under the authenticated language rule and obtain fresh affected consents.','Résolvez l’écart selon la règle linguistique authentifiée. Renouvelez les consentements touchés.'));
 }
 return {response,reasons,notes,exposure};
}
const options=()=>({support:t('Approve in principle','Approuver en principe'),refuse:t('Refuse','Refuser'),defer:t('Defer','Reporter'),revise:t('Request changes','Demander des changements'),recuse:t('Recuse','Se récuser')});
function assess(){
 const {response:r,reasons,notes,exposure:e}=evaluate();
 $('assessment').innerHTML=`<div class="info">${r.threshold?`<strong>${t('Base threshold','Seuil de base')} · ${r.threshold} / ${esc(inputs.seats)}</strong><br>`:''}
 ${esc(r.authority)}${r.requirements.slice(1).map(x=>`<p>${esc(x)}</p>`).join('')}
 ${e&&e.total!==null?`<hr>${dl([[t('Gross','Total brut'),e.total],[t('Remaining','Reste'),e.remaining]])}`:''}</div>`+
 (notes.length?`<div class="risk">${list(notes)}<code>${esc(reasons.join(' · '))}</code></div>`:'')+
 `${exampleRoles()}<p>${t('No authenticated predecessor, identity, approvals, deadlines or execution. Record a preference only.','Aucun prédécesseur, identité, accord, échéance ou effet authentifié. Inscrivez un avis seulement.')}</p>`;
 $('choices').innerHTML=`<div class="tabs">${Object.entries(options()).filter(([k])=>k!=='support'||(!reasons.length&&inputs.conflict==='clear'&&inputs.language==='match')).map(([k,v])=>button(v,'choice',k)).join('')}</div>`;
 $('result').innerHTML='';
}
function packet(action){
 const {reasons,exposure}=evaluate();
 const fields=work==='W11'?['language','conflict']:['seats','conflicted','yes','language','conflict'];
 if(work==='W06')fields.push('admission');
 if(financial())fields.push('amount','fee','limit','used','reserved');
 if(financial()||work==='W14')fields.push('account');
 if(['W02','W03','W08'].includes(work))fields.push('mission');
 return {schema:'genesis-control/preference/1',rules:R.version,edition:evidence.source||null,
  scope:'offline-test',network:null,origin:null,actor:null,signature:null,authority:false,
  role:roles[role][0],workflow:work,phase,action,inputs:Object.fromEntries(fields.map(k=>[k,inputs[k]])),
  exposure,restoration:work==='W11'?capacityResult():null,window:work==='W13'?{...exampleWindow}:null,clauses:W(work).clauses,reasons:[...reasons,'NO_AUTHENTICATED_CONTEXT'],approvals:[],certifiedEffect:null};
}
function modal(title,html){
 $('modalTitle').textContent=title;$('body').innerHTML=html;
 if(!$('dialog').open)$('dialog').showModal();
 $('dialog').scrollTop=0;$('close').focus();
}
function confirmChoice(action){
 review=packet(action);
 modal(t('Check your draft','Vérifiez votre projet'),`<p class="risk">${t('Local preference only. No vote, consent, spending, hold or veto takes effect.','Avis local seulement. Aucun vote, consentement, paiement, blocage ou veto ne prend effet.')}</p>`+
 dl([[t('Preference','Avis'),options()[action]],[t('Decision','Décision'),esc(W(work).label[L])],[t('Context','Contexte'),esc(phaseName(phase))],[t('Gross atoms','Atomes bruts'),review.exposure?.total??'—']])+
 `<details open><summary>${t('Exact export','Exportation exacte')}</summary><code>${esc(JSON.stringify(review,null,2))}</code></details>${button(t('Keep local draft','Conserver le projet local'),'confirm','draft','class="primary"')}`);
}
function save(name,value){
 const href=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+'\n'],{type:'application/json'}));
 const a=document.createElement('a');a.href=href;a.download=name;document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(href),10000);
 $('status').textContent=t('Requested download of ','Téléchargement demandé pour ')+name;
}
function reflectDraft(){
 if(!draft||view!=='decisions')return;
 $('result').innerHTML=`<div class="positive">${t('Local draft','Projet local')} · ${esc(options()[draft.action])}. ${t('Export before editing.','Exportez avant modification.')} ${button(t('Export JSON','Exporter en JSON'),'save','draft')}</div>`;
}

const primary=evidence.runs?.['installed-constitutional-test']?'installed-constitutional-test':'constitutional-test';
let selectedRun=primary, selectedHeight=1;
const runNames=()=>({
 'dispute-inert':t('Disputed payment · comparison','Paiement contesté · comparaison'),dispute:t('Disputed payment','Paiement contesté'),hold:t('Hold and appeal','Blocage et appel'),'installed-constitutional-test':t('Installed · TEST','Installation · TEST'),
 'installed-inert-comparison-test':t('Installed · comparison','Installation · comparaison'),'constitutional-test':t('Constitutional TEST','TEST constitutionnel'),
 'inert-comparison-test':t('Inert comparison','Comparaison inerte'),expiry:t('Expiry exercise','Essai d’expiration')});
function basisLabel(b){
 return ({funding:t('Funding only','Financement seulement'),fresh:t('Fresh approval of the balance','Nouvel accord sur le solde'),
 exact:t('Exact advance order','Ordre préalable exact'),standing:t('Standing grant','Autorisation permanente')})[b.decisionBasis]||'';
}
function decisionBasis(b){
 const note=b.lossExceptionUsed?t('Execution expressly preserved during quorum loss. No new vote.','Exécution expressément maintenue sans quorum. Aucun nouveau vote.'):
 b.decisionBasis==='funding'?(b.includesAdvance?t('Includes consent for the specified future issuance. No grant issued here.','Contient l’accord pour la délivrance future précisée. Aucune autorisation délivrée ici.'):t('No order or grant issued at this height.','Aucun ordre ni autorisation délivré à cette hauteur.')):
 b.action==='discharge'?t('The earned balance was protected until settlement under fresh authority. The former permission stays retired.','Le solde acquis a été protégé jusqu’au règlement sous nouvelle autorisation. L’ancienne permission reste retirée.'):
 b.action==='earn'?t('Earned and reserved. Payment remains due.','Créance acquise et provisionnée. Paiement encore dû.'):
 b.action==='settle'?t('Executed under prior authority with current custody.','Exécuté selon l’autorisation préalable avec la garde actuelle.'):
 ['revoke','intervene'].includes(b.action)?t('Further use stopped. Earned balances survive.','Utilisation interrompue. Les soldes acquis subsistent.'):
 t('Approved terms. No payment at this height.','Modalités approuvées. Aucun paiement à cette hauteur.');
 return `<p id="basis" class="info"><strong>${t('Certified TEST result','Résultat TEST certifié')}${b.decisionBasis?' · '+basisLabel(b):''}</strong>${b.decisionBasis?'<br>'+note:''}</p>`;
}
function actionName(b){
 const actions={
  casecontest:t('Material dispute referred','Contestation sérieuse transmise'),
  casewithhold:t('Custody consent withheld','Accord de garde refusé'),
  caseconsent:t('Custody objection withdrawn','Objection de garde retirée'),
  casereconcile:t('Earlier result reconciled','Résultat antérieur rapproché'),
  casenotice:t('Notice delivered in TEST','Avis livré en TEST'),
  casefile:t('Record a protected reference','Consigner une référence protégée'),
  caseassign:t('Assign an independent hearing','Attribuer une audience indépendante'),
  casestatus:t('Report progress','Signaler les progrès'),
  casehold:t('Hold one installment','Bloquer un versement'),
  casehearing:t('Record the hearing outcome','Consigner la décision initiale'),
  caseappeal:t('Record the appeal outcome','Consigner la décision en appel'),
  open:t('Opening','Ouverture'),
  mandate:t('Set the funding envelope','Fixer l’enveloppe financière'),
  reissue:t('Renew with new terms','Renouveler selon de nouvelles modalités'),
  reuse:t('Apply exact prior consent','Appliquer le consentement préalable exact'),
  authorize:b.instrumentKind==='exact'?t('Approve an exact order','Approuver un ordre exact'):b.instrumentKind==='standing'?t('Issue a standing grant','Délivrer une autorisation permanente'):t('Approve terms','Approuver les modalités'),
  earn:t('Record an earned claim','Constater une créance acquise'),
  settle:t('Settle under prior terms','Régler selon les conditions préalables'),
  intervene:b.effect==='suspend'?t('Suspend spending','Suspendre la dépense'):t('Record a veto','Inscrire un veto'),
  terminate:t('Retire founding authority','Mettre fin à l’autorisation fondatrice'),
  freeze:t('Freeze the affected powers','Geler les pouvoirs touchés'),
  restore:t('Restore access','Rétablir l’accès'),
  renew:t('Renew recovery coverage','Renouveler la protection'),
  appoint:b.height!=null&&b.height===b.first?t('Appoint and hand over together','Nommer et transférer en une seule opération'):t('Add a Governor','Ajouter un gouverneur'),
  loss:t('Quorum unavailable','Quorum indisponible'),return:t('Original seats return','Retour des titulaires initiaux'),
  discharge:t('Settle with fresh authority','Régler avec une nouvelle autorisation'),
  owner:t('Owner payment','Paiement du propriétaire'),revoke:t('Revoke a mandate','Révoquer un mandat'),
  grant:t('Delegate limited spending','Déléguer un pouvoir de dépense limité'),
  delegated:t('Agent payment','Paiement de l’agent'),withdraw:t('Withdraw delegation','Retirer la délégation'),
  publish:t('Publish proposal in TEST','Publier le projet en TEST'),ratify:t('Ratify the proposed change','Ratifier la modification proposée'),
  activate:t('Activate a procedural change','Activer une modification de procédure'),
  observe:b.terminal==='expired'?t('Founding authority expires','L’autorisation fondatrice expire'):t('Observe the certified height','Observer la hauteur certifiée')
 };
 return actions[b.action]||b.action;
}
function disputeSummary(b){
 const meaning=v=>({dismiss:t('Dismissed','Rejet'),sustain:t('Maintained','Maintien'),lift:t('Lifted','Levée')})[v]||'—';
 const flags={
  CUSTODY_CONSENT_WITHHELD:t('Custody consent withheld','Accord de garde refusé'),
  EFFECT_UNDER_REVIEW:t('Protective hold','Blocage de protection'),
  MATERIAL_DISPUTE:t('Material dispute','Contestation sérieuse'),
  PRIOR_EFFECT_UNCERTAIN:t('Unresolved earlier result','Résultat antérieur incertain'),
  UNKNOWN_CASE_STATE:t('Unverified case state','État du dossier non vérifié')
 };
 const categories={amount:t('amount','montant'),entitlement:t('entitlement','droit'),priority:t('priority','priorité'),authority:t('authority','pouvoir')};
 const outcomes=rows=>R.paymentReasons(rows).map(k=>flags[k]||k);
 const effects=new Map();
 for(const x of b.reviewedCases){
  if(!effects.has(x.effect))effects.set(x.effect,[]);
  effects.get(x.effect).push(x);
 }
 return Array.from(effects,([effect,rows])=>{
  const x=rows[0],reasons=outcomes(rows);
  return `<section class="dispute ${reasons.length?'risk':'info'}"><h3>${t('Challenged installment','Versement contesté')} · ${esc(effect)}</h3>
  <p><strong>${reasons.length?t('Held. Preserve the reservation.','Bloqué. Maintenez la provision.'):x.paid?t('Paid. Keep the receipt.','Réglé. Conservez le reçu.'):t('No active hold. Verify authority before paying.','Aucun blocage actif. Vérifiez les pouvoirs avant de payer.')}</strong></p>
  <div class="grounds">${list(reasons)}</div>
  ${dl([[t('Claim balance + fee room','Solde de la créance + marge de frais'),x.principal+' + '+x.fees]])}
  ${rows.map((row,i)=>`<details class="reviewCase">
  <summary>${t('Case','Dossier')} ${i+1} · H${row.filed} · ${esc(outcomes([row]).join(' · ')||t('No active obstacle','Aucun obstacle actif'))}</summary>
  ${row.material.length?list(row.material.map(k=>categories[k])):''}
  ${row.prior?`<p>${t('Check the original effect','Vérifiez l’effet initial')} · ${esc(row.prior)}</p>`:''}
  ${row.reconciled?`<p>${t('Earlier result reconciled','Résultat antérieur rapproché')}</p>`:''}
  ${dl([[t('Assigned','Attribué'),row.assigned?t('Yes','Oui'):t('No','Non')],
  [t('Hearing','Audience'),meaning(row.review)],[t('Appeal','Appel'),meaning(row.appeal)],
  [t('Received · UTC day','Réception · jour UTC'),row.receivedDay],
  [t('Assignment / update / reasons · UTC days','Attribution / mise à jour / motifs · jours UTC'),[row.assignmentDue,row.updateDue,row.reasonsDue].map(v=>v??'—').join(' / ')]])}
  ${row.missed.length?'<p>'+t('Deadline missed. Escalation recorded. Time alone grants no approval.','Délai dépassé. Renvoi consigné. Le temps écoulé ne vaut pas autorisation.')+'</p>':''}
  <p>${row.notice?t('Synthetic TEST inbox receipt. No external delivery.','Reçu de boîte TEST fictive. Aucune livraison externe.'):t('Synthetic TEST record. No notice sent.','Dossier TEST fictif. Aucun avis envoyé.')}</p></details>`).join('')}
  ${links(['12.3','10.2','R316-02'])}</section>`;
 }).join('');
}
function histories(){
 const runs=evidence.runs;if(!runs)return;
 const current=runs[selectedRun],{blocks,audit}=current,b=blocks[selectedHeight-1],expiry=selectedRun==='expiry';
 const name=runNames()[selectedRun],dash='—',h=n=>n?'H'+n:dash;
 const milestones=blocks.filter(x=>x.height===1||x.height===x.first||x.height===x.retired||x.height===blocks.length||
  x.effectId?.startsWith('bridge:')||x.action.startsWith('case')||['freeze','reuse','reissue','loss','return','activate'].includes(x.action)||x.before==='lost'&&x.action==='settle').map(x=>x.height);
 const title=expiry?t('The deadline passes. The claim survives.','L’échéance passe. La créance subsiste.'):t('One continuing history','Un seul historique continu');
 const subtitle=selectedRun.startsWith('dispute')?t('Follow each separate ground for withholding an installment through handoff, hearing and appeal. Clearing one ground leaves the others in force.','Suivez chaque motif de blocage du versement pendant la transition, l’audience et l’appel. La levée d’un motif laisse les autres en vigueur.'):
 selectedRun==='hold'?t('Follow the same disputed installment through handoff, recovery, hearing and appeal. A decision to lift a hold makes no payment.','Suivez le versement contesté pendant la transition, le rétablissement, l’audience et l’appel. La levée d’un blocage ne règle aucune somme.'):expiry?t('With three seats enrolled the mandate expires. A separate plan supports recovery. After handoff a fresh decision settles the balance.','Le mandat expire avec trois sièges occupés. Un plan distinct assure le rétablissement. Après la transition, une nouvelle décision règle le solde.'):
  t('Follow the unpaid balance through retirement and recovery. Later blocks test a separate grant during quorum loss and two effective changes. The last proposal has no activation here.','Suivez le solde impayé malgré le retrait et le rétablissement. Des blocs ultérieurs éprouvent une autre autorisation sans quorum et deux changements entrés en vigueur. Le dernier projet reste sans activation.');
 const perspective=[
  t('Check reserved decisions and exact prior consent. No routine acknowledgement here.','Vérifiez les décisions réservées et le consentement préalable exact. Aucune confirmation de routine ici.'),
  t('Count eligible seats once. Distinguish a new vote from an earlier instruction that remains valid.','Comptez chaque siège admissible une fois. Distinguez un nouveau vote d’une instruction antérieure encore valide.'),
  t('Recheck the predecessor, conflicts and separate signatures. Escalate disputed authority independently.','Vérifiez le prédécesseur, les conflits et les signatures distinctes. Soumettez tout pouvoir contesté à un tiers indépendant.'),
  t('Check the custodian generation and coverage. A balance alone never permits a debit.','Vérifiez la génération de garde et la provision. Le solde seul ne permet aucun débit.'),
  t('Compare the origin, previous block and audit tip. Stop affected work if readers disagree.','Comparez l’origine, le bloc précédent et le dernier bloc vérifié. En cas de désaccord, arrêtez les actes touchés.'),
  t('Check recipient and fees against your order. Retain the receipt for private review.','Comparez destinataire et frais à votre ordre. Conservez le reçu pour un examen privé.'),
  t('Check the owner’s limits, revocation and fees before relying on an agent.','Vérifiez les limites du propriétaire, la révocation et les frais avant de compter sur un agent.'),
  t('Reconcile each part against the same claim. Challenge discrepancies through a protected channel.','Rapprochez chaque tranche de la même créance. Contestez tout écart par une voie protégée.')
 ][role], claim=b.bridge;
 const codes=xs=>xs.length?`<code>${esc(xs.join(' · '))}</code>`:dash;
 const names={...accountNames(),founder:t('Founder’s office','Fonction du fondateur')};
 const groups={governors:t('Governors','Gouverneurs'),review:t('Independent reviewers','Examinateurs indépendants'),cert:t('Certification','Certification'),confirm:t('Confirmation','Confirmation'),ratifiers:t('Ratifiers','Ratificateurs')};
 const tally=Object.entries(b.thresholds).map(([k,v])=>esc((groups[k]||k)+' · '+v)).join(' / ')||dash;
 const ref=b.target?(names[b.target]||b.target):b.ref;
 const buttonFor=(n,label)=>button(label||'H'+n,'runheight',n,`aria-pressed="${selectedHeight===n}"`);
 const footer=t('The audit counted Founder records including opening and recovery. The count does not measure actual human workload. All identities and time are simulated under one controller.','L’audit compte les dossiers du fondateur, y compris l’ouverture et le rétablissement. Ce nombre ne mesure pas la charge humaine réelle. Identités et temps sont simulés sous un seul contrôle.');
 $('main').innerHTML=intro(t('Private review · read only','Examen privé · lecture seule'),t('Inspect the TEST histories','Examiner les historiques TEST'),t('Each history has its own origin. Compare outcomes without combining balances. The earlier #433 handoff stays separate.','Chaque historique a sa propre origine. Comparez les résultats sans additionner les soldes. La transition antérieure nº 433 demeure distincte.'))+
 `<div class="tabs">${Object.keys(runs).map(key=>button(runNames()[key]+' · H'+runs[key].audit.height,'run',key,`aria-pressed="${selectedRun===key}"`)).join('')}</div>
 <section class="card hero"><div class="eyebrow">${name} · ${esc(audit.origin.slice(0,14))}…</div><h2>${title}</h2><p>${subtitle}</p></section>
 <div class="grid"><aside><h2>${t('Milestones','Jalons')}</h2>
 ${dl([[t('Retirement','Fin du mandat'),h(audit.retirement)],[t('First quorum','Premier quorum'),h(audit.first)],[t('Claims paid','Créances réglées'),audit.paid+' / '+audit.earned],[t('Founder records','Dossiers du fondateur'),audit.founderRecordsIncludingOpening]])}
 <p class="muted">${footer}</p>
 <details><summary>${t('Founder actions','Actes du fondateur')}</summary>
 ${dl(Object.entries(current.founderCounts).map(([action,v])=>[action==='appoint'?t('Governor appointments','Nominations de gouverneurs'):action==='intervene'?t('Veto or suspension','Veto ou suspension'):actionName({action}),v]))}</details>
 <details><summary>${t('All role signatures','Signatures par rôle')}</summary><p>${t('Opening and instructions only. The two prior witnesses are separate. Finality signatures are listed in each block.','Ouverture et instructions seulement. Les deux témoins de l’acte antérieur sont comptés séparément. Chaque bloc indique ses signatures de finalité.')}</p>
 ${dl(Object.entries(current.roleCounts))}</details>
 <details><summary>${t('Origin and audit','Origine et audit')}</summary>
 ${dl([[t('Prior instrument','Acte antérieur'),codes([current.prior])],[t('Origin','Origine'),codes([audit.origin])],[t('Final block','Dernier bloc'),codes([audit.tip])],[t('Edition','Édition'),codes([audit.edition])],['SHA-256',codes([current.digest])]])}</details></aside>
 <section class="card"><div class="eyebrow">${t('Jump to a milestone','Aller à un jalon')}</div>
 <div class="tabs">${milestones.map(n=>buttonFor(n)).join('')}</div>
 ${choices(blocks.map(x=>[x.height,'H'+x.height+' · '+actionName(x)]),selectedHeight,'runSelect',t('All certified TEST blocks','Tous les blocs TEST certifiés'))}
 ${choices([['',t('Choose a recorded effect','Choisir un effet enregistré')],...blocks.filter(x=>x.effectId).map(x=>[x.height,x.effectId+' · '+h(x.height)])],'','lookup',t('Find an original settlement on this history','Retrouver un règlement initial sur cet historique'))}
 <div class="row">${selectedHeight>1?buttonFor(selectedHeight-1,'← H'+(selectedHeight-1)):''}${selectedHeight<audit.height?buttonFor(selectedHeight+1,'H'+(selectedHeight+1)+' →'):''}</div>
 <div id="record" tabindex="-1"><h2>H${b.height} · ${esc(actionName(b))}</h2>
 ${decisionBasis(b)}
 ${disputeSummary(b)}
 ${choices(roles.map((r,i)=>[i,r[L]]),role,'readerRole',t('Read as','Lire en qualité de'))}
 <p class="info" id="perspective">${esc(perspective)}</p>
 <p>${t('Related guide','Guide associé')} · ${esc(b.workflow)} · ${esc(W(b.workflow).label[L])}</p>
 <div class="trio">${[[b.due,t('Owed · gross atoms','Dû · atomes bruts')],[b.seats,t('Enrolled seats','Sièges inscrits')],[b.coverage,t('Recovery generation','Génération de secours')]].map(([n,label])=>`<div class="metric">${label}<strong class="number">${esc(n)}</strong></div>`).join('')}</div>
 <p>${esc(name)} · ${esc(audit.origin.slice(0,14))}… · ${esc(R.version)} · ${t('Offline snapshot through','Copie hors ligne jusqu’à')} ${h(audit.height)}</p>
 ${claim?`<section class="info" id="claim">
 <h3>${t('Continuity claim','Créance de continuité')} · ${h(claim.earned)} · ${esc(claim.payer)} → ${esc(claim.recipient)}</h3>
 ${dl([[t('Paid with fees','Réglé avec frais'),claim.paid+' + '+claim.consumed+' = '+(claim.paid+claim.consumed)],
 [t('Remaining with fees','Solde avec frais'),claim.principal+' + '+claim.fees+' = '+(claim.principal+claim.fees)]])}
 <p>${claim.principal||claim.fees?t('Keep the balance reserved. Verify payment authority again for the remainder.','Maintenez la provision. Vérifiez de nouveau le droit de régler le solde.'):t('Fully settled. Retain both receipts.','Règlement complet. Conservez les deux reçus.')}</p>
 ${claim.effects.length?`<p>${t('Lost a response? Inspect the original effect on this origin before any retry. Never create a replacement payment for a certified part.','Réponse perdue ? Examinez l’effet initial sur cette origine avant tout nouvel essai. Ne repayez jamais une tranche certifiée.')}</p>
 <div class="tabs">${claim.effects.map(x=>buttonFor(x.height,h(x.height)+' · '+x.key+' · '+x.amount+' + '+x.fee)).join('')}</div>`:''}</section>`:''}
 <details><summary>${t('Funding, consent and effect','Financement, accord et effet')}</summary>
 ${dl([[t('Recipient','Destinataire'),esc(b.recipient??dash)],[t('Purpose','Objet'),esc(b.purpose??dash)],
 [t('Funding · ceiling · through','Enveloppe · plafond · échéance'),esc(b.mandate?b.mandate+' · '+b.ceiling+' · '+h(b.mandateUntil):dash)],
 [t('Grant · consumed / cap','Autorisation · utilisé / plafond'),esc(b.grant?b.grant+' · '+b.grantUsed+' / '+b.grantCap:dash)],
 [t('Original instrument','Acte initial'),esc(b.grantMethod??dash)],
 [t('Prior grant','Autorisation précédente'),esc(b.renewedFrom??dash)],
 [t('Express quorum exception','Exception expresse de quorum'),b.permitted==null?dash:b.permitted?t('Yes','Oui'):t('No','Non')],
 [t('Committed / free atoms','Atomes engagés / libres'),b.reserved==null?dash:esc(b.reserved+' / '+b.available)],
 [t('Current custody generation','Génération de garde actuelle'),esc(b.custody??dash)],
 [t('Funding receipt','Reçu du financement'),codes([b.funding??dash])],
 [t('Reused consent','Accord réutilisé'),codes([b.reused??dash])],
 [t('Grant receipt','Reçu d’autorisation'),codes([b.grantApproval??dash])],
 [t('Payment authority receipt','Reçu du droit de payer'),codes([b.authority??dash])],
 [t('Effect · this origin','Effet · cette origine'),codes([b.effectId??dash])],
 [t('Prior block','Bloc précédent'),codes([b.previous])],
 [t('Instruction','Instruction'),codes([b.instruction])],[t('Authority and roster versions','Versions des pouvoirs et des sièges'),esc(b.epoch+' / '+b.roster)],
 [t('Enrolled after this act','Inscrits après cet acte'),codes(b.entered)]])}</details>
 ${dl([[t('Decision phase','Phase de décision'),esc(phaseName(b.before))],[t('Resulting phase','Phase résultante'),esc(phaseName(b.phase))],
 [t('Reference or target','Référence ou cible'),esc(ref||dash)],[t('Amount + fees','Montant + frais'),b.amount==null?dash:esc(b.amount+' + '+b.fee)],
 [t('Open claims','Créances en cours'),codes(Object.entries(b.dueClaims).map(([k,v])=>k+' · '+v))],
 [t('Frozen','Gelés'),esc(b.frozen.map(k=>names[k]||k).join(', ')||dash)],[t('Revision','Révision'),b.revision],
 [t('Decision signers','Signataires de l’acte'),codes(b.roles)],[t('Thresholds','Seuils'),tally],
 [t('Excluded roles','Rôles exclus'),codes(b.excluded)],[t('Unavailable seats','Sièges indisponibles'),codes(b.absent)],
 [t('Finality signers','Signataires de la finalité'),codes(b.validators)]])}
 <details><summary>${t('Expiry and authority','Expiration et pouvoirs')}</summary>
 <p>${t('These limits belong to the exercise. Earlier termination or a lost approval can stop an act sooner. The recovery plan does not restore spending.','Ces limites relèvent de l’essai. Une fin anticipée ou un accord perdu peut bloquer un acte plus tôt. Le rétablissement ne réactive pas les dépenses.')}</p>
 ${dl([[t('This instruction through','Instruction valable jusqu’à'),h(b.through)],[t('Instrument through','Acte valable jusqu’à'),h(b.until)],
 [t('Original founding limit','Limite fondatrice initiale'),h(current.foundingThrough)],[t('Actual retirement','Retrait effectif'),h(b.retired)],
 [t('Continuity plan limit','Limite du plan de continuité'),h(current.continuityThrough)],[t('Recorded capacity code','Code de capacité enregistré'),codes([b.capacity])]])}</details>
 ${b.decisionBasis||b.due||['freeze','restore','renew'].includes(b.action)?remedyGap():''}
 <details><summary>${t('Balances in atoms','Soldes en atomes')}</summary>${dl(Object.entries(b.balances).map(([key,v])=>[names[key]||key,codes([v])]))}</details>
 <details><summary>${t('Check the selected receipt','Vérifier le reçu sélectionné')}</summary>
 ${dl([[t('Block receipt','Reçu du bloc'),codes([b.receipt])],[t('State root','Racine d’état'),codes([b.root])],['SHA-256',codes([b.sha256])]])}
 <p>${t('Compare the exact file locally. A match establishes file identity only. Use both offline verifiers for full evidence.','Comparez localement le fichier exact. La concordance établit uniquement l’identité du fichier. Utilisez les deux vérificateurs hors ligne pour les preuves complètes.')}</p>
 <label>${esc(selectedRun+'/'+b.height)}<input type="file" id="runProof"></label><div id="match" role="status"></div></details>
 <div class="tabs">${button(t('Export proof locator','Exporter la référence de preuve'),'save','run')}</div>
 ${button(t('Private challenge route','Voie de contestation privée'),'work','W12')}${links(Array.from(new Set([...W(b.workflow).clauses,'A34','Q24','Q25','Q26'])))}</div></section></div>`;
}


const stages=()=>[[12,t('Before','Avant'),'H11–12'],[19,t('Handoff','Transition'),'H18–19'],[46,t('Recovery','Rétablissement'),'H40–46'],[49,t('After','Après'),'H48–49']];
const events=()=>({
 11:t('Treasury order approved','Ordre de trésorerie approuvé'),
 12:t('The earned claim totals 109 atoms including fees','La créance acquise totalise 109 atomes, frais compris'),
 18:t('A separate permit remains unused','Une autre autorisation reste inutilisée'),
 19:t('The temporary authority retires','L’autorisation temporaire prend fin'),
 40:t('Five accounts frozen, office unavailable','Cinq comptes gelés, fonction indisponible'),
 41:t('Personal account restored','Compte personnel rétabli'),
 42:t('The same office holder returns','Le même titulaire reprend sa fonction'),
 43:t('FRONTIER custody restored','Garde de FRONTIER rétablie'),
 44:t('Network Security custody restored','Garde de la Sécurité du réseau rétablie'),
 45:t('Ecosystem custody restored','Garde de l’Écosystème rétablie'),
 46:t('All five accounts recovered separately','Cinq comptes rétablis séparément'),
 48:t('A fifth Governor joins prospectively','Un cinquième gouverneur entre en fonction'),
 49:t('One debit settles this claim','Un seul débit règle cette créance')
});
function handoff(){
 const h=evidence.history;
 $('main').innerHTML=intro(t('Read only · Historical TEST #433','Lecture seule · TEST historique nº 433'),t('Follow one Treasury claim','Suivre une créance de la Trésorerie'),t('The earlier engineering proposal ran on an isolated origin. These records do not qualify the current edition or a live network.','L’ancienne proposition technique a été exécutée sur une origine isolée. Ces relevés ne qualifient ni le projet actuel ni un réseau en service.'));
 if(!h){$('main').innerHTML+=`<div class="risk">${t('Private historical evidence absent. Build locally with the verified #433 binder.','Preuves historiques privées absentes. Utilisez le dossier nº 433 vérifié pour la génération locale.')}</div>`;return}
 const b=h.blocks[height], group=height<18?0:height<40?1:height<48?2:3;
 const focus=[[11,12],[18,19],[40,41,42,43,44,45,46],[48,49]][group];
 const account=accountNames();
 const state=({approved:t('Ordered, not earned','Ordonnée, non acquise'),due:t('Owed','Exigible'),paid:t('Settled','Réglée')})[b.claim];
 const notes=[
 t('At H11 the Founder, holder, provider, three reviewers and Treasury approve the order. At H12 the holder and operator record performance. One enrolled Governor has no collective authority.','À H11, le fondateur, le titulaire, le prestataire, trois examinateurs et la Trésorerie approuvent l’ordre. À H12, le titulaire et l’exploitant constatent le travail. Le seul gouverneur inscrit n’a aucun pouvoir collectif.'),
 t('H18 still uses founding authority. At H19 three of four Governors, the operator and three reviewers certify readiness. Unused permission ends. The Founder keeps strategic initiative, veto and prospective appointments. The debt survives.','À H18, l’autorisation fondatrice demeure. À H19, trois gouverneurs sur quatre, l’exploitant et trois examinateurs confirment la capacité d’agir. Le permis inutilisé prend fin. Le fondateur conserve l’initiative stratégique, le veto et les nominations futures. La dette subsiste.'),
 t('H40 suspends access. H41 restores the personal account. H42 restores the office only. Four separate changes of custody follow. No transfer of ownership, new mandate or release of the debt.','À H40, les accès sont suspendus. H41 rétablit le compte personnel et H42 la seule fonction. Quatre changements de garde distincts suivent. Aucun transfert de propriété, nouveau mandat ou effacement de dette.'),
 t('A new seat raises the base threshold from three to four. At H49 four Governors, the operator and Treasury authorize the debit. The provider receives 100 and the fee account receives 9. Four other earned claims remain at that height.','Le nouveau siège fait passer le seuil de trois à quatre voix. À H49, quatre gouverneurs, l’exploitant et la Trésorerie autorisent le débit. Le prestataire reçoit 100 et le compte de frais reçoit 9. Quatre autres créances restent dues à cette hauteur.')
 ];
 $('main').innerHTML+=`<div class="rail">${stages().map(([k,label,range],i)=>`<button data-height="${k}" aria-pressed="${group===i}"><small>${range}</small>${label}</button>`).join('')}</div>
 <section class="card hero"><div class="eyebrow">H${height} · treasury-due</div><h2>${events()[height]}</h2><p>${notes[group]}</p></section>
 <section class="card"><h2>${t('Certified TEST record','Relevé TEST certifié')} · H${height}</h2>
 <div class="tabs">${focus.map(k=>button('H'+k,'height',k,`aria-pressed="${height===k}"`)).join('')}</div>
 <div class="trio">${[[state,t('This claim','Cette créance')],[b.seats,t('Enrolled seats','Sièges inscrits')],[b.unpaid,t('All claims due','Créances exigibles')]].map(([n,label])=>`<div class="metric">${label}<strong class="number">${esc(n)}</strong></div>`).join('')}</div>
 ${dl([[t('Authority','Pouvoir'),b.mode==='G'?t('Ordinary Governors','Collège ordinaire'):t('Scoped founding authorization','Autorisation fondatrice délimitée')],
 [t('Founder’s office','Fonction du fondateur'),b.active?t('Active','Active'):t('Unavailable','Indisponible')],
 [t('Frozen accounts','Comptes gelés'),b.frozen.map(id=>esc(account[id])).join(', ')||t('None','Aucun')],
 [t('Roster generation','Version du collège'),b.epoch],
 [t('Action signatures','Signatures de l’acte'),`<code>${esc(b.roles.join(' · '))}</code>`],
 [t('Validator certificate','Certificat des validateurs'),`<code>${esc(b.validators.join(' · '))}</code>`],
 [t('Treasury · atoms','Trésorerie · atomes'),`<code>${esc(b.treasury)}</code>`]])}
 <p class="muted">${t('Roles are fixture identifiers. They do not prove independent administration. One TEST atom is one billionth of a TEST unit.','Les rôles sont des identifiants d’essai. Ils ne démontrent pas une administration indépendante. Un atome TEST vaut un milliardième d’unité TEST.')}</p>
 <details><summary>${t('Inspect evidence and verify the file','Examiner les preuves et vérifier le fichier')}</summary>
 ${dl([[t('Origin','Origine'),h.origin],[t('Proposal digest','Empreinte du projet'),h.source],[t('Block receipt','Reçu du bloc'),b.receipt],[t('State root','Racine d’état'),b.root],['SHA-256 · proofs/constitutional-test/'+height,b.sha256]].map(([k,v])=>[k,`<code>${esc(v)}</code>`]))}
 <p>${t('Select only this public TEST proof from the authenticated binder. This compares bytes. For full signature and state replay use the independent verifier offline.','Sélectionnez uniquement cette preuve TEST non confidentielle du dossier authentifié. La comparaison porte sur les octets. Utilisez le vérificateur indépendant hors ligne pour les signatures et l’état.')}</p>
 <label>${t('Proof file','Fichier de preuve')} H${height}<input type="file" id="proof"></label><div id="match" role="status"></div></details>
 ${button(t('Export proof locator','Exporter la référence de preuve'),'save','locator')}</section>`;
}
async function matchProof(file,selected){
 if(!file)return;
 const result=$('match'),expected=selected||evidence.history.blocks[height].sha256;
 try{
  const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
  const actual=[...new Uint8Array(digest)].map(b=>b.toString(16).padStart(2,'0')).join('');
  result.textContent=actual===expected?t('Exact file match. Signature checks still required.','Fichier identique. Les signatures restent à vérifier.'):t('Different bytes. Preserve both files and stop.','Octets différents. Conservez les deux fichiers et arrêtez.');
 }catch{result.textContent=t('Verification unavailable. Compare offline.','Vérification indisponible. Comparez hors ligne.')}
}
function reference(id){
 const item=evidence.index?.[id];historyStack.push(id);
 const back=historyStack.length>1?button(t('Previous reference','Référence précédente'),'back','source'):'';
 if(!item){modal(id,`<p>${t('Exact private source unavailable. Consult the authenticated edition matching this proposal.','Source privée exacte indisponible. Consultez l’édition authentifiée correspondant à ce projet.')}</p>`);return}
 const page=evidence.pages[id],route=evidence.routes?.[id];
 const navigation=button(t('Français','English'),'localize',id,'lang="'+t('fr','en')+'"')+resume();
 const start=evidence.starts?.[id];
 const routes=route?'<section><h3>'+t('Original source status · HOLD','État dans le projet initial · HOLD')+'</h3>'+
 dl([[t('Protocol links','Renvois du protocole'),trialButtons(route.stated)],
 [t('Suggested only','Suggestions seulement'),trialButtons(route.suggested)]])+
 (start?`<details class="lens"><summary>${t('Suggested evidence only · English','Piste proposée seulement · anglais')}</summary><p lang="en">${esc(start.join(' · '))}</p></details>`:'')+'</section>':'';

 const categories={exact:t('Exact clause','Clause précise'),range:t('Clause range','Plage de clauses'),article_context:t('Article context','Contexte de l’article'),
  home:t('Primary schedule','Annexe principale'),schedule:t('Schedule','Annexe'),schedule_range:t('Schedule range','Plage d’annexes'),
  inherited_index:t('Inherited index','Index hérité'),inherited_group_context:t('Inherited group context','Contexte de groupe hérité')};
 const choicesByType=Object.entries(categories).map(([k,name])=>[k,name,item[2].filter(link=>evidence.edges[id][link].includes(k)).length]).filter(x=>x[2]);
 modal(id,`${back}${navigation}<p class="muted">${t('Unsigned English text · no controlling language established','Texte anglais non signé · aucune langue faisant foi établie')}</p><article lang="en"><h3>${esc(item[0])}</h3><p class="prose">${esc(item[1])}</p></article>${routes}
 <p><code>${esc(item[3])}</code>${page?' · PDF p. '+esc(page):''} · <a href="#ref=${esc(id)}">${t('Local link','Lien local')}</a></p>
 ${item[2].length?`<h3>${t('Linked records','Renvois')}</h3>${choices([['all',t('All','Tous')+' · '+item[2].length],...choicesByType.map(([k,n,c])=>[k,n+' · '+c])],'all','relationship',t('Link type','Type de lien'))}<div id="linked">${links(item[2])}</div>`:''}`);
}
function deepLink(){
 const raw=location.hash.slice(1),params=new URLSearchParams(raw);
 const id=params.get('ref')||raw.replace(/^(case-|evidence-|c(?=D?[0-9]))/,''),task=params.get('work')||raw;
 const target=raw.replace(/^trial-/,'');
 if(evidence.trials?.some(x=>x.trial_id===target)&&!$('dialog').open){trial=target;view='trials';draw();$('trialSelect').focus();return}
 if(Object.hasOwn(evidence.index||{},id)&&(!$('dialog').open||historyStack.at(-1)!==id)){
  historyStack=[];reference(id);
 }else if(W(task)&&!$('dialog').open){
  if(task!==work)go(task);else{view='decisions';draw();reflectDraft()}
  $('workflow').focus();
 }
}
function sources(){
 $('main').innerHTML=intro(t('Review index','Index de consultation'),t('Find a task or a rule','Trouver une tâche ou une règle'),t('Search tasks in either language. The English source text remains unchanged. Links alone cannot establish acceptance.','Cherchez une tâche dans les deux langues. Le texte source anglais demeure inchangé. Un renvoi seul ne prouve aucune acceptation.'))+resume();
 if(!evidence.index)$('main').innerHTML+=`<p class="risk">${t('Private sources not included in this build.','Sources privées absentes de cette version.')}</p>`;
 const filters=[['all',t('All','Tout')],['tasks',t('Tasks','Tâches')],['clauses',t('Clauses','Clauses')],['schedules',t('Schedules','Annexes')],['supplement',t('TESTNET supplement','Supplément TESTNET')],['cases',t('Cases','Cas')],['trials',t('Trials','Essais')]];
 $('main').innerHTML+=`<section class="card">
 <div class="pair"><label>${t('Task, reference or keyword','Tâche, référence ou mot clé')}<input id="query" type="search" autocomplete="off" value="${esc(query)}"></label>
 ${evidence.index?choices(filters,scopeFilter,'scopeFilter',t('Search in','Chercher dans')):''}</div>
 ${button(t('Clear search','Effacer la recherche'),'clear','query')}<p id="count" role="status"></p><div id="hits"></div></section>
 ${evidence.index?`<details><summary>${t('Source manifest and registers · SHA-256','Manifeste et registres · SHA-256')}</summary>${[evidence.source,...evidence.registers].map(x=>`<p><code>${esc(x)}</code></p>`).join('')}</details>`:''}`;search();
}
const normalize=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[§’']/g,' ').replace(/\s+/g,' ').trim();
function catalogue(){
 const items=R.workflows.map(({id,label,guidance})=>{
  const v=evidence.tasks?.[id];
  return [id,'tasks',normalize([id,...label,...guidance,...(v?[...v.task,...v.role,...v.action,...v.evidence,...v.refs,v.terms]:[])].join(' '))];
 });
 for(const row of evidence.trials||[])items.push([row.trial_id,'trials',normalize([row.trial_id,row.task,...row.prompt].join(' '))]);
 for(const [id,row] of Object.entries(evidence.index||{})){
  const type=evidence.routes?.[id]?'cases':/^A\d+$/.test(id)?'schedules':/^Q/.test(id)?'supplement':'clauses';
  items.push([id,type,normalize([id,row[0],row[1]].join(' '))]);
 }
 return items;
}
const catalogueRows=catalogue();
const words=q=>(q.match(/[a-z0-9]+(?:[.-][a-z0-9]+)*/g)||[]).join(' ');
function intent(q){
 const {exact,phrase}=evidence.searchTerms||{};
 if(exact&&Object.hasOwn(exact,q))return [exact[q]];
 if(phrase&&Object.hasOwn(phrase,q))return phrase[q];
 const pay=/pay(ment)?|paiement|virement|transfer/.test(q);
 const issue=/contest|disput|bloqu|on hold|suspend|retenu/.test(q);
 if(pay&&/missing|introuv|manquant|do not send|ne pas envoyer/.test(q))return ['W12','W15'];
 if((pay&&issue&&!/not on hold|pas suspendu|not contested|pas conteste/.test(q)))return ['W12'];
 if(pay&&/verif|through|abouti|confirm|pass[ée]|not on hold|pas suspendu/.test(q))return ['W15'];
 const cues=[
 /without me|sans moi|my decision|dois[- ]je decider|strateg/,
 /(?:new|nouv).*(?:office|poste|fonction)/,
 /(?:govern|gouvern).*(?:ajout|add|nomm)|(?:appoint|nommer).*(?:govern|gouvern)/,
 /genes|sealing|seal|sceau/,/spend.*limit|plafond|limite de depense/,
 /invoice|facture|earned claim|creance/,
 /veto|(?:stop|bloquer|suspend).*decision/,
 /recus|conflit d interet|conflict of interest/,
 /(?:first|premier).*(?:quorum|govern|gouvern)/,
 /(?:mandate?|founding).*(?:expir|ended|termin)|fin du mandat/,
 /(?:reviewer|examinateur|quorum|siege).*(?:resign|demission|perdu|vacan|absen)|(?:restore|retablir|lost|perte).*(?:quorum|examinateur|reviewer)/,
 /appeal|faire appel|challenge|contester|recours/,
 /(?:disput|contest).*(?:recover|retabliss)/,
 /(?:phone|device|appareil|telephone|mobile|password|mot de passe|access|acces|acced)/,
 /receipt|recu|confirmation|send twice|double paiement|screen closed|ecran ferme/,
 /agent|delegation|revoquer/,/host|serveur|signataire|signer/,
 /amend|constitution.*chang|modifi.*constitution/,
 /launch|lancement|lancer|mise en service|release readiness/
 ];
 if(cues[12].test(q))return ['W13'];
 if(cues[15].test(q))return ['W16'];
 const i=cues.findIndex(re=>re.test(q));
 return i<0?[]:['W'+String(i+1).padStart(2,'0')];
}
function matches(value){
 const key=words(normalize(value)),trial=key.match(/^(?:(?:trial|essai) )?t(0[1-9]|1\d|20)$/);
 if(trial&&evidence.trials)return ['T'+trial[1]];
 const preferred=intent(key);
 if(preferred.length)return preferred;
 if(evidence.searchTerms&&key)return Object.entries(evidence.searchTerms.terms)
  .filter(([,tokens])=>key.split(' ').every(k=>tokens.includes(k))).map(([id])=>id);
 return [];
}
function find(value,filter){
 const q=normalize(value),terms=q.split(' '),selected=matches(value);
 const titles=new Set(R.workflows.filter(w=>W(w.id).label.some(label=>normalize(label)===q)).map(w=>w.id));
 return catalogueRows.filter(([id,type,content])=>(filter==='all'||filter===type)&&
  (selected.length&&type==='tasks'?selected.includes(id):selected.includes(id)||terms.every(k=>content.includes(k))))
 .map(([id,type,content])=>[id,type,id.toLowerCase()===q?0:titles.has(id)?1:selected.includes(id)?2:id.toLowerCase().startsWith(q)?3:content.includes(q)?4:5])
 .sort((a,b)=>a[2]-b[2]);
}
function search(){
 const items=find(query,scopeFilter);
 $('count').textContent=items.length+' '+t('matching records','résultats');
 $('hits').innerHTML=items.map(([id,type])=>type==='tasks'?`<p>${taskButtons([id])}</p>`:type==='trials'?
  `<p>${button(id+' · '+(L?trialNames[Number(id.slice(1))-1]:evidence.trials[Number(id.slice(1))-1].task),'trial',id)}</p>`:
  `<p>${button(id,'ref',id)} <span lang="en">${esc(evidence.index[id][0])}</span></p>`).join('');
}
function findTask(){
 const direct=matches(taskQuery);
 const keys=find(taskQuery,'tasks').map(([id])=>id);
 const trial=direct.length===1&&direct[0].startsWith('T');
 $('taskCount').textContent=trial?t('Open this trial','Ouvrir cet essai'):keys.length===1?t('One matching task','Une tâche trouvée'):
  keys.length+' '+t('matching tasks','tâches trouvées');
 $('taskHits').innerHTML=trial?trialButtons(direct):taskButtons(keys);
}
document.addEventListener('keydown',e=>{
 if(!['query','taskFind'].includes(e.target.id)||e.key!=='Enter'||e.isComposing)return;
 e.preventDefault();
 const pane=e.target.id==='query'?'hits':'taskHits';
 const options=$(pane).querySelectorAll('button');
 if(!options.length)return;
 const first=options[0],id=first.dataset.trial||first.dataset.ref||first.dataset.openwork;
 if(options.length===1||id.toLowerCase()===normalize(e.target.value))first.click();
 else first.focus();
});

const trialNames=['Examiner une décision réservée dans les deux langues','Exécuter les ordres préalables sans interruption courante','Ajouter un gouverneur pendant une affaire','Déclarer un conflit et refuser sans risque','Distinguer un mandat de réserve d’un débit','Interrompre la transition vers le pouvoir ordinaire','Perdre tous les moyens d’accès après expiration anticipée','Rétablir le même titulaire avant le premier collège','Contester sans l’appareil initial','Lire les délais d’un rétablissement contesté','Rapprocher cinq rétablissements distincts','Première utilisation sur téléphone dans les deux langues','Examiner, refuser et corriger une saisie','Lever le doute sur un paiement le lendemain','Exporter une preuve et corriger sans réécrire le passé','Limiter les copies partageant un budget','Examiner les effets indirects d’un contrat','Remplacer un hôte et exercer l’arrêt du service','Distinguer ratification et activation','Comparer deux profils et refuser une fausse qualification'];
const metricLabels=()=>({
 attempts:t('Attempts','Tentatives'),unassisted:t('Completed unaided','Réussites sans aide'),
 errors:t('Errors','Erreurs'),misunderstandings:t('Critical misunderstandings','Malentendus critiques'),
 recoverySeconds:t('Recovery · seconds','Rétablissement · secondes'),costCentsCAD:t('Total cost · CAD cents','Coût total · cents CA'),
 enrollment:t('Founder · enrollment','Fondateur · inscription'),initial:t('Initial authorizations','Autorisations initiales'),
 advance:t('Advance orders','Ordres préalables'),exceptions:t('Exceptions','Exceptions'),
 routine:t('Routine approvals','Accords courants'),recovery:t('Recovery interactions','Interventions de rétablissement')
});
const condition=()=>[['unrun',t('Not run','Non exécuté')],['local',t('Local only','Local uniquement')],['field',t('Field observation','Observation sur le terrain')]];
const outcome=()=>[['unknown',t('Unobserved','Non observé')],['failed',t('Failed','Échec')],['partial',t('Partial','Partiel')],['met',t('Observed as expected','Conforme aux attentes observées')]];
const trialKey=(id=trial,locale=lang())=>id+'/'+locale;
function trials(){
 $('main').innerHTML=intro(t('Evidence collection','Collecte de preuves'),t('Operating trials','Essais opérationnels'),t('Record only observed, anonymized results. Leave unknowns blank. These notes cannot qualify a release. Export before closing.','Consignez uniquement des observations anonymisées. Laissez les inconnues en blanc. Ces notes ne qualifient aucune version. Exportez avant de fermer.'));
 $('main').innerHTML+=resume();
 if(!evidence.trials){$('main').innerHTML+=`<p class="risk">${t('Private trial protocol not bundled.','Protocole privé non inclus.')}</p>`;return}
 const row=evidence.trials.find(r=>r.trial_id===trial), o=observations[trialKey()]||{};
 $('main').innerHTML+=`<div class="card">${choices(evidence.trials.map((r,i)=>[r.trial_id,r.trial_id+' · '+t(r.task,trialNames[i])]),trial,'trialSelect',t('Trial','Essai'))}
 <p class="muted">${t('Recording the English attempt. Switch languages for the separate French record.','Saisie de l’essai en français. Changez de langue pour le dossier distinct en anglais.')}</p>
 <p class="info" id="prompt"><strong>${t('Participant prompt','Consigne')}</strong><br>${esc(row.prompt[L])}</p>
 <p class="muted">${t('Linked case requirements','Exigences liées')}</p>${links(row.related_case_ids.split(',').map(x=>x.trim()))}
 <details><summary>${t('Original English trial instructions','Protocole original en anglais')}</summary>
 <article lang="en">${dl([['Owner',row.suggested_trial_owner],['Setup',row.setup_in_authorized_valueless_TEST],['Actions',row.actions],['Expected',row.expected_result],['Measure',row.measure],['Redact',row.redacted_evidence]].map(([k,v])=>[k,esc(v)]))}</article></details>
 <div class="pair">${choices(condition(),o.scope||'unrun','scope',t('Setting','Cadre'))}${choices(outcome(),o.result||'unknown','outcome',t('Outcome','Résultat'))}</div>
 <h2>${t('Observed counts and costs','Comptes et coûts observés')}</h2>
 <div class="trio">${Object.entries(metricLabels()).slice(0,6).map(([k,name])=>field(k,name,o[k]??'',false)).join('')}</div>
 <h2>${t('Founder workload','Charge du fondateur')}</h2>
 <div class="trio">${Object.entries(metricLabels()).slice(6).map(([k,name])=>field(k,name,o[k]??'',false)).join('')}</div>
 <div id="trialSummary" role="status"></div>${button(t('Export observations','Exporter les observations'),'save','observations','class="primary"')}</div>`;
 trialSummary();
}
function trialSummary(){
 const o=observations[trialKey()]||{}, metrics=Object.keys(metricLabels()), workload=metrics.slice(6);
 const valid=metrics.every(k=>!o[k]||R.atoms(o[k]))&&(!o.attempts||!o.unassisted||BigInt(o.attempts)>=BigInt(o.unassisted))
   &&(!o.scope||o.scope!=='unrun'||(o.result==='unknown'&&metrics.every(k=>!o[k])));
 const complete=valid&&workload.every(k=>R.atoms(o[k]));
 const total=complete?String(workload.reduce((sum,k)=>sum+BigInt(o[k]),0n)):t('Incomplete','Incomplet');
 $('trialSummary').innerHTML=valid?`<p class="info">${t('Founder interactions','Interventions du fondateur')} · ${total}</p>`:
 `<p class="risk">${t('Check the setting and whole numbers. Unaided successes cannot exceed attempts.','Vérifiez le cadre et les nombres entiers. Les réussites sans aide ne peuvent dépasser les tentatives.')}</p>`;
 return valid;
}
function updateTrial(){
 const o={scope:$('scope').value,result:$('outcome').value};
 for(const k in metricLabels())o[k]=$(k).value;
 observations[trialKey()]=o;
 o.valid=trialSummary();
}
function exportTrials(){
 const rows=evidence.trials.flatMap(r=>['en','fr'].map(language=>({
  id:r.trial_id,language,cases:r.related_case_ids.split(',').map(x=>x.trim()),
  data:observations[trialKey(r.trial_id,language)]||{scope:'unrun',result:'unknown'},independentReview:null,acceptance:null})));
 if(rows.some(r=>r.data.valid===false)){
  modal(t('Check the entries','Vérifier la saisie'),list(rows.filter(r=>r.data.valid===false).map(r=>trialKey(r.id,r.language))));return;
 }
 save('observations.json',{schema:'genesis-control/observations/2',source:evidence.source||null,rules:R.version,rows});
}
const methods=()=>[t('Individual approval','Approbation individuelle'),t('Exact advance order','Ordre préalable exact'),t('Standing grant','Autorisation permanente')];
const operators=()=>[...roles.slice(0,5).map(x=>x[L]),t('Participant or claimant','Participant ou requérant'),t('Witness or ratifier','Témoin ou ratificateur'),t('Assistance and other roles','Assistance et autres rôles')];
const tasks=()=>({
 setup:t('Initial setup','Mise en place'),advance:t('Advance orders','Ordres préalables'),approval:t('Other approvals','Autres accords'),
 routine:t('Routine work','Travail courant'),exceptions:t('Exceptions','Exceptions'),support:t('Help','Assistance'),
 recovery:t('Recovery','Rétablissement'),renewal:t('Renewal','Renouvellement'),exit:t('Exit','Sortie')});
const service=()=>({
 assigned:t('Assigned','Assignés'),attempted:t('Attempted','Commencés'),eligible:t('Eligible among all assigned','Admissibles parmi les tâches assignées'),
 intersection:t('Attempted and eligible','Commencés et admissibles'),correct:t('Correct and on time','Réussites à temps'),
 late:t('Late','En retard'),blocked:t('Blocked work','Travail bloqué'),refused:t('Justified refusals','Refus justifiés'),
 unknown:t('Unverified','Non vérifiés'),overdue:t('Overdue claims','Créances en retard'),exposure:t('Exposure · TEST atoms','Exposition · atomes TEST'),
 duplicate:t('Duplicate effects','Effets en double'),falseFinal:t('False finality','Fausse finalité'),harm:t('Other critical errors','Autres erreurs critiques'),
 duration:t('Elapsed minutes','Durée en minutes'),first:t('One-off costs · CAD cents','Coûts ponctuels · cents CA'),repeat:t('Recurring · CAD cents','Récurrents · cents CA'),
 contacts:t('Routine Founder contacts','Contacts courants du fondateur'),strategic:t('Strategic or exceptional','Stratégiques ou exceptionnels'),alerts:t('Duplicate alerts','Alertes en double')});
let approach=0,operator=0;
const worksheets=Array.from({length:3},()=>({service:{},minutes:Array.from({length:8},()=>({}))}));
const quantity=v=>/^(0|[1-9][0-9]*)$/.test(v)&&Number.isSafeInteger(Number(v));
function tally(sheet){
 const s=sheet.service,all=Object.keys(service()).map(k=>s[k]),hours=sheet.minutes.flatMap(row=>Object.keys(tasks()).map(k=>row[k]));
 const total=hours.every(quantity)?hours.reduce((sum,x)=>sum+Number(x),0):null;
 const faults=['duplicate','falseFinal','harm'].some(k=>Number(s[k])>0);
 const bound=['assigned','attempted','eligible'].every(k=>quantity(s[k]));
 const minimum=bound?Math.max(0,Number(s.attempted)-(Number(s.assigned)-Number(s.eligible))):null;
 const maximum=bound?Math.min(Number(s.attempted),Number(s.eligible)):null;
 const invalid=[...hours,...all].some(v=>v&&!quantity(v))||(total!==null&&!Number.isSafeInteger(total))||
   (quantity(s.first)&&quantity(s.repeat)&&!Number.isSafeInteger(Number(s.first)+Number(s.repeat)))||
   (bound&&(minimum>maximum||quantity(s.intersection)&&(Number(s.intersection)<minimum||Number(s.intersection)>maximum)))||
   (quantity(s.intersection)&&Number(s.correct||0)+Number(s.late||0)>Number(s.intersection))||
   (quantity(s.eligible)&&quantity(s.assigned)&&Number(s.eligible)>Number(s.assigned))||
   (quantity(s.eligible)&&Number(s.correct||0)+Number(s.late||0)>Number(s.eligible));
 const complete=!invalid&&total!==null&&all.every(quantity);
 const unit=complete&&Number(s.correct)>0?total/Number(s.correct):null;
 const costCents=complete?Number(s.first)+Number(s.repeat):null;
 const timelyShare=complete&&Number(s.eligible)>0?Number(s.correct)/Number(s.eligible):null;
 return {complete,invalid,faults,minimum,maximum,timelyShare,minutes:invalid?null:total,unit,costCents,perSuccessCents:unit===null?null:costCents/Number(s.correct)};
}
function workload(){
 const sheet=worksheets[approach];
 $('main').innerHTML=intro(t('Local comparison · human observations','Comparaison locale · observations humaines'),t('What did a correct result cost?','Combien coûte un résultat correct ?'),
 t('Match the same demand, period, risk and safeguards. Enter one role’s minutes at a time. Count a person’s time once, even with several roles. Leave unknowns blank.','Comparez la même demande, période, exposition et protection. Saisissez les minutes par rôle. Comptez une seule fois le temps de chaque personne. Laissez les inconnues en blanc.'))+
 '<div class="grid"><aside><h2>'+t('Matched work','Travail comparable')+'</h2>'+
 choices(methods().map((x,i)=>[i,x]),approach,'method',t('Method','Méthode'))+
 choices(operators().map((x,i)=>[i,x]),operator,'worker',t('Role group','Groupe de rôles'))+
 '<p class="info">'+t('Use anonymized totals. Enter a zero only when observed. A refusal is separate from a missed service.','Utilisez des totaux anonymisés. Saisissez zéro uniquement si observé. Distinguez le refus du service manqué.')+'</p>'+links(['A34','R315-05','12.6'])+
 '</aside><article><div class="card"><h2>'+esc(operators()[operator])+t(' · person-minutes',' · minutes-personnes')+'</h2><div class="trio">'+
 Object.entries(tasks()).map(([k,label])=>field('mins-'+k,label,sheet.minutes[operator][k]??'',false)).join('')+
 '</div><h2>'+t('Whole workload · enter once per method','Charge totale · une fois par méthode')+'</h2><p>'+
 t('Include unattempted work. Eligibility covers all assigned work. Count the overlap separately. Use one observation period and whole units. Count an invoice once even when paid in parts. Keep flags for harm and arrears separate.','Incluez les tâches jamais commencées. L’admissibilité porte sur toutes les tâches assignées. Comptez séparément celles qui sont aussi commencées. Utilisez une même période et des unités entières. Comptez une facture une fois, même réglée par tranches. Distinguez les préjudices et les arriérés.')+
 '</p><div class="trio">'+Object.entries(service()).map(([k,label])=>field('svc-'+k,label,sheet.service[k]??'',false)).join('')+
 '</div></div><div class="card"><h2>'+t('Comparable totals','Totaux comparables')+'</h2><div id="comparison" role="status"></div>'+
 '<p>'+t('Only compare verified and equally protective methods. Record evidence of independence, period, comparable demand, external costs and contrary findings in the protected review. No method is selected here.','Comparez uniquement des méthodes vérifiées offrant la même protection. Consignez les preuves d’indépendance, la période, la demande, les frais externes et les résultats contraires dans le dossier protégé. Aucune sélection ici.')+'</p>'+
 button(t('Export comparison','Exporter la comparaison'),'save','costs')+'</div></article></div>';
 comparison();
}
function comparison(){
 const format=n=>n===null?t('Unknown','Inconnu'):n.toLocaleString(L?'fr-CA':'en-CA',{maximumFractionDigits:3});
 $('comparison').innerHTML=worksheets.map((sheet,i)=>{
  const o=tally(sheet);
  const covers=sheet.minutes.filter(row=>Object.keys(tasks()).every(k=>quantity(row[k]))).length;
  return '<h3>'+methods()[i]+' · '+covers+'/8</h3>'+
  (o.invalid?'<p class="risk">'+t('Enter safe whole numbers. Check assigned, attempted, eligible and completed counts.','Entrez des nombres entiers représentables. Vérifiez les nombres de tâches assignées, commencées, admissibles et réussies.')+'</p>':
   (o.faults?'<p class="risk">'+t('Critical finding. Stop reliance and investigate.','Constat critique. Suspendre toute utilisation et examiner.')+'</p>':'')+
   dl([[t('Possible attempted and eligible range','Fourchette des tâches commencées et admissibles'),o.minimum===null?format(null):format(o.minimum)+' – '+format(o.maximum)],
   [t('Timely share of all eligible assignments','Part des tâches admissibles réussies à temps'),o.timelyShare===null?format(null):format(o.timelyShare*100)+' %'],
   [t('Person-minutes','Minutes-personnes'),format(o.minutes)],
   [t('Total CAD','Total $ CA'),format(o.costCents===null?null:o.costCents/100)],
   [t('Minutes per correct, timely result','Minutes par réussite à temps'),o.complete&&!Number(sheet.service.correct)?t('Undefined','Non défini'):format(o.unit)],
   [t('CAD per correct, timely result','$ CA par réussite à temps'),o.complete&&!Number(sheet.service.correct)?t('Undefined','Non défini'):format(o.perSuccessCents===null?null:o.perSuccessCents/100)]]))+'<hr>';
 }).join('');
}
function exportCosts(){
 if(worksheets.some(w=>tally(w).invalid)){
  modal(t('Review inputs','Vérifier les données'),list(methods().filter((_,k)=>tally(worksheets[k]).invalid)));return;
 }
 save('workload.json',{schema:'genesis-control/workload/2',source:evidence.source||null,
  status:'UNVERIFIED_INPUTS',independentReview:null,roleOrder:['founder','governor','reviewer','custodian','operator','participantOrClaimant','witnessOrRatifier','supportOrOther'],
  methods:worksheets.map((s,i)=>({method:['individual','exact','standing'][i],...s,totals:tally(s)}))});
}

function guide(){
 $('main').innerHTML=intro(t('Quickstart','Démarrage'),t('Prepare, inspect, verify','Préparer, examiner, vérifier'),t('Use this offline aid without logging in. Select Français or English in the header at any time.','Utilisez cet outil hors ligne sans connexion. Sélectionnez Français ou English dans l’en-tête à tout moment.'))+
 `<div class="card"><ol>
 <li>${t('Use Sources to search in English or French. Return to the same task from a citation. Search terms are never sent.','Utilisez Sources pour chercher en français ou en anglais. Revenez à la tâche depuis un renvoi. Aucun terme de recherche n’est envoyé.')}</li>
 <li>${t('Earlier histories retain their own origins. R3.18 qualification remains open.','Les historiques antérieurs conservent leurs origines. La qualification R3.18 reste ouverte.')}</li>
 <li>${t('Use W11 for a lost quorum. A constituted reviewer body has its own plan, distinct from W10 office continuity. This plan supplies neither a Governor vote nor permission to pay.','Utilisez W11 en cas de perte de quorum. Les examinateurs déjà constitués disposent de leur propre plan, distinct de la continuité W10. Ce plan ne fournit ni vote de gouverneur ni permission de payer.')}</li>
 <li>${t('Choose a perspective and decision. The example values are editable and carry no authority. The Founder can open the continuity question immediately.','Choisissez un point de vue et une décision. Les valeurs modifiables ne confèrent aucun pouvoir. Le fondateur peut examiner immédiatement la question de continuité.')}</li>
 <li>${t('Select the authority phase. Enter all seats, conflicts and eligible votes. For payments, account for fees, prior use and reservations across copies.','Choisissez la phase de gouvernance. Indiquez tous les sièges, les conflits et les voix admissibles. Pour les paiements, incluez les frais, les dépenses et les réservations de toutes les copies.')}</li>
 <li>${t('Read the linked English clauses. A material language conflict requires review. Check the exact preference before exporting. Reopen the decision if terms change.','Lisez les clauses anglaises liées. Tout écart linguistique important exige un examen. Vérifiez l’avis exact avant de l’exporter. Réexaminez toute modification.')}</li>
 <li>${t('In Handoff, compare H12 with H19, follow H40 through H46, then inspect H49. Compare the proof file locally and replay the authentic original on a separate verifier.','Dans Transition, comparez H12 et H19, suivez H40 à H46 puis examinez H49. Comparez le fichier localement et rejouez l’original authentifié sur un vérificateur distinct.')}</li>
 <li>${t('If access is lost, choose Lost access. Export only the outline. Confirm the protected route independently before sharing personal evidence.','En cas de perte, choisissez Accès perdu. Exportez uniquement le plan de demande. Vérifiez la voie protégée de façon indépendante avant toute communication de preuve personnelle.')}</li>
 <li>${t('Drafts have no effect. TEST histories show certified fixture outcomes. Read the instrument, then the execution condition. The raw standing flag in exports tracks only the quorum-loss exception.','Les brouillons sont sans effet. Les historiques TEST montrent les résultats certifiés de l’essai. Lisez l’acte puis la condition d’exécution. Dans l’exportation, le champ brut standing indique uniquement l’exception en cas de perte de quorum.')}</li>
 <li>${t('Keep practice separate from observation. Use the neutral T14 prompt before offering help. For earned claims combine T05, T06 and T14. Keep T13 for correction and refusal.','Séparez l’exercice de l’observation. Donnez la consigne neutre T14 avant toute aide. Pour les créances acquises, combinez T05, T06 et T14. Gardez T13 pour la correction et le refus.')}</li>
 <li>${t('For a missing reply, choose the correct TEST origin and find the original effect. Match the receipt against a pinned file. Resolve conflicting readers before proceeding.','En cas de réponse perdue, choisissez la bonne origine TEST et retrouvez l’effet initial. Comparez le reçu au fichier de référence. Résolvez tout désaccord entre lecteurs avant de poursuivre.')}</li>
 <li>${t('Compare workload across all roles from setup to exit. Use verified zeroes only. Compare equal protections and demand.','Comparez la charge de tous les rôles, de la mise en place à la sortie. Inscrivez uniquement les zéros vérifiés. Comparez à protection et demande égales.')}</li>
 <li>${t('For research, select a trial, enter observed counts and export all rows. Unobserved outcomes stay unknown. Keyboard users can Tab between actions, press Enter to choose and Escape to dismiss a dialog.','Pour la recherche, choisissez un essai, consignez les observations et exportez toutes les lignes. Les résultats non observés restent inconnus. Au clavier, utilisez Tab pour naviguer, Entrée pour choisir et Échap pour fermer une boîte de dialogue.')}</li></ol>
 ${remedyGap()}
 <p class="risk">${t('No authenticated language, wallet, intake service, signer, live quorum, contract interpreter or field acceptance is connected. Keep confidential materials with their lawful custodian.','Aucune langue authentifiée, aucun portefeuille, guichet, signataire, quorum actif, interpréteur de contrats ou résultat de terrain connecté. Gardez les éléments confidentiels sous garde légitime.')}</p>
 ${links(['21.4','5.5','10.1','12.6'])}</div>`;
}
function go(id){
 if(!ids(role).includes(id))role=readerFor[id];
 changeWork(id);view='decisions';draw();
}
document.addEventListener('click',e=>{
 const link=e.target.closest('a[href^="#"]');
 if(link?.hash&&link.hash===location.hash){deepLink();return}
 const b=e.target.closest('button');if(!b)return;
 const d=b.dataset;
 if(d.timer){timerAction(d.timer);return}
 if(b.id==='lang'){L=1-L;draw(false);reflectDraft();$('lang').focus();return}
 if(b.id==='close'){$('dialog').close();return}
 if(b.id==='recover'){role=5;go('W12');return}
 if(d.reviewHeight){reviewHeight=Number(d.reviewHeight);reviewRefresh('reviewSummary');return}
 if(d.save==='review'){
  const {origin,pin,tip,frames}=evidence.reviewers[reviewKey];
  save('reviewer-H'+reviewHeight+'.json',{schema:'genesis-control/reviewer-locator/1',origin,tip,
   reportSha256:pin,profile:reviewKey,authority:false,source:evidence.source,status:'ISOLATED_TEST_LOCATOR_ONLY',
   block:frames[reviewHeight-1]});return
 }
 if(d.practice){historyStack=[];practice(d.practice);return}
 if(d.practiceLang){
  const shown=$('answer').open;
  L=1-L;draw(false);reflectDraft();practice(d.practiceLang);$('answer').open=shown;
  $('body').querySelector('[data-practice-lang]').focus();return;
 }
 if(d.parallel){dualGuide=!dualGuide;$('otherGuide').hidden=!dualGuide;b.setAttribute('aria-pressed',dualGuide);rotateSpan();return}
 if(d.print){printTasks();return}
 if(d.clear==='taskFind'){taskQuery=$('taskFind').value='';findTask();$('taskFind').focus();return}
 if(d.localize){
  L=1-L;draw(false);reflectDraft();reference(historyStack.pop());return;
 }
 if(d.resume||d.openwork){
  const backToPractice=d.resume&&$('dialog').open&&!!$('answer');
  if($('dialog').open)$('dialog').close();
  if(d.openwork&&d.openwork!==work)go(d.openwork);
  else {view='decisions';draw();reflectDraft();
   (backToPractice?$('practice'):$('workflow')).focus();
  }
  return;
 }
 if(d.clear==='query'){query=$('query').value='';search();$('query').focus();return}
 if(d.work){
  // A private challenge is a request by the affected party, never an
  // independent review of that same request.
  if(d.work==='W12'&&view==='histories'&&![0,5,6,7].includes(role))role=readerFor.W12;
  go(d.work);return
 }
 if(d.view){view=d.view;draw();if(view==='decisions')reflectDraft();return}
 if(d.inspect){selectedRun=primary;selectedHeight=Number(d.inspect);view='histories';draw();$('record').focus();return}
 if(d.run){selectedRun=d.run;selectedHeight=1;view='histories';draw();$('runSelect').focus();return}
 if(d.runheight){selectedHeight=Number(d.runheight);histories();$('record').focus();return}
 if(d.save==='run'){
  const {audit,blocks}=evidence.runs[selectedRun];
  save(selectedRun+'-H'+selectedHeight+'.json',{schema:'genesis-control/locator/2',ruleModel:R.version,origin:audit.origin,
    source:audit.edition,profile:selectedRun,block:blocks[selectedHeight-1],status:'ISOLATED_TEST_LOCATOR_ONLY'});return;
 }
 if(d.height){height=Number(d.height);view='handoff';draw();return}
 if(d.trial){if($('dialog').open)$('dialog').close();trial=d.trial;view='trials';draw();return}
 if(d.ref){if(!$('dialog').open)historyStack=[];reference(d.ref);return}
 if(d.back){historyStack.pop();reference(historyStack.pop());return}
 if(d.choice){confirmChoice(d.choice);return}
 if(d.confirm){
  if(review&&JSON.stringify(review)===JSON.stringify(packet(review.action))){
   draft=review;$('dialog').close();reflectDraft();$('result').focus();
  }else modal(t('Draft changed','Projet modifié'),t('Review the new terms.','Vérifiez les nouvelles modalités.'));
  return;
 }
 if(d.petition){
  save('request-outline.json',{schema:'genesis-control/request/1',language:lang(),route:d.petition,
   objective:'independent-review',status:'UNSENT',case:null,authority:false,
   next:t('Authenticate the intake route independently. Request a receipt, reviewer and appeal procedure.','Authentifiez le guichet séparément. Demandez un reçu, un examinateur et la voie d’appel.')});return;
 }
 if(d.save==='draft'&&draft)save(work+'-preference.json',draft);
 if(d.save==='costs')exportCosts();
 if(d.save==='observations')exportTrials();
 if(d.save==='locator'){
  const h=evidence.history;save('433-H'+height+'.json',{schema:'genesis-control/locator/1',manifest:h.manifest,
    origin:h.origin,source:h.source,block:h.blocks[height],status:'HISTORICAL_LOCATOR_ONLY'});
 }
});
document.addEventListener('input',e=>{
 const {id,value}=e.target;
 // The observed role belongs to the session and is independent of
 // the current screen, workload worksheet and acting perspective.
 if(id==='captureRole'){capture.role=value;rotateSpan();return}
 if(view==='workload'&&(id.startsWith('svc-')||id.startsWith('mins-'))){
  if(id.startsWith('svc-'))worksheets[approach].service[id.slice(4)]=value;
  if(id.startsWith('mins-'))worksheets[approach].minutes[operator][id.slice(5)]=value;
  comparison();return
 }
 if(id==='taskFind'){taskQuery=value;findTask();return}
 if(id==='query'){query=value;search();return}
 if(view==='trials'&&(id==='scope'||id==='outcome'||Object.hasOwn(metricLabels(),id))){
  updateTrial();return
 }
 if(view!=='decisions')return;
 if(work==='W13'&&Object.hasOwn(exampleWindow,id)){exampleWindow[id]=value;draft=null;review=null;assess();return}
 if(work==='W11'&&['affectedBody','loss','condition'].includes(id)){
  restoreExample[id==='affectedBody'?'body':id]=value;draft=null;review=null;inputs.language='unknown';$('language').value='unknown';assess();return
 }
 if(id==='phase'){phase=value;if($('admission'))inputs.admission=$('admission').value='fresh';inputs.yes='0';if($('yes'))$('yes').value='0';inputs.language='unknown';$('language').value='unknown'}
 else if(Object.hasOwn(inputs,id)){
  inputs[id]=value;
  if(!['yes','language','conflict'].includes(id)){inputs.yes='0';if($('yes'))$('yes').value='0';inputs.language='unknown';$('language').value='unknown'}
 }else return;
 draft=null;review=null;assess();
});
document.addEventListener('change',e=>{
 const {id,value}=e.target;
 if(id==='variant'){
  variant=value;
  const pane=document.createElement('template');
  pane.innerHTML=variantCard();
  $('countResult').innerHTML=pane.content.querySelector('#countResult').innerHTML;
  const old=$('countStudy').querySelector('#countResult + p:not(.muted)');
  if(old)old.remove();
  const example=pane.content.querySelector('#countResult + p:not(.muted)');
  if(example)$('countResult').after(example);
  return
 }
 if(id==='reviewKey'){reviewKey=value;reviewHeight=1;reviewRefresh(id);return}
 if(id==='reviewHeight'){reviewHeight=Number(value);reviewRefresh(id);return}
 if(id==='reviewFile')matchProof(e.target.files[0],evidence.reviewers[reviewKey].frames[reviewHeight-1].sha256);
 if(id==='openingMode'){openingMode=value;$('opening').outerHTML=openingPanel();$('openingMode').focus();return}
 if(id==='scopeFilter'){scopeFilter=value;search();return}
 if(id==='relationship'){
  const source=historyStack.at(-1);
  $('linked').innerHTML=links(evidence.index[source][2].filter(k=>value==='all'||evidence.edges[source][k].includes(value)));return
 }
 if(id==='method'||id==='worker'){
  if(id==='method')approach=Number(value);else operator=Number(value);
  workload();$(id).focus();return
 }
 if(id==='role'){role=Number(value);go(ids(role)[0]);$('role').focus()}
 if(id==='workflow'){go(value);$('workflow').focus()}
 if(id==='trialSelect'){trial=value;trials();rotateSpan();$('trialSelect').focus()}
 if(id==='readerRole'){role=Number(value);changeWork(ids(role)[0]);histories();$('readerRole').focus()}
 if(id==='lookup'&&value){selectedHeight=Number(value);histories();$('record').focus()}
 if(id==='runSelect'){selectedHeight=Number(value);histories();$('runSelect').focus()}
 if(id==='runProof')matchProof(e.target.files[0],evidence.runs[selectedRun].blocks[selectedHeight-1].sha256)
 if(id==='proof')matchProof(e.target.files[0]);
});
draw(false);
addEventListener('hashchange',deepLink);deepLink();
})();
