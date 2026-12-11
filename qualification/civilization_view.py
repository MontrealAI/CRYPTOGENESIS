"""Local SOVEREIGN Studio views. The native signing and founding interfaces remain separate."""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SOVEREIGN Ω · Studio</title><link rel="stylesheet" href="/studio.css">
<script defer src="/studio.js"></script></head>
<body><header><strong><b>Ω</b> SOVEREIGN</strong><button id="lang" type="button">FR</button></header>
<main><div class="scope" id="scope">TEST · Offline rehearsal</div><h1 id="heading">Studio</h1>
<p id="intro"></p><nav id="nav"></nav>
<div id="notice" role="status" aria-live="polite"></div>
<section id="panel" aria-label="Studio"></section>
<section id="result" hidden><h2 id="label"></h2><p id="summary"></p>
<details><summary id="details"></summary><pre id="data"></pre></details>
<button id="export" type="button"></button></section></main></body></html>"""

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#0c1122;color:#f4f4fb;font:17px/1.58 system-ui,sans-serif}
main,header{width:min(1024px,92%);margin:auto}header{display:flex;align-items:center;justify-content:space-between;
padding:20px 0;border-bottom:1px solid #3e425d}header strong{letter-spacing:.15em;font-size:14px}
b{font:30px Georgia,serif;color:#ecc98a;vertical-align:middle;margin-right:7px}
main{padding:36px 0 100px}h1,h2{font:normal clamp(34px,5vw,57px)/1.18 Georgia,serif;
margin:.4em 0}h2{font-size:28px}p{max-width:76ch;margin:10px 0 22px;color:#c9cce0}
.scope{color:#89dfd0;text-transform:uppercase;letter-spacing:.12em;font-size:13px;font-weight:650}
section{margin-top:18px;padding:clamp(15px,3vw,29px);border:1px solid #363f5f;
background:#141b32;border-radius:15px}nav{display:flex;flex-wrap:wrap;border-bottom:1px solid #3e425d}
button,input,textarea,select{border:1px solid #657298;border-radius:7px;padding:10px 16px;
font:inherit;color:inherit;background:#1b2341}button{font-weight:600;cursor:pointer;
margin:4px 7px 4px 0;min-height:44px}button:hover:enabled{border-color:#f2d69f}
button:disabled{opacity:.6;cursor:wait}.primary{background:#f3d59b;color:#161325;border-color:transparent}
button:focus-visible,input:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid #84e6de;outline-offset:3px}
nav button{border:0;border-bottom:3px solid transparent;border-radius:0;background:transparent;
padding:9px 6px;margin-right:20px;margin-bottom:0}nav button[aria-pressed=true]{border-color:#eec987;color:#f3d59b}
#notice{margin-top:12px;color:#ffe0a9;white-space:pre-wrap;overflow-wrap:anywhere}
label{display:block;color:#e2def6;margin:15px 0;font-size:16px}input,textarea{display:block;
width:100%;margin:5px 0;background:#0c1226}textarea,pre{font:14px/1.5 ui-monospace,monospace;
white-space:pre-wrap;overflow-wrap:anywhere}textarea{min-height:13rem}pre{max-height:55vh;
overflow:auto;padding:12px;background:#090f20}details{margin:18px 0}summary{cursor:pointer;color:#95ddd2}
ol{padding-left:23px;column-count:2}li{break-inside:avoid;color:#c9cce0}li[aria-current]{color:#f3d59b;font-weight:700}
#summary{white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:640px){ol{column-count:1}main{padding-top:18px}nav button{margin-right:7px;font-size:15px}button{font-size:16px}}
"""

