"use strict";
const $ = id => document.getElementById(id);
const en = Object.fromEntries([...document.querySelectorAll("[data-i]")].map(el=>[el.dataset.i,el.textContent]));
Object.assign(en,{consensus:"Native consensus",cryptography:"Cryptographic providers",currency:"Currency and fees",compute:"Programmable execution",assets:"Productive assets",authority:"Governance and custody",research:"Research",recovery:"Recovery evidence",recoveryComponent:"Recovery and archives",
  noBaseline:"First local measurement. A change since yesterday requires a trusted measurement from yesterday.",
  compared:"Compared with the previous local measurement from",recorded:"Recorded",files:"files",modified:"changed",missing:"Absent at this revision",unavailable:"No record was supplied.",
  noNetwork:"Supply native history and independently obtained checkpoint pins to verify runtime and recovery here.",noRegistry:"This certified state contains no evolution registry.",noTransitions:"No certified transitions at this checkpoint.",
  protocol:"Protocol",profile:"Launch profile",validators:"Validators / quorum",suites:"Active signature suites",execution:"Compute profile",inactive:"Inactive",root:"State commitment",chain:"Chain commitment",tip:"Certified head",
  id:"Identity",revision:"Source revision",observationID:"Observation receipt",previous:"Previous",current:"Current",measured:"Measured at",production:"Production authority",review:"Review",candidate:"Candidate",parent:"Parent cycle",scope:"Scope",
  yes:"Yes",no:"No",decision:"Recorded decision",metricCheck:"Assignments resolved / examined",researchScope:"Historical research record",sourceCount:"Observed sources",events:"Fresh cryptographic event confirmed",blocks:"Historical blocks checked",restart:"Restart outcome",archive:"Recorded archive digest",
  method:"Method",correct:"Correct",wrong:"Incorrect",abstained:"Abstained",elapsed:"Elapsed (ms)",trial:"Historical trial 1 · recorded wall time",verify:"Verify and inspect",verified:"Source bytes verified",unchanged:"The measured revision still matches the current checkout.",
  stale:"The checkout head has moved. Measure again to inspect it.",stage:"Construction stage",report:"Record",construction:"Candidate construction",frontierRecord:"Frontier watch",comparisonRecord:"Acquisition comparison",
  deps:"Dependencies",sourcePin:"Source",spec:"Specification",implementationPin:"Implementation",evidencePin:"Evidence",replayed:"Native seals replayed",count:"Seals",verifyTime:"Checked at",busy:"Verifying…",loadFail:"Open the private link printed by the local operator and check the configured evidence.",
  inter:"The native verifier replays the selected seals from genesis and checks the independently supplied state root.",boundary:"A source change identifies implementation work. Its operational effect requires corresponding qualification evidence.",transition:"Transition",references:"Source references"});
Object.assign(en,{storage:"Storage and state proofs",wasm:"WebAssembly",evm:"EVM",imports:"Observed imports",registryDelta:"Changed certified components",noNewRegistry:"No certified component changes",noBaseRegistry:"No comparable earlier certified registry"});
const fr={storage:"Stockage et preuves d’état",wasm:"WebAssembly",evm:"EVM",imports:"Importations observées",registryDelta:"Composants certifiés modifiés",noNewRegistry:"Aucun changement de composant certifié",noBaseRegistry:"Aucun registre certifié antérieur comparable",skip:"Aller au contenu",title:"Centre de commande souverain vivant",local:"Opérateur local",observation:"Observation des sources",question:"QU’EST-CE QUI EST DEVENU POSSIBLE POUR SOVEREIGN Ω DEPUIS HIER ?",observe:"Mesurer l’état actuel",source:"Révision enregistrée",components:"Composants suivis",changed:"Composants modifiés",height:"Hauteur native vérifiée",architecture:"Architecture",research:"Recherche",lineage:"Filiation et reprise",evidence:"Preuves",implementation:"Carte de l’implémentation",sourceScope:"Consultez les fichiers enregistrés et les changements depuis la mesure précédente.",runtime:"Environnement vérifié",registry:"Registre des composants gouvernés",candidates:"Candidat et examen",frontier:"Observations de la frontière",alternatives:"Solutions comparées",history:"Filiation des observations",recovery:"Preuves de reprise",replay:"Rejouer l’historique natif",transitions:"Transitions certifiées",artifacts:"Dossiers de recherche enregistrés",artifactScope:"Vérifiez chaque dossier avec son objet Git et son empreinte SHA-256. Les résultats expérimentaux conservent leur portée initiale.",close:"Fermer",
consensus:"Consensus natif",cryptography:"Fournisseurs cryptographiques",currency:"Monnaie et frais",compute:"Exécution programmable",assets:"Actifs productifs",authority:"Gouvernance et garde",recoveryComponent:"Reprise et archives",noBaseline:"Première mesure locale. Il faut une mesure de confiance prise hier pour établir les changements depuis hier.",compared:"Comparaison avec la mesure locale précédente du",recorded:"Enregistré",files:"fichiers",modified:"modifiés",missing:"Absent de cette révision",unavailable:"Aucun dossier fourni.",noNetwork:"Fournissez un historique natif et les engagements d’un point de contrôle obtenus indépendamment pour vérifier ici l’exécution et la reprise.",noRegistry:"Cet état certifié ne contient aucun registre d’évolution.",noTransitions:"Aucune transition certifiée à ce point de contrôle.",protocol:"Protocole",profile:"Profil de lancement",validators:"Validateurs / quorum",suites:"Familles de signatures actives",execution:"Profil Compute",inactive:"Inactif",root:"Engagement d’état",chain:"Engagement de chaîne",tip:"Tête certifiée",id:"Identité",revision:"Révision source",observationID:"Reçu d’observation",previous:"Précédente",current:"Actuelle",measured:"Mesuré le",production:"Pouvoir d’activation financière",review:"Examen",candidate:"Candidat",parent:"Cycle parent",scope:"Portée",yes:"Oui",no:"Non",decision:"Décision enregistrée",metricCheck:"Affectations résolues / examinées",researchScope:"Dossier de recherche historique",sourceCount:"Sources observées",events:"Nouvel événement cryptographique confirmé",blocks:"Blocs historiques vérifiés",restart:"Résultat de la reprise",archive:"Empreinte de l’archive",method:"Méthode",correct:"Correct",wrong:"Incorrect",abstained:"Abstentions",elapsed:"Durée (ms)",trial:"Essai historique 1 · durée réelle enregistrée",verify:"Vérifier et examiner",verified:"Octets sources vérifiés",unchanged:"La révision mesurée correspond à la copie de travail.",stale:"La révision de la copie de travail a changé. Mesurez de nouveau.",stage:"Étape de construction",report:"Dossier",construction:"Construction du candidat",frontierRecord:"Veille sur la frontière",comparisonRecord:"Comparaison des acquisitions",deps:"Dépendances",sourcePin:"Source",spec:"Spécification",implementationPin:"Implémentation",evidencePin:"Preuves",replayed:"Certificats natifs rejoués",count:"Certificats",verifyTime:"Vérifié le",busy:"Vérification…",loadFail:"Ouvrez le lien privé affiché par l’opérateur local et vérifiez les preuves configurées.",inter:"Le vérificateur natif rejoue les certificats depuis la genèse et vérifie la racine d’état obtenue indépendamment.",boundary:"Un changement source identifie des travaux d’implémentation. Son effet opérationnel exige des preuves de qualification correspondantes.",transition:"Transition",references:"Références sources"};
Object.assign(en,{
  campaign:"Selected-original verification",enrolled:"The reviewed verifier matches the descriptor in this certified registry.",
  proposed:"A measured verifier candidate is available for review.",baseline:"Baseline",release:"Release digest", claims:"Distinct claims",
  ordinaryReuse:"Conventional selector calls, fresh / cached",training:"Training archive",successor:"Successor archive",
  whole_then_select:"Whole archive then select", direct:"Conventional selector",retained:"Retained checker", observations:"Samples",bytes:"Archive bytes read",trialNumber:"Trial",
  costs:"Both selectors process the same requested originals. Whole-archive verification also detects damage to unrelated originals. Setup, independent custody and operating costs require separate evidence.",
  reviewCampaign:"Recheck candidate and measurements",rechecked:"Candidate evidence rechecked",noYesterday:"There is no observation from yesterday in this comparison."});