SCRIPT = r"""
'use strict';
const $ = id => document.getElementById(id);
const incoming = location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(incoming)) {
  sessionStorage.setItem('studio', incoming);
  history.replaceState(null, '', '/');
}
const token = sessionStorage.getItem('studio');
let fr = navigator.language.startsWith('fr'), page = 0, busy = false, state, output, resultSummary, example;
let subject = 'test-member', invitation = '', orderId = '', planId = '', planText = '', workText = '';
const t = (a,b) => fr ? b : a;
const pretty = v => JSON.stringify(v,null,2);
function read(text) {
  return JSON.parse(text,(_,v)=>{
    if(typeof v==='number' && !Number.isSafeInteger(v)) throw Error(t('Use exact, safe integers.','Utilisez des entiers exacts et sûrs.'));
    return v;
  });
}
let researchText='';
let checkText=pretty({invoices:100,correct:98,missed_duplicates:0,charge:59,fee:2,limit:61});
function el(tag, parent, text, klass) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (klass) e.className = klass;
  parent.append(e);
  return e;
}
function button(root,label,handler,primary=false) {
  const e=el('button',root,label,primary?'primary':'');
  e.type='button'; e.onclick=handler;
  return e;
}
function input(root,title,data,set,area=false) {
  const e=el(area?'textarea':'input',el('label',root,title));
  e.value=data; e.spellcheck=false; e.oninput=()=>set(e.value);
  return e;
}
async function api(route,data={}) {
  if(!token) throw Error(t('Reopen the private launch link.','Rouvrez le lien privé.'));
  const r=await fetch('/api/'+route,{method:'POST',credentials:'omit',cache:'no-store',
    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify(data)});
  const result=await r.json();
  if(!r.ok) throw Error(result.error);
  return result;
}
function display(data,en,ca) {
  output=data; resultSummary=[en,ca];
  $('result').hidden=false; $('summary').textContent=t(en,ca); $('data').textContent=pretty(data);
}
async function execute(work) {
  if(busy) return;
  busy=true;
  for(const e of document.querySelectorAll('button, input, textarea')) e.disabled=true;
  $('notice').textContent=t('Working locally…','Traitement local…');
  $('result').hidden=true; output=null;
  try {await work(); $('notice').textContent='';}
  catch(err) {
    $('notice').textContent=t('Check the last receipt before retrying. ','Vérifiez le dernier reçu avant de réessayer. ')+err.message;
    try {state=await api('state');} catch {state=null;}
  } finally {
    busy=false;
    for(const e of document.querySelectorAll('button, input, textarea')) e.disabled=false;
    render();
  }
}
function record(action,args={}) {
  return execute(async()=>{
    const command={case:state.case,profile:state.profile,revision:state.revision,id:crypto.randomUUID(),action,args};
    const r=await api('record',command); state=r.state;
    if(action==='invite') invitation=r.receipt.result.invitation;
    if(['accept','decline','withdraw','contest','revoke'].includes(action)) invitation='';
    const status=r.receipt.result.status || r.receipt.result.disposition;
    if(status==='unavailable'){
      invitation='';
      display(r.receipt,'Replay failed. Campaign paused. Inspect the retained case.',
        'Échec de la relecture. Campagne suspendue. Vérifiez le dossier conservé.');
      return;
    }
    display(r.receipt,'Local TEST receipt · '+status,'Reçu TEST local · '+status);
  });
}
function render() {
  document.documentElement.lang=fr?'fr-CA':'en';
  $('lang').textContent=fr?'EN':'FR';
  $('scope').textContent=t('TEST · Local only · No funds or outbound invitations','TEST · Local seulement · Aucun fonds ni envoi');
  $('heading').textContent=t('Sovereign Studio','Studio souverain');
  $('intro').textContent=t('Run a mission, inspect evidence and recover a certified TEST origin. The protected founding console remains separate.',
    'Exécutez une mission, examinez les preuves et retrouvez une origine TEST certifiée. La console de fondation protégée demeure distincte.');
  $('label').textContent=t('Result','Résultat');
  $('details').textContent=t('Inspect the full record','Examiner le dossier complet');
  $('export').textContent=t('Save JSON','Enregistrer le JSON');
  if(output) display(output,...resultSummary);
  const nav=$('nav'), p=$('panel');
  nav.replaceChildren(); p.replaceChildren();
  const tabs=t(['Missions','Genesis','Pioneers','Discovery','Experiments'],['Missions','Genèse','Pionniers','Découverte','Expériences']);
  tabs.forEach((title,n)=>{
    const b=button(nav,title,()=>{page=n;output=null;$('result').hidden=true;$('notice').textContent='';render()});
    b.setAttribute('aria-pressed',String(n===page));
  });
  if(!state || !example) {
    button(p,t('Reconnect','Reconnecter'),connect,true);
    return;
  }
  if(page===0) {
    el('h2',p,t('Reconcile invoices','Rapprocher les factures'));
    el('p',p,t('Compare three methods on local data. The sample includes duplicates, conflicts and missing invoices. Costs and savings are illustrative TEST units.',
      'Comparez trois méthodes sur des données locales. L’exemple inclut des doublons, des conflits et des factures manquantes. Les coûts et les économies sont illustratifs en unités TEST.'));
    button(p,t('Run two linked missions','Exécuter deux missions liées'),()=>execute(async()=>{
      const v=await api('sample');
      const summary=v.missions.map(x=>x.id+' · '+x.reward_class+' · '+x.net+' TEST').join('\n');
      display(v,summary+'\nReview only. No payment.',summary+'\nExamen seulement. Aucun paiement.');
    }),true);
    button(p,t('Replay my missions','Rejouer mes missions'),()=>execute(async()=>{
      const v=await api('history'); display(v,'Journal height '+v.height,'Hauteur du journal '+v.height);
    }));
    el('h2',p,t('Plan your own mission','Préparer une mission'));
    el('p',p,t('Use de-identified invoice IDs and integer amounts. Review the selected method, then check the complete order. The journal keeps both accepted and rejected work.',
      'Utilisez des identifiants anonymes et des montants entiers. Examinez la méthode choisie puis la commande. Le journal conserve les travaux acceptés et refusés.'));
    const form=readSafePlan();
    function readSafePlan(){try{return read(planText);}catch{return null;}}
    if(form){
      const edit=(k,v)=>{
        const current=readSafePlan(); if(!current) return;
        current[k]=v;planId='';orderId='';planText=pretty(current);terms.value=planText;
      };
      input(p,t('Who receives the work?','Qui reçoit le travail ?'),form.beneficiary,v=>edit('beneficiary',v));
      const ceiling=input(p,t('Maximum total · TEST','Plafond total · TEST'),form.limit,v=>edit('limit',/^\d+$/.test(v)?Number(v):null));
      ceiling.inputMode='numeric';
    }
    const terms=input(p,t('Plan · JSON','Plan · JSON'),planText,v=>{planText=v;planId='';orderId='';},true);
    button(p,t('Compare methods','Comparer les méthodes'),()=>execute(async()=>{
      planId='';orderId='';
      const plan=read(planText), r=await api('plan',plan);
      orderId=''; planId=r.within_budget?r.plan_id:'';
      const old=read(workText);
      for(const k of ['expected','reported','estimates','beneficiary','fee','award']) old[k]=plan[k];
      old.rights.owner=plan.beneficiary;
      workText=pretty(old);
      display(r,r.selected+' · '+r.maximum_debit+' TEST · '+(planId?'Ready for review':'Over budget'),
        r.selected+' · '+r.maximum_debit+' TEST · '+(planId?'Prêt pour examen':'Budget dépassé'));
    }));
    if(planId) {
      const order=()=>({plan:read(planText),plan_id:planId,request:read(workText)});
      input(p,t('Review all terms and costs · JSON','Examiner les conditions et les coûts · JSON'),workText,v=>{
        workText=v;orderId='';if($('submitOrder')) $('submitOrder').disabled=true;
      },true);
      button(p,t('Review complete order','Examiner la commande'),()=>execute(async()=>{
        orderId='';
        const v=await api('review',order()); orderId=v.order_id;
        const total=v.work_id+' · '+v.beneficiary+' · '+v.maximum_debit+' TEST';
        display(v,total+' · Internal use only',total+' · Usage interne seulement');
      }));
      if(orderId) button(p,t('Record TEST mission','Enregistrer la mission TEST'),()=>execute(async()=>{
        const v=await api('invoice',{order:order(),order_id:orderId});
        orderId='';
        display(v,v.id+' · '+v.disposition+' · '+v.net+' TEST',v.id+' · '+v.disposition+' · '+v.net+' TEST');
      }),true).id='submitOrder';
    }
    el('h2',p,t('Check a delivery','Vérifier une livraison'));
    el('p',p,t('Screen reported counts separately. Require 98% correct, no missed duplicates and the full cost within budget. This check cannot settle a mission.',
      'Examinez les résultats déclarés séparément. Exigez 98 % de réponses correctes, aucun doublon manqué et le respect du budget. Aucun règlement.'));
    input(p,t('Delivery · JSON','Livraison · JSON'),checkText,v=>checkText=v,true);
    button(p,t('Check acceptance','Vérifier les critères'),()=>execute(async()=>{
      const v=await api('quality',read(checkText));
      display(v,v.status==='hold'?'Hold delivery':'Ready for review',v.status==='hold'?'Livraison suspendue':'Prêt pour examen');
    }));
  } else if(page===1) {
    const names=t(['Arrival','Initiation','Identity','Allocations','Dynasty','Constitution','Founding review','Create TEST origin','Verify first block','Opening review'],
      ['Arrivée','Lancement','Identité','Répartition','Dynastie','Constitution','Examen de fondation','Créer l’origine TEST','Vérifier le premier bloc','Examen d’ouverture']);
    el('h2',p,t('One recoverable case','Un dossier récupérable'));
    el('p',p,t('The rehearsal writes to this computer. One disposable TEST block is certified locally. This cannot open a financial network.',
      'La répétition est conservée sur cet ordinateur. Un bloc TEST éphémère est certifié localement. Aucune ouverture financière n’est possible.'));
    const list=el('ol',p);
    names.forEach((name,i)=>{
      const item=el('li',list,(i<state.completed.length?'✓ ':'')+name);
      if(i===state.completed.length) item.setAttribute('aria-current','step');
    });
    const act=state.next;
    if(act==='allocations') {
      el('p',p,t('Opening TEST balances in atomic units. Nine decimals. Zero further issuance.',
        'Soldes TEST initiaux en unités atomiques. Neuf décimales. Aucune émission ultérieure.'));
      el('pre',p,pretty(state.terms.allocations));
    }
    if(state.services.checkpoint) {
      el('p',p,t('Certified TEST height ','Hauteur TEST certifiée ')+state.services.checkpoint.height+
        (state.services.current_local_replay?t(' · Local replay current',' · Relecture locale à jour'):t(' · Replay needed',' · Relecture requise')));
      button(p,t('Audit history','Vérifier l’historique'),()=>execute(async()=>{
        const v=await api('audit'); display(v,v.events+' recorded actions',v.events+' actions consignées');
      }));
    }
    if(state.services.checkpoint) button(p,t('Model a signing outage','Simuler une interruption de signature'),()=>execute(async()=>{
      const r=await api('continuity');
      const count=r.trials.filter(x=>x.hold).length;
      display(r,count+' scenarios on hold. Historical ownership verified.',count+' scénarios suspendus. Propriété historique vérifiée.');
    }));
    if(act) {
      const decision=['dynasty','constitution','activation_review'].includes(act);
      if(state.declined) el('p',p,t('Declined. No further act was performed.','Refus enregistré. Aucun acte supplémentaire.'));
      button(p,t('Rehearse · ','Répéter · ')+names[state.completed.length],
        ()=>record(act,decision?{decision:'rehearse'}:{}),true);
      if(decision) button(p,t('Decline','Refuser'),()=>record(act,{decision:'decline'}));
    }
    if(state.services.checkpoint) button(p,t('Replay certificate','Rejouer le certificat'),()=>record('observe'));
    button(p,t('Inspect case','Examiner le dossier'),()=>execute(async()=>{
      state=await api('state'); display(state,'Case '+state.case,'Dossier '+state.case);
    }));
    el('p',p,t('Financial activation and public opening remain closed.','L’activation financière et l’ouverture publique demeurent fermées.'));
  } else if(page===2) {
    el('h2',p,t('AGI Club · Private rehearsal','AGI Club · Répétition privée'));
    el('p',p,t('Use synthetic test- identifiers only. Complete the TEST opening review before enabling an invitation. No messages, allocations or validator seats.',
      'Utilisez uniquement des identifiants fictifs test-. Terminez l’examen d’ouverture TEST avant toute invitation. Aucun envoi, aucune allocation et aucun siège.'));
    input(p,t('Test member','Membre fictif'),subject,v=>{subject=v; invitation=''});
    button(p,t('Resume membership','Retrouver mon dossier'),()=>execute(async()=>{
      const v=await api('member',{subject}); invitation=v.invitation_current?v.invitation:'';
      display(v,'Local status · '+v.status,'État local · '+v.status);
    }));
    button(p,t('Enroll fixture','Inscrire le cas fictif'),()=>record('enroll',{subject,locale:fr?'fr':'en',eligible_until:Math.floor(Date.now()/1000)+86400}));
    button(p,state.campaign_approved?t('Pause campaign','Suspendre'):t('Enable TEST campaign','Activer la campagne TEST'),()=>record('campaign',{enabled:!state.campaign_approved}));
    button(p,t('Prepare invitation','Préparer l’invitation'),()=>record('invite',{subject}));
    if(invitation) button(p,t('Agree to TEST terms','Accepter les conditions TEST'),()=>record('accept',{subject,invitation,terms:state.terms.campaign}),true);
    button(p,t('Decline','Refuser'),()=>record('decline',{subject}));
    button(p,t('Dispute eligibility','Contester'),()=>record('contest',{subject}));
    const appeal=el('details',p);
    el('summary',appeal,t('Review a dispute as a synthetic reviewer','Examiner une contestation comme réviseur fictif'));
    el('p',appeal,t('Restoration requires a new invitation and fresh consent.','La réadmission exige une nouvelle invitation et un nouveau consentement.'));
    for(const decision of ['restore','deny']) button(appeal,decision==='restore'?t('Restore eligibility','Rétablir l’admissibilité'):t('Deny appeal','Rejeter la contestation'),
      ()=>record('resolve',{subject,decision,reviewer:'test-reviewer'}));
    el('p',p,t('Optional contribution. Only the file fingerprint is recorded. Internal use, no public credit.',
      'Contribution facultative. Seule l’empreinte du fichier est enregistrée. Usage interne, sans attribution publique.'));
    const file=el('input',p);file.type='file';file.setAttribute('aria-label',t('Contribution file','Fichier de contribution'));
    button(p,t('Record fingerprint','Enregistrer l’empreinte'),async()=>{
      const f=file.files[0];
      if(!f || f.size>1048576){$('notice').textContent=t('Choose a file of at most 1 MiB.','Choisissez un fichier de 1 Mio maximum.');return;}
      const who=subject;
      const bytes=new Uint8Array(await crypto.subtle.digest('SHA-256',await f.arrayBuffer()));
      if(who===subject)await record('contribute',{subject,artifact_sha256:Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join(''),licence:'internal',credit:false});
    });
    button(p,t('Withdraw','Se retirer'),()=>record('withdraw',{subject}));
    button(p,t('Revoke eligibility','Révoquer l’admissibilité'),()=>record('revoke',{subject}));
  } else if(page===3) {
    el('h2',p,t('Which test should come first?','Quelle question traiter en premier ?'));
    el('p',p,t('Set one objective and list its prerequisites. Each test outcome has a weight, payoff and chance of a positive signal in basis points. Save a revision to rank the next experiment.',
      'Indiquez un objectif et ses prérequis. Chaque résultat comporte un poids, un gain et la probabilité d’un signal positif en points de base. Enregistrez une révision pour classer les expériences.'));
    el('p',p,t('Try the example, then mark the licence finding as negative. The earlier evidence stays in the history. Use one workspace per objective.',
      'Essayez l’exemple, puis indiquez « negative » pour la licence. Le dossier conserve les preuves antérieures. Utilisez un espace de travail par objectif.'));
    input(p,t('Research portfolio · JSON','Portefeuille de recherche · JSON'),researchText,v=>researchText=v,true);
    function present(req,v){
      const next=v.next_question?' · '+v.next_question:'';
      researchText=pretty({...req,previous:v.head});
      display(v,'Revision '+v.revision+' · '+v.recommendation+next,
        'Révision '+v.revision+' · '+({experiment:'expérimenter',stop:'arrêter',defer:'reporter',propose:'proposer',incomplete:'incomplet'}[v.recommendation])+next);
    }
    button(p,t('Save and rank','Enregistrer et classer'),()=>execute(async()=>{
      const req=read(researchText);present(req,await api('discover',req));
    }),true);
    button(p,t('Load last revision','Charger la dernière révision'),()=>execute(async()=>{
      const v=await api('portfolio');present(v.request,v.result);
    }));
  } else {
    el('h2',p,t('Check the limits','Mesurer les limites'));
    for(const [name,en,ca,desc,trad] of [
      ['one','ONE · TEST transfer','ONE · Virement TEST','Device transport simulation with actual signatures. No physical wallet.','Transport simulé avec signatures réelles, sans portefeuille physique.'],
      ['guardian','Guardian · Join and recover','Guardian · Adhésion et reprise','Exercise restart, quorum, backup and spending limits on a fresh local chain.','Vérifier le redémarrage, le quorum, la sauvegarde et les plafonds sur une chaîne locale.'],
      ['revision','Autogenesis · Canary','Autogenèse · Déploiement limité','Compare a bounded policy, restore the previous one on error and test a correction.','Comparer une politique, rétablir la précédente en cas d’erreur et tester une correction.'],
      ['research','100T · Model and comparison','100T · Modèle et comparaison','Logical cohorts and disconnected settlement. The comparison uses synthetic measurements.','Cohortes logiques et règlement différé. La comparaison utilise des mesures fictives.']]){
      button(p,t(en,ca),()=>execute(async()=>display(await api('trial',{name}),desc,trad)),true);
      el('p',p,t(desc,trad));
    }
  }
}
function connect(){return execute(async()=>{state=await api('state');example=await api('example');
  researchText=researchText||pretty(example.research);
  planText=planText||pretty(example.plan);workText=workText||pretty(example.request);});}
$('lang').onclick=()=>{fr=!fr;render()};
$('export').onclick=()=>{
  if(!output)return;
  const a=document.createElement('a'); a.download='sovereign-test.json';
  a.href=URL.createObjectURL(new Blob([pretty(output)],{type:'application/json'}));
  a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
connect();
"""