Object.assign(fr,{
  campaign:"Vérification d’originaux sélectionnés",enrolled:"Le vérificateur examiné correspond au descripteur inscrit dans ce registre certifié.",
  proposed:"Un vérificateur candidat mesuré est disponible pour examen.",baseline:"Référence",release:"Empreinte de la version", claims:"Assertions distinctes",
  ordinaryReuse:"Appels du sélecteur classique, initial / en cache",training:"Archive d’entraînement",successor:"Archive de la mission suivante",
  whole_then_select:"Archive complète puis sélection",direct:"Sélecteur classique",retained:"Vérificateur conservé",observations:"Mesures",bytes:"Octets d’archive lus",trialNumber:"Essai",
  costs:"Les deux sélecteurs traitent les mêmes originaux demandés. La vérification complète détecte également les dommages aux autres originaux. La préparation, la garde indépendante et les coûts d’exploitation exigent des preuves distinctes.",
  reviewCampaign:"Revérifier le candidat et les mesures",rechecked:"Preuves du candidat revérifiées",noYesterday:"Cette comparaison ne contient aucune observation d’hier."});
Object.assign(en,{previewGate:"Preview governance review",constitutionPin:"Constitution commitment",domain:"Change domain",verificationDomain:"Verification",enrolledState:"Enrolled", "predecessor-matches":"Current descriptor matches the baseline", "predecessor-mismatch":"Current descriptor differs from the baseline and candidate", "eligible-for-independent-review":"Eligible for independent review"});
Object.assign(fr,{previewGate:"Prévisualiser l’examen de gouvernance",constitutionPin:"Engagement constitutionnel",domain:"Domaine de modification",verificationDomain:"Vérification",enrolledState:"Inscrit", "predecessor-matches":"Le descripteur courant correspond à la référence", "predecessor-mismatch":"Le descripteur courant diffère de la référence et du candidat", "eligible-for-independent-review":"Admissible à un examen indépendant"});
Object.assign(en,{oldAuthority:"Predecessor approval quorum",reviewThreshold:"Reviewer signature families required",reviewPolicy:"Enrolled reviewer policy",governor:"Governors",validator:"Validators"});
Object.assign(fr,{oldAuthority:"Quorum d’approbation du prédécesseur",reviewThreshold:"Familles de signatures requises pour l’examen",reviewPolicy:"Politique d’examen inscrite",governor:"Gouverneurs",validator:"Validateurs"});
Object.assign(en,{yesterdayMeasurement:"Compared with yesterday’s final local UTC measurement from"});
Object.assign(fr,{yesterdayMeasurement:"Comparaison avec la dernière mesure locale d’hier en UTC, datée du"});
Object.assign(en,{guideLink:"Open native developer guides",nativeGuides:"Native developer guides",computeGuide:"Native Compute guide",walletGuide:"Wallet SDK reference (English)",walletFrench:"Wallet guide (French)"});
Object.assign(fr,{guideLink:"Consulter les guides de développement natif",nativeGuides:"Guides de développement natif",computeGuide:"Guide du Compute natif",walletGuide:"Référence SDK du portefeuille (anglais)",walletFrench:"Guide du portefeuille (français)"});
Object.assign(en,{publisher:"Repository",declarationsAdded:"Declaration names added",declarationsRemoved:"Declaration names removed",fileChanged:"File bytes changed",observationPin:"Observation SHA-256",observed:"Observed",publicPath:"Source path",revisions:"Commit pair",sourceHashes:"Source SHA-256 pair"});
Object.assign(fr,{upstreamRecord:"Observation amont vérifiée",publisher:"Dépôt",declarationsAdded:"Noms de déclaration ajoutés",declarationsRemoved:"Noms de déclaration supprimés",fileChanged:"Octets du fichier modifiés",observationPin:"Empreinte SHA-256 de l’observation",observed:"Date d’observation",publicPath:"Fichier source",revisions:"Paire de révisions",sourceHashes:"Empreintes SHA-256 des sources"});
let lang=localStorage.getItem("evolution-language")==="fr"?"fr":"en";
const t=k=>(lang==="fr"?fr:en)[k]||k;
const text=(id,s)=>{$(id).textContent=s;};
const el=(tag,s,cls)=>{const node=document.createElement(tag);if(s!==undefined)node.textContent=s;if(cls)node.className=cls;return node;};
const replace=(id,...nodes)=>$(id).replaceChildren(...nodes);
const date=s=>new Date(s).toLocaleString(lang==="fr"?"fr-CA":"en-CA",{timeZoneName:"short"});
const human=s=>typeof s==="boolean"?t(s?"yes":"no"):s===null||s===undefined?"—":typeof s==="object"?JSON.stringify(s):String(s);
function facts(rows){const dl=el("dl",undefined,"facts");for(const [k,v] of rows){const div=el("div");div.append(el("dt",t(k)),el("dd",human(v)));dl.append(div);}return dl;}
function muted(s){return el("p",s,"muted");}
function table(headers,rows){const wrap=el("div",undefined,"table-wrap"),grid=el("table"),head=el("thead"),titles=el("tr");for(const key of headers){const th=el("th",t(key));th.scope="col";titles.append(th);}head.append(titles);grid.append(head);const body=el("tbody");for(const row of rows){const tr=el("tr");for(const val of row)tr.append(el("td",human(val)));body.append(tr);}grid.append(body);wrap.append(grid);return wrap;}
function details(label,note,content){const d=el("details"),sum=el("summary");sum.append(el("strong",label));if(note)sum.append(el("small",note));d.append(sum,content);return d;}
let state;
let token=sessionStorage.getItem("evolution-session");
const hash=location.hash.slice(1);
if(/^[A-Za-z0-9_-]{43}$/.test(hash)){token=hash;sessionStorage.setItem("evolution-session",token);history.replaceState(null,"",location.pathname);}
async function request(payload){
  const options={cache:"no-store",headers:{Authorization:"Bearer "+token}};
  if(payload){options.method="POST";options.headers["Content-Type"]="application/json";options.body=JSON.stringify(payload);}
  const res=await fetch("/api/evolution",options);
  if(!res.ok)throw Error(t("loadFail")); return res.json();
}
function failure(error){$("error").hidden=false;text("error",error.message||t("loadFail"));}
function dialog(title,content){text("detail-title",title);replace("detail-content",content);$("detail").showModal();}
function button(label,callback){const b=el("button",label);b.type="button";b.addEventListener("click",async()=>{b.disabled=true;try{await callback();}catch(e){failure(e);}finally{b.disabled=false;}});return b;}
function render(){
  document.documentElement.lang=lang;
  for(const node of document.querySelectorAll("[data-i]"))node.textContent=t(node.dataset.i);
  text("language",lang==="fr"?"EN":"FR");
  if(!state)return;
  const {current,previous,components,network}=state;
  const baseline=state.baseline;
  text("comparison",baseline?(state.daily_comparison?t("yesterdayMeasurement"):t("noYesterday")+" "+t("compared"))+" "+date(baseline.measured_at)+". "+t("boundary"):t("noBaseline"));
  text("metric-source",current.revision.slice(0,10)); $("metric-source").title=current.revision;
  text("metric-components",components.filter(g=>g.members.some(m=>m.blob)).length);
  text("metric-changed",previous?components.filter(g=>g.changed?.length).length:"—");
  text("metric-height",network?network.pins.height:"—");
  replace("component-list",...components.map(g=>details(t(g.id==="recovery"?"recoveryComponent":g.id),g.changed?.length?g.changed.length+" "+t("modified"):g.members.filter(m=>m.blob).length+" "+t("files"),facts([["imports",g.imports.map(k=>t(k==="recovery"?"recoveryComponent":k)).join(", ")||"—"],...g.members.map(m=>[m.path,m.blob||t("missing")])]))));
  const upstream=state.upstream;
  $("upstream-panel").hidden=!upstream;
  if(upstream){
    const changes=upstream.projection;
    replace("upstream-content",facts([["publisher",upstream.repository],["publicPath",upstream.path],
      ["observed",date(upstream.observed_utc)],["fileChanged",changes.source_changed],["revisions",upstream.commits.join(" → ")],
      ["declarationsAdded",changes.added.join(", ")||"—"],["declarationsRemoved",changes.removed.join(", ")||"—"],
      ["sourceHashes",upstream.source_digests.join(" → ")],["observationPin",upstream.receipt]]));
  }
  const campaign=state.campaign;
  $("campaign-panel").hidden=!campaign;
  $("capability").hidden=!campaign;
  if(campaign){
    const selected=network?.active?.verification;
    const enrolled=selected && ["implementation","source","dependencies","specification","evidence"].every(key=>key in selected && selected[key]===campaign.candidate[key])
      && (!("role" in selected) || selected.role===campaign.candidate.role);
    text("capability",t(enrolled?"enrolled":"proposed"));
    const report=el("div");
    report.append(facts([["baseline",campaign.baseline.implementation],["candidate",campaign.candidate.implementation],
      ["release",campaign.release],["review",campaign.review]]),muted(t("costs")));
    for(const [name,cohort] of Object.entries(campaign.cohorts)){
      const rows=[];
      for(const [i,trial] of cohort.trials.entries()){
        for(const arm of ["whole_then_select","direct","retained"]){
          const r=trial[arm];
          rows.push([i+1,t(arm),r.observations,r.archive_bytes_read.toLocaleString(lang),
            (r.wall_ns_total/1000000).toLocaleString(lang,{maximumFractionDigits:3})]);
        }
      }
      report.append(el("h3",t(name)),facts([["claims",cohort.claims],["ordinaryReuse",cohort.ordinary_selector_calls.join(" / ")]]),
        table(["trialNumber","method","observations","bytes","elapsed"],rows));
    }
    report.append(button(t("reviewCampaign"),async()=>{
      const result=await request({action:"verify-campaign",observation:current.receipt});
      dialog(t("rechecked"),facts([["release",result.release],["review",result.review],["verifyTime",date(result.checked_at)],["production",result.authority]]));
    }));
    if(network?.constitution)report.append(button(t("previewGate"),async()=>{
      const result=await request({action:"preview-campaign",observation:current.receipt});
      dialog(t("previewGate"),facts([["decision",t(result.comparison)],["review",t(result.governance.outcome)],
        ["constitutionPin",result.governance.constitution],["domain",t("verificationDomain")],["oldAuthority",t(result.gate.authority)+" · "+result.gate.quorum+" / "+result.gate.seats],
        ["reviewThreshold",result.gate.reviewer_threshold+" · "+result.gate.reviewer_suites.join(", ")],["reviewPolicy",result.gate.reviewer_policy],["root",result.network.root],["production",result.activation_authority]]));
    }));
    replace("campaign-content",report);
  }
  const guides=state.guides||{};
  const guideRows=[["sovereign_compute/NATIVE-GUIDE.md","computeGuide"],["docs/SOVEREIGN-WALLET-SDK.md","walletGuide"],["docs/WALLET-FR.md","walletFrench"]];
  $("guide-link").hidden=$("native-guides").hidden=Object.keys(guides).length===0;
  replace("guide-content",...guideRows.filter(([path])=>guides[path]).map(([path,key])=>{
    const guide=guides[path];
    let body=guide.text;
    if(lang==="fr" && key==="computeGuide" && body.includes("## Français"))body=body.slice(body.indexOf("## Français"));
    return details(t(key),path,el("pre",body));
  }));
  const registry=network?.active;
  replace("runtime-content",network?facts([["protocol",network.protocol],["profile",network.profile],["validators",network.validators+" / "+network.quorum],["suites",network.active_algorithms.join(", ")],["execution",network.compute?.profile||t("inactive")],["root",network.pins.root]]):muted(t("noNetwork")));
  replace("registry-content",...(registry ? [muted(state.network_delta
    ? (state.network_delta.components.length ? t("registryDelta")+" · "+state.network_delta.components.join(", ") : t("noNewRegistry"))
    : t("noBaseRegistry"))] : []),...(registry?Object.entries(registry).map(([id,row])=>details(id,"",facts([["implementationPin",row.implementation],["sourcePin",row.source],["spec",row.specification],["deps",row.dependencies],["evidencePin",row.evidence]]))):[muted(t(network?"noRegistry":"noNetwork"))]));
  const by=Object.fromEntries(state.evidence.map(v=>[v.id,v]));
  const review=by.construction?.preview, frontier=by.frontier?.preview, comparison=by.comparison?.preview;
  replace("candidate-content",review?facts([["scope",review.scope],["stage",review.stage],["decision",review.decision],["metricCheck",review.metrics.resolved+" / "+review.metrics.assignments],["production",review.authority],["candidate",review.candidate],["parent",review.parent],["review",review.review]]):muted(t("unavailable")));
  replace("frontier-content",frontier?facts([["sourceCount",frontier.sources.join(", ")],["events",frontier.fresh_event],["blocks",frontier.checked_blocks],["restart",frontier.restart],["archive",frontier.archive]]):muted(t("unavailable")));
  replace("comparison-content",...(comparison?[muted(t("trial")),table(["method","correct","wrong","abstained","elapsed"],Object.entries(comparison.results).map(([name,r])=>[name,r.correct,r.wrong,r.abstained,(r.elapsed_ns/1000000).toLocaleString(lang,{maximumFractionDigits:2})]))]:[muted(t("unavailable"))]));
  replace("history-content",...[[current,"current"],[previous,"previous"],[baseline?.receipt!==previous?.receipt?baseline:null,"baseline"]].filter(([r])=>r).map(([r,k])=>details(t(k),r.revision.slice(0,10),facts([["revision",r.revision],["measured",date(r.measured_at)],["observationID",r.receipt]]))),muted(t(current.revision===state.head?"unchanged":"stale")));
  replace("recovery-content",...(network?[muted(t("inter")),facts([["count",network.recovery.round_seals],["chain",network.pins.chain_id],["tip",network.pins.tip]])]:[muted(t("noNetwork"))]));
  $("replay").disabled=!network;
  replace("transition-content",...(network?.transitions?.length?network.transitions.map((row,i)=>details(t("transition")+" "+(i+1),"",el("pre",JSON.stringify(row,null,2)))):[muted(t(!network?"noNetwork":!registry?"noRegistry":"noTransitions"))]));
  replace("evidence-content",...state.evidence.map(v=>{
    const item=el("article",undefined,"entry");item.append(el("strong",t({frontier:"frontierRecord",comparison:"comparisonRecord"}[v.id]||v.id)),facts([["sourcePin",v.path],["SHA-256",v.sha256]]));
    item.append(button(t("verify"),async()=>{const result=await request({action:"verify",evidence:v.id,observation:current.receipt});const box=el("div");box.append(facts([["sourcePin",result.path],["revision",result.revision],["SHA-256",result.sha256],["verifyTime",date(result.checked_at)]]),el("pre",JSON.stringify(result.preview,null,2)));dialog(t("verified"),box);}));return item;
  }));
  $("observe").disabled=false;
}
$("language").onclick=()=>{lang=lang==="fr"?"en":"fr";localStorage.setItem("evolution-language",lang);render();};
$("observe").onclick=async()=>{$("observe").disabled=true;text("notice",t("busy"));try{state=await request({action:"observe"});$("error").hidden=true;render();text("notice",date(state.current.measured_at));}catch(e){failure(e);text("notice","");}finally{$("observe").disabled=false;}};
$("replay").onclick=async()=>{$("replay").disabled=true;text("notice",t("busy"));try{const r=await request({action:"replay",observation:state.current.receipt});dialog(t("replayed"),facts([["verifyTime",date(r.checked_at)],["count",r.round_seals],["root",r.pins.root]]));}catch(e){failure(e);}finally{$("replay").disabled=false;text("notice","");}};
$("close").onclick=()=>$("detail").close();
for(const b of document.querySelectorAll("[data-tab]"))b.onclick=()=>{for(const x of document.querySelectorAll("[data-tab]")){if(b===x)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current");}for(const view of document.querySelectorAll(".view"))view.hidden=view.id!==b.dataset.tab;};
render();
request().then(result=>{state=result;render();}).catch(failure);
