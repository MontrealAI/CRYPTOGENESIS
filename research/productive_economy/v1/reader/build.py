"""Offline bilingual evidence reader. Add --hosted for adjacent PDF/ZIP links."""
from pathlib import Path
from hashlib import sha256
import json,sys,math,argparse
root=Path(__file__).resolve().parent.parent
arg=argparse.ArgumentParser(description=__doc__)
arg.add_argument('--hosted',action='store_true')
arg.add_argument('--french',action='store_true',help='Start in Québec French')
arg.add_argument('--output',type=Path,default=root/'reader/Productive-Economy.html')
arg.add_argument('--run',type=Path,default=root/'run')
arg.add_argument('--archive-only',action='store_true',help='Preview from actual local archives without native claims')
a=arg.parse_args()
def load(name):return json.loads((root/name).read_bytes())
def digest(file):return sha256(file.read_bytes()).hexdigest()
ec=lambda f:load('economics/'+f+'.json')
data=dict(controls=load('controls.json'),hosted=a.hosted,hist=load('historical-check.json'),terms=load('terms.json'),
          studies=dict(primary=ec('summary'),**ec('sensitivity')['cases']),scale=ec('scaling')['cases'],checks=ec('checks'),
          grid=ec('deviations')['cash_grid'],events=[],orders=[],adverse=[],sales=[],pin=None)
if a.archive_only:
    sys.path.insert(0,str(root))
    import review,repair_review
    for key in ['H05','H10','H15']:
        tests=[review.review(key,a.run/key/'records.tar.xz'),repair_review.review(key,a.run/key/'repair.xor')]
        data['orders'].append(dict(tests=tests))
else:
    res=json.loads((a.run/'results.json').read_bytes())
    data.update(events=res['events'],sales=[x['purchase'] for x in res['capital']],
                adverse=[dict(at=x['at'],test=x['test'],error=x['error']) for x in res['adverse']],
                pin=json.loads((a.run/'pin.json').read_bytes()),result_hash=digest(a.run/'results.json'))
    assert data['pin']==res['pin']
    if (root/'reconciled.json').exists():
        check=load('reconciled.json')
        assert check['pin']==res['pin'] and check['status']=='PASS'
        data['audit']={k:check[k] for k in ('allocations','totals','outstanding','supply')}
    assert len(data['adverse'])==24 and len(res['orders'])==3 and len(data['sales'])==2
    for o in res['orders']:
        order={k:o[k] for k in ['tests','funding','payment','job','production']}
        order['terms']={k:o['agreement'][k] for k in ('worker','sponsor','amount','reviewer','milestone')}
        assert order['funding'] in data['events'] and order['payment'] in data['events']
        assert order['terms']['milestone']==o['tests'][0]['batch']
        data['orders'].append(order)
assert all(t['status']=='PASS' for o in data['orders'] for t in o['tests'])
assert sum(o['tests'][0]['bytes'] for o in data['orders'])==1922268
assert sum(o['tests'][1]['two_loss_refused'] for o in data['orders'])==580
assert sum(o['tests'][1]['recovered'] for o in data['orders'])==31
html=r'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<title>ALPHA × SOVEREIGN Ω</title>
<style>
:root{--ink:#102d3e;--night:#0a1c2c;--gold:#ebd49c;--mint:#77e3cf;--teal:#086e6a;--paper:#f9f8f3;--rust:#a73c29;--grid:#ccd7d7;--sub:#486575}
*{box-sizing:border-box}body{margin:0;background:var(--paper);font:17px/1.55 "Avenir Next",Arial,sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}a{color:inherit;text-underline-offset:4px}button,a,input,select{touch-action:manipulation}button,select,input{font:inherit;color:inherit;padding:.54em .91em;border:1px solid var(--grid);background:transparent;border-radius:5px;max-width:100%}button,select{cursor:pointer}button:hover,a:hover{opacity:.82}button[aria-pressed=true],.primary{background:var(--ink);color:white;border-color:var(--ink)}:focus-visible{outline:3px solid #df8620;outline-offset:4px}option{background:white;color:var(--ink)}
main,header,section,footer{display:block}section{scroll-margin-top:75px}.wrap{width:min(1160px,90%);margin:auto}.night,header,footer{color:#fcfbf7;background:var(--night);--grid:#375265;--sub:#b4c8d2;--teal:var(--mint)}
header{position:sticky;top:0;z-index:3;border-bottom:1px solid var(--grid)}.row,nav,.buttons{display:flex;align-items:center;gap:14px;flex-wrap:wrap}nav{min-height:66px;justify-content:space-between;line-height:1.25;font-size:14px}.logo{font:24px Georgia,serif;color:var(--gold);text-decoration:none}.logo span{font:600 11px Arial;letter-spacing:2px;vertical-align:middle;margin-left:14px;color:white}nav .row{gap:23px}nav .row a{text-decoration:none;color:#d9e9ed}.buttons{gap:6px;font-size:.88rem}.night button[aria-pressed=true],header button[aria-pressed=true],.night .primary{color:var(--night);background:var(--mint);border-color:var(--mint)}nav button{font:600 12px Arial}
.hero{background:radial-gradient(ellipse at 78% 50%,#103746 0%,#0a1c2c 53%)}.grid,.hero .wrap{display:grid;grid-template-columns:1.04fr 1fr;gap:6%;align-items:start}.hero .wrap{align-items:center;gap:1%;padding:36px 0 46px}.hero svg{display:block;width:100%;margin:auto}h1,h2,h3,.value{font-family:Georgia,"Times New Roman",serif;font-weight:400;line-height:1.04;letter-spacing:-.038em;margin:0}h1{font-size:clamp(50px,6vw,88px);margin:28px 0 22px}h1 i{color:var(--gold)}h2{font-size:clamp(40px,4vw,64px);margin:15px 0 23px}h3{font-size:30px;letter-spacing:-.02em;margin:15px 0}p{max-width:70ch;margin:12px 0 22px}.dek{color:#c6d9e2;max-width:48ch;font-size:1.13rem}.small,.note{font-size:15px;color:var(--sub)}.micro,.num,code{font:12px/1.55 "SFMono-Regular",Consolas,monospace}.micro{color:var(--teal);letter-spacing:.13em;text-transform:uppercase;font-weight:bold}.num{font-size:14px}code{display:block;overflow-wrap:anywhere;user-select:all;color:var(--teal);padding:7px 0}.hero a,.cta{display:inline-block;padding:13px 21px;text-decoration:none;border-radius:5px;font-weight:600;font-size:15px}.hero a+a{border:1px solid var(--grid);color:#f4f1e7}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-block:1px solid var(--grid)}.stat{padding:23px 12px 26px 0;font-size:14px;color:var(--sub)}.value{display:block;color:var(--teal);font-size:clamp(28px,3.4vw,50px);margin-bottom:.25em}.chapter{padding:75px 0}.chapter+.chapter{border-top:1px solid var(--grid)}.soft{background:#eaf1eb}.card{background:white;border:1px solid var(--grid);padding:26px;border-radius:10px;min-width:0}.night .card{background:#102d3e}.grid>*{min-width:0}.chapter .grid{margin:23px 0}.rule,details{border-top:1px solid var(--grid);padding:13px 0}.between{justify-content:space-between}summary{cursor:pointer;overflow-wrap:anywhere}details[open] summary{color:var(--teal)}.accent{color:var(--teal)}.summary{border-left:3px solid var(--teal);padding:5px 0 5px 18px;margin:25px 0}.rail{height:9px;position:relative;background:#dfe8e4;margin:6px 0 16px;border-radius:2px;overflow:hidden}.rail span{display:block;height:100%;background:var(--teal)}.rail span.bad{background:var(--rust)}.rail.split:after{position:absolute;content:"";left:50%;height:100%;top:0;background:#9baeb1}.chart{padding-top:15px}.positive{color:var(--teal)}.negative{color:var(--rust)}.trace{border-left:1px solid #477487;padding-left:20px;margin:20px 0}.trace details{position:relative}.trace details:before{position:absolute;left:-26px;top:22px;content:"";width:9px;height:9px;border:1px solid var(--mint);background:var(--ink);border-radius:50%}.trace details[open]:before{background:var(--mint)}.record{padding:8px 0}.record b{color:var(--gold)}.record .num{overflow-wrap:anywhere}.list{max-height:390px;overflow:auto;padding:8px 10px 8px 0}input[type=search]{width:100%;margin:5px 0;color:inherit}input::placeholder{color:#abc1cf}.table{overflow:auto}table{width:100%;border-collapse:collapse}td,th{text-align:right;font-size:15px;border-bottom:1px solid var(--grid);padding:10px 8px;white-space:nowrap}td:first-child,th:first-child{text-align:left}.footer{padding:55px 0}footer a{color:var(--gold)}.spacer{margin-top:40px}.compact .stat{padding:18px 0;font-size:13px}.compact .value{font-size:29px}.compact{grid-template-columns:repeat(3,1fr)}.pill{border:1px solid var(--grid);border-radius:40px;padding:5px 12px;display:inline-block}
@media(max-width:950px){.grid,.hero .wrap{grid-template-columns:1fr;gap:25px}.hero .wrap{padding-top:60px}.hero svg{max-width:450px}nav .row{display:none}.chapter{padding:48px 0}.metrics{grid-template-columns:repeat(2,1fr)}.compact{grid-template-columns:repeat(3,1fr)}.stat{border-bottom:1px solid var(--grid)}.card{padding:20px}.logo span{font-size:10px;letter-spacing:1px}.chapter .grid{margin-bottom:12px}}
@media(max-width:480px){.logo span{display:none}.compact .value{font-size:21px}.compact .stat{font-size:12px}.num{font-size:12px}body{font-size:16px}.hero a{padding:11px 14px}.buttons button{padding:9px}.row{gap:9px}h1{font-size:48px}.stat{font-size:13px}.card{padding:16px}.compact{gap:6px}.buttons{gap:5px}}
@media print{header,button,input,select,.buttons{display:none}*{print-color-adjust:exact}.chapter,.footer{padding:24px 0}.hero svg{max-width:280px}.card,.chart,.metrics{break-inside:avoid}.list{max-height:none}.grid,.hero .wrap{display:block}}
.skip{position:fixed;top:.5rem;left:1rem;z-index:8;padding:10px 18px;border-radius:8px;color:var(--ink);background:var(--gold);transform:translateY(-165%)}.skip:focus{transform:none}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation:none!important;transition:none!important}}
</style>
<body><a class="skip" href="#main" id="skip">Skip to content</a><header id="nav"></header><main id="main" tabindex="-1"></main><footer id="foot"></footer>
<noscript>Enable JavaScript for the embedded research reader. Activez JavaScript pour explorer les résultats hors ligne.</noscript>
<script>
"use strict";
const d=@@DATA@@, by=x=>document.getElementById(x), o=d.orders, live=d.pin!==null;
let fr=location.hash.startsWith('#fr'), ix=0, scenario='primary', focus='ordinary', scale=0;
const t=(a,b)=>fr?b:a, fmt=(v,n=0)=>Number(v).toLocaleString(t('en-US','fr-CA'),{maximumFractionDigits:n,minimumFractionDigits:n}).replace('-','−'),
esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;'),
sum=(i,k)=>o.reduce((a,b)=>a+b.tests[i][k],0), stat=(v,s)=>`<div class=stat><span class=value>${v}</span>${s}</div>`,
select=(items,cur,fn)=>`<div class=buttons>${items.map(([v,s])=>`<button aria-pressed="${cur===v}" data-id="${v}" class="${fn}">${s}</button>`).join('')}</div>`,
wire=(fn,cb)=>document.querySelectorAll('.'+fn).forEach(n=>n.onclick=()=>{cb(n.dataset.id);document.querySelector('.'+fn+'[aria-pressed=true]')?.focus({preventScroll:true})}),
line=(label,value)=>`<div class="row between"><span>${label}</span><span class=num>${value}</span></div>`,
hash=(title,h)=>`<details><summary>${title}</summary><code>${esc(h)}</code></details>`,
bar=(label,n,max)=>`${line(label,fmt(n))}<div class=rail><span style="width:${n/max*100}%"></span></div>`;
function art(){
 let paths='',dots='',glyphs='';
 for(let i=0;i<98;i++){
  const q=i/97;
  paths+=`<ellipse cx="265" cy="265" rx="${174+30*Math.sin(q*6.28)}" ry="${89+36*q}" transform="rotate(${q*240} 265 265)" stroke="${q<.6?'#77e3cf':'#ebd49c'}" stroke-opacity=".39" stroke-width=".64" fill="none"/>`;
 }
 for(let i=0;i<31;i++){
   let a=2*Math.PI*i/31-Math.PI/2;
   dots+=`<circle cx="${265+220*Math.cos(a)}" cy="${265+220*Math.sin(a)}" r="${[0,11,21].includes(i)?5:2.3}" fill="${i<11?'#ebd49c':i<21?'#77e3cf':'#cfe3fa'}"/>`
 }
 for(let i=0;i<160;i++){
   let x=i*233%510+10,y=i*i*42%510+10;
   if(Math.hypot(x-265,y-265)>226)glyphs+=`<circle cx="${x}" cy="${y}" r=".9" fill="#d0e2da" opacity=".52"/>`
 }
 return `<svg viewBox="0 0 530 530" role="img" aria-label="${t('31 historic records in three ranges','31 enregistrements historiques en trois lots')}">${glyphs}<circle cx="265" cy="265" r="220" stroke="#476270" fill="none"/>${paths}${dots}<g text-anchor="middle" fill="#f7f7ef"><text x="265" y="278" font-family="Georgia,serif" font-size="59">31</text><text x="265" y="302" font-family="monospace" letter-spacing="2" font-size="11">${t('RECORDS','FICHIERS')}</text><g font-family="monospace" font-size="14"><text x="265" y="25" fill="#ebd49c">H05 · 11</text><text x="469" y="424" fill="#77e3cf">H10 · 10</text><text x="45" y="389" fill="#cfe3fa">H15 · 10</text></g></g></svg>`
}
function render(){
 document.documentElement.lang=t('en','fr-CA');
 document.title=t('The first productive economy','La première économie productive')+' · α × Ω';
 const labels=[t('Delivery','Livraison'),t('Receipts','Reçus'),t('Economics','Économie'),t('Scale','Échelle')], ids=['work','trace','choice','scale'];
 by('skip').textContent=t('Skip to content','Aller au contenu');
 by('nav').innerHTML=`<nav class=wrap><a class=logo href="#top">α × Ω<span>ALPHA GENESIS · SOVEREIGN</span></a><div class=row>${ids.map((n,j)=>`<a href="#${n}">${labels[j]}</a>`).join('')}</div>${select([['en','EN'],['fr','FR']],t('en','fr'),'lang')}</nav>`;
 wire('lang',id=>{fr=id==='fr';try{history.replaceState(null,'','#'+id)}catch(e){location.hash=id}render()});
 let saved=sum(0,'gzip_bytes')-sum(0,'bytes');
 by('main').innerHTML=`
 <section id="top" class="night hero"><div class=wrap><div>
 <div class=micro>${t('Research edition   /   31 DEC 2026','Édition de recherche   /   31 DÉC. 2026')}</div>
 <h1>${t('The first<br><i>productive</i><br>economy','La première<br>économie<br><i>productive</i>')}</h1>
 <p class=dek>${t('Can one piece of useful software earn enough to fund its next job? Follow an offline recovery tool from its first archive to the economics of reuse.','Un logiciel utile peut-il financer le prochain mandat grâce à ses propres revenus? Suivez un outil de récupération hors ligne, de la première archive au bilan de sa réutilisation.')}</p>
 <div class=row><a class=primary href="#work">${t('Explore the work','Explorer les travaux')} ↓</a><a href="#choice">${t('Compare returns','Comparer les résultats')} ↘</a></div></div>${art()}</div></section>
 <div class="wrap metrics">${stat(fmt(d.hist.signatures_verified),t('Historic signatures verified','Signatures historiques vérifiées'))}${stat('31 / 31',t('Single erasures restored','Pertes simples réparées'))}${stat(live?fmt(o.reduce((n,x)=>n+x.terms.amount,0)):'—',t('TEST settled on three jobs','TEST réglés pour trois mandats'))}${stat(t('C$0','0 $ CA'),t('External receipts evidenced','Encaissements externes attestés'))}</div>
 <section class="chapter wrap" id=work><div class=micro>01 &nbsp; / &nbsp; ${t('Useful outcome · historic TEST-Y','Résultat utile · historique TEST-Y')}</div>
 <h2>${t('Recover a lost record.','Retrouver un fichier perdu.')}</h2>
 <div class=grid><div>
 <p>${t('A participant on a metered connection can restore each five-block range without downloading earlier records again. Recovery requires the authenticated inventory, the other files in that range and one optional repair file.','Une personne dont le forfait de données est limité peut restaurer chaque tranche de cinq blocs sans télécharger les précédentes. Il lui faut l’inventaire authentifié, les autres fichiers de la tranche et un fichier de réparation facultatif.')}</p>
 <p class=small>${t('Each range had to restore every byte and match or beat both standard formats. The three XZ archives total','Chaque tranche devait restituer tous les octets et occuper au plus autant d’espace que chacun des deux formats de référence. Les trois archives XZ totalisent')} <b>${fmt(sum(0,'bytes'))}</b> ${t('bytes versus','octets contre')} ${fmt(sum(0,'gzip_bytes'))} ${t('for gzip. A saving of','pour gzip. L’économie de')} ${fmt(saved)} ${t('bytes is modest. Repair adds','octets est modeste. La réparation ajoute')} ${fmt(sum(1,'bytes'))} ${t('bytes.','octets.')}</p>
 <div class="metrics compact">${stat('31 / 31',t('Bit errors fixed','Altérations réparées'))}${stat('31 / 31',t('Truncations fixed','Troncations réparées'))}${stat('580',t('Two losses refused','Pertes doubles refusées'))}</div>
 <p class=small>${t('One damaged file per range is recoverable. Two defects in the same range require another trusted copy. The history ends at H15. No live network status is inferred.','Un seul fichier endommagé par tranche est récupérable. Deux défauts dans la même tranche exigent une autre copie fiable. L’historique s’arrête à H15. Il ne renseigne pas sur l’état actuel du réseau.')}</p>
 <p class="small summary">${t('Later tests favored Zstandard 19 in filename order at ','Lors des essais ultérieurs, Zstandard 19 a donné de meilleurs résultats en classant les fichiers par nom, avec ')}${fmt(d.controls.bytes_per_method.zstd19_name)} ${t('bytes. Downloading one missing file directly used fewer bytes in 28 of 31 cases. Choose the repair file when offline recovery matters.','octets. Le téléchargement direct du fichier manquant a nécessité moins de données dans 28 cas sur 31. Privilégiez le fichier de réparation si la récupération hors ligne est essentielle.')}</p>
 ${hash(t('Historical chain identifier','Identifiant de la chaîne historique'),d.hist.chain)}${hash(t('Historical H15 commitment','Empreinte historique H15'),d.hist.tip)}
 </div><div id=batch class=card></div></div></section>
 <section class="chapter night" id=trace><div class=wrap><div class=micro>02 &nbsp; / &nbsp; ${t('Native settlement · isolated research history','Règlement natif · historique de recherche isolé')}</div>
 <h2>${t('Follow the payment.','Suivre le paiement.')}</h2>
 <p class=dek>${t('The archive is historical. Payments belong to a separate, valueless TEST origin. The experimental accounts share one operator. Technical checks cannot establish an independent buyer or a sale.','Les archives sont historiques. Les paiements proviennent d’une chaîne TEST distincte, sans valeur monétaire. Un seul opérateur contrôle les comptes expérimentaux. Les vérifications techniques ne prouvent ni l’indépendance d’un acheteur ni une vente.')}</p>
 <div id=receipt></div><div id=journal></div>
 </div></section>
 <section class="chapter wrap" id=choice><div class=micro>03 &nbsp; / &nbsp; ${t('Conditional economics · 48 test paths','Économie conditionnelle · 48 trajectoires d’essai')}</div>
 <h2>${t('When does reuse pay?','Quand la réutilisation est-elle rentable?')}</h2>
 <p>${t('The original model favors declining the work. Compare policies under different assumptions about buyer value, the competitive ceiling and price. They move together. These sums compare cases in modeled units (MU) and cannot be spent.','Le modèle initial favorise le refus du mandat. Comparez les stratégies selon la valeur pour l’acheteur, le plafond concurrentiel et le prix. Les trois varient ensemble. Ces sommes en unités de modélisation (UM) permettent de comparer les cas. Elles ne sont pas disponibles pour engager des dépenses.')}</p>
 <div id=model></div>
 <div class=grid><div><h3>${t('A second bid matters.','L’intérêt d’une autre offre.')}</h3>
 <p>${t('With 510 available, the first group needs 514 including a contingency of 18. Another eligible group fits exactly. Across 3,773 budget tests, reconsideration funded 2,335 cases instead of 2,306.','Sur un budget de 510, le premier groupe exige 514, dont une provision de 18. Un autre groupe admissible respecte exactement le budget. Sur 3 773 essais, le réexamen des offres a permis de financer 2 335 cas au lieu de 2 306.')}</p>
 <p class=small>${t('Minimum price saved 2,203 MU against first affordable, but consumed 4,812 additional resource units.','Le prix minimal a permis d’économiser 2 203 UM par rapport à la première offre abordable, au prix de 4 812 unités de ressources supplémentaires.')}</p></div>
 <div><h3>${t('Where incentives fail.','Les limites des incitations.')}</h3>
 <p>${t('In the four-worker model,','Dans le modèle à quatre prestataires,')} ${fmt(d.checks.deviations)} ${t('deviations all lost at least one unit. If actual detection drops from 90% to 30% without repricing, fabrication can instead gain 28.8 MU.','écarts de conduite ont tous coûté au moins une unité. Si la détection réelle passe de 90 % à 30 % sans révision des prix, une fabrication de preuves peut rapporter 28,8 UM.')}</p>
 <p class=small>${t('In a separate review auction, critical pricing deterred all 192 unilateral deviations tested, yet 42 of 192 pairs could profit.','Dans une enchère distincte de services de vérification, le prix critique a éliminé les gains individuels dans les 192 cas étudiés. Pourtant, 42 des 192 paires pouvaient tirer profit de la collusion.')}</p></div></div>
 </section>
 <section id=scale class="chapter soft"><div class=wrap><div class=micro>04 &nbsp; / &nbsp; ${t('Scaling hypothesis · conditional US dollars','Hypothèse de croissance · dollars américains hypothétiques')}</div>
 <h2>${t('Which constraint binds?','Quelle contrainte limite la production?')}</h2>
 <p>${t('A separate hypothetical enterprise service faces annual limits on demand, rights, energy, equipment, review, settlement and cash. The dates below are assumptions for general intelligence and superintelligence. No archive price, observed transaction rate or TEST exchange rate enters this calculation.','Un service hypothétique aux entreprises est soumis à des limites annuelles de demande, de droits, d’énergie, d’équipement, de vérification, de règlement et de trésorerie. Les dates retenues pour l’intelligence générale et la superintelligence sont des hypothèses. Le calcul n’utilise ni prix des archives, ni débit observé, ni taux de change du TEST.')}</p><div id=horizon></div></div></section>`;
 by('foot').innerHTML=`<div class="wrap footer"><div class=micro>α × Ω &nbsp; / &nbsp; ${t('Research record','Dossier de recherche')}</div>
 <h3>${t('Verify before relying.','Vérifier avant de décider.')}</h3>
 <p>${t('The reader displays recorded results. To reconstruct signed state, use the source and replay tools. A commercial trial still needs a willing buyer, agreed terms, funding, an independent reviewer and verified costs. No real SOV was activated.','Cette interface affiche les résultats conservés. Le code source et les outils de relecture permettent de reconstituer l’état signé. Un essai commercial exige encore un acheteur volontaire, une entente, un financement, une vérification indépendante et des coûts attestés. Aucune activation réelle du SOV n’a eu lieu.')}</p>
 <div class=grid><div><div class=micro>${t('Founder decision','Décision du fondateur')}</div><p>${t('Test a single paid update only if a beneficiary needs disconnected recovery. Compare full delivery and support against ordinary tools and direct retrieval. Agree on acceptance, budget, independent review fees, refund terms and rights before starting.','N’envisager une mise à jour payante que si un bénéficiaire a besoin de récupérer ses données sans connexion. Comparer le coût total, soutien compris, à celui des outils courants et du téléchargement direct. Fixer les critères d’acceptation, le budget, les frais de vérification indépendante, les modalités de remboursement et les droits avant de commencer.')}</p></div>
 <div><div class=micro>${t('Autonomous participant','Agent autonome')}</div><p>${t('Check the scope, funded amount and original transaction before acting. After any lost confirmation, inspect the existing receipt before retrying. Stop if the proof fails, a dispute is pending or the mandate has expired. This reader cannot sign or transact.','Vérifier la portée du mandat, le montant financé et la transaction d’origine avant d’agir. En cas de perte de la confirmation, consulter le reçu existant avant toute nouvelle tentative. S’arrêter si la preuve échoue, si un litige demeure ouvert ou si le mandat a expiré. Cette interface ne permet ni de signer ni de transiger.')}</p></div></div>
 <div class=row><button class=primary id=export>${t('Save reader data','Enregistrer les données')} ↓ JSON</button>
 ${d.hosted?'<a href="Productive-Economy-EN.pdf">PDF · EN</a><a href="Productive-Economy-FR.pdf">PDF · FR</a><a href="Evidence.zip">'+t('Evidence','Preuves')+' · ZIP</a>':''}</div>
 <div class="row spacer"><a href="https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/tree/ab24289daddca98d96d9f4e6af48e7703733b3ae/research/productive_economy/v1">GitHub · ALPHA</a><a href="https://github.com/MontrealAI/CRYPTOGENESIS/tree/528836609cabb7c63e2b15cf630f0dbe5a77a37e/research/productive_economy/v1">GitHub · SOVEREIGN</a><a href="https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab">AGI-Alpha-Invention-Flywheel-Lab</a><a href="https://github.com/MontrealAI/CRYPTOGENESIS">CRYPTOGENESIS</a><a href="#top">${t('Top','Haut de page')} ↑</a></div></div>`;
 by('export').onclick=()=>{const u=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}));let a=document.createElement('a');a.href=u;a.download='Productive-Economy-data.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),3000)};
 batch();journal();model();horizon();
}
function record(x,label){
 return `<details class=record><summary><b>H${x.height}</b> &nbsp; ${esc(label||x.action)}</summary>
 <div class="num">${esc(x.actor)} · ${esc(x.action)} · ${t('Fee','Frais')} ${fmt(x.fee)} TEST</div><code>${esc(x.transaction)}</code></details>`
}
function batch(){
 const x=o[ix], [v,r]=x.tests, controls=fn=>select(o.map((j,k)=>[k,j.tests[0].batch]),ix,fn);
 by('batch').innerHTML=`<div class="row between"><span class=micro>${t('Archive range','Tranche')}</span>${controls('range')}</div>
 <h3>${t('Blocks','Blocs')} ${ix*5+1}–${ix*5+5}${ix?'':t(' + Genesis',' + Genèse')}</h3>
 <div class="small">${v.files} ${t('records · bytes transferred','fichiers · octets transférés')}</div>
 <div class=chart>${bar(t('Originals','Originaux'),v.raw_bytes,v.raw_bytes)}${bar('ZIP',v.zip_bytes,v.raw_bytes)}${bar('gzip',v.gzip_bytes,v.raw_bytes)}${bar('XZ',v.bytes,v.raw_bytes)}${bar(t('Zstd · later test','Zstd · essai ultérieur'),d.controls.batches[v.batch].methods.zstd19_name.bytes,v.raw_bytes)}${bar(t('Optional recovery','Récupération facultative'),r.bytes,v.raw_bytes)}</div>
 ${x.production?`<p class=small>${t('Measured production CPU','Temps processeur mesuré')} · ${fmt(x.production.cpu_ns/1e6,1)} ms</p>`:''}
 ${hash('SHA-256 · XZ',v.sha256)}${hash('SHA-256 · XOR',r.sha256)}
 <div class="row"><a class="accent small" href="Restore-H15.html${fr?'#fr':''}">${t('Repair one record','Réparer un fichier')}</a>
 <a class="accent small" href="#trace">${t('See this receipt','Voir le reçu correspondant')} ↓</a></div>`;
 wire('range',j=>{ix=+j;batch()});
 if(!live){by('receipt').innerHTML=t('Archive-only preview. No native receipts included.','Aperçu des archives. Aucun reçu natif inclus.');return}
 const sale=ix?d.sales[ix-1]:null, start=sale?sale.height:x.funding.height;
 const p=d.terms.price_TEST, allowance=Object.values(d.terms.cost_allowance_TEST).reduce((a,b)=>a+b,0);
 const allocation=sale&&d.audit?.allocations?.[sale.transaction];
 const captions={invoke:t('Use module','Utiliser le module'),economic_grant:t('Authorize one submission','Autoriser un seul dépôt'),economic_act:t('Submit by delegation','Déposer par délégation'),economic_revoke:t('Revoke delegation','Révoquer la délégation'),job_submit:t('Submit evidence','Déposer les preuves'),job_review:t('Review evidence','Vérifier les preuves'),job_accept:t('Accept delivery','Accepter la livraison'),job_settle:t('Settle once','Régler une seule fois')};
 const steps=d.events.filter(a=>a.height>=start&&a.height<=x.payment.height).map(a=>record(a,a.height===start&&sale?t('Purchase operating rights','Acheter un droit d’utilisation'):a.height===x.funding.height?t('Fund escrow','Approvisionner le compte séquestre'):captions[a.action])).join('');
 by('receipt').innerHTML=`<div class=grid><div><div class="row between"><span class=micro>${t('Order','Mandat')}</span>${controls('order')}</div>
 <h3>${fmt(x.terms.amount)} TEST</h3>
 <p>${ix?t('A paid, nonexclusive right to operate the recovery module funded this next order. Rights are limited to research height 90. No legal title changed hands.','Un droit d’utilisation non exclusif et payé sur le module de récupération a financé ce mandat. Le droit prend fin à la hauteur de recherche 90. Aucun titre de propriété juridique n’a été transféré.'):t('The sponsor reserved the initial job before production. The creator delivered the first archive and a reusable recovery module. The next two orders use separate licence receipts.','Le commanditaire a réservé les fonds avant la production. Le créateur a livré la première archive et un module de récupération réutilisable. Les deux mandats suivants reposent chacun sur un reçu de licence distinct.')}</p>
 ${line(t('Sponsor','Commanditaire'),x.terms.sponsor)}${line(t('Producer','Prestataire'),x.terms.worker)}${line(t('Reviewer','Vérificateur'),x.terms.reviewer)}
 ${sale?`<div class="rule spacer">${allocation?`<p class=small>${t('Immediately before the licence payment, the seller had ','Immédiatement avant le paiement de la licence, le vendeur disposait de ')}<b>${fmt(allocation.free_before)} TEST</b>${t(' in free funds. The next escrow required ',' de fonds libres. Le séquestre suivant exigeait ')}${fmt(allocation.principal)} TEST.</p>`:''}${line(t('Licence proceeds','Produit de la licence'),fmt(p.licence))}${line(t('Refund paid','Remboursement versé'),fmt(p.refund))}${line(t('Declared costs','Coûts déclarés'),fmt(allowance))}${line(t('Declared reserve','Réserve déclarée'),fmt(p.refund_reserve))}${line(t('Next escrow','Séquestre suivant'),fmt(x.terms.amount))}${allocation?line(t('Seller fees attributed','Frais imputés au vendeur'),fmt(allocation.seller_fee+allocation.reinvestment_fee+Object.values(allocation.expense_receipts).reduce((n,x)=>n+x,0)))+line(t('Residual before unknown costs','Solde avant coûts inconnus'),fmt(allocation.residual_before_unreported_costs)):''}<p class=small>${t('Amounts in TEST. Fees are separate. Declared holdbacks are not native escrow or verified real expenses.','Montants en TEST. Les frais sont distincts. Les retenues déclarées ne constituent ni un séquestre natif ni des dépenses réelles vérifiées.')}</p></div>`:''}
 ${hash(t('Order identifier','Identifiant du mandat'),x.job)}</div>
 <div class=card><div class=micro>${v.batch} &nbsp; / &nbsp; ${t('Select a step for the original ID','Choisir une étape pour voir l’identifiant')}</div><div class=trace>${steps}</div>
 ${line(t('Settled at','Règlement'),'H'+x.payment.height)}<code>${esc(x.payment.transaction)}</code></div></div>`;
 wire('order',j=>{ix=+j;batch()})
}
function journal(){
 if(!live)return;
 by('journal').innerHTML=`<div class="grid rule"><div><h3>${t('Research history','Historique de recherche')}</h3>
 ${d.audit?`<div class="summary small">${t('Keyless reconstruction · amounts in TEST','Reconstitution sans clé · montants en TEST')}${line(t('Reserved','Réservé'),fmt(d.audit.totals.reserved))}${line(t('Settled','Réglé'),fmt(d.audit.totals.settled))}${line(t('Job refunds','Mandats remboursés'),fmt(d.audit.totals.job_refunds))}${line(t('Open escrow','Séquestre en cours'),fmt(d.audit.outstanding))}${line(t('Total fees','Total des frais'),fmt(d.audit.totals.fees))}</div>`:''}${line(t('Final height','Hauteur finale'),d.pin.height)}${line(t('Recorded operations','Opérations consignées'),d.events.length)}${line(t('Adverse observations','Observations défavorables'),d.adverse.length)}
 <p class=small>${t('These 24 observations combine application safeguards with native refusals. On H05, the liquidity check stopped self-review and cancellation before the native rules ran. On H10 and H15 the native reviewer and escrow rules rejected those actions. Refusals carry the last confirmed height and do not add transactions.','Ces 24 observations regroupent les contrôles de l’application et les refus du protocole natif. Pour H05, le contrôle de liquidité a bloqué l’autoapprobation et l’annulation avant l’application des règles natives. Pour H10 et H15, les règles natives de vérification et de séquestre les ont refusées. Chaque refus indique la dernière hauteur confirmée et n’ajoute aucune transaction.')}</p>
 <details><summary>${t('Inspect original refusal messages','Consulter les messages de refus originaux')}</summary><div class=list>${d.adverse.map(e=>`<div class="record rule"><span class=num>H${e.at} &nbsp; ${esc(e.test)}</span><div class=small>${esc(e.error)}</div></div>`).join('')}</div></details>
 ${hash(t('Chain identifier','Identifiant de chaîne'),d.pin.chain_id)}${hash(t('Final block','Bloc final'),d.pin.tip)}${hash(t('State commitment','Empreinte de l’état'),d.pin.root)}${hash('SHA-256 · results.json',d.result_hash)}</div>
 <div><label for=search class=micro>${t('Find a transaction','Trouver une transaction')}</label><input id=search type=search placeholder="${t('Height, actor, action or original ID','Hauteur, compte, action ou identifiant')}"><div id=count class=small aria-live=polite></div><div class=list id=matches></div></div></div>`;
 let q=by('search');
 q.oninput=()=>{let s=q.value.trim().toLowerCase(),matches=d.events.filter(x=>('H'+x.height+' '+x.actor+' '+x.action+' '+x.transaction).toLowerCase().includes(s));by('count').textContent=matches.length+' / '+d.events.length;by('matches').innerHTML=matches.map(x=>record(x)).join('')};q.oninput();
}
function model(){
 const names={ordinary:t('Ordinary operation','Exploitation courante'),commerce:t('Capacity only','Capacité seule'),tool:t('Tool only','Outil seul'),joint:t('Capacity + tool','Capacité et outil'),adaptive:t('Adaptive policy','Stratégie adaptative'),fixed90:t('Fixed 90%','Taux fixe de 90 %'),first:t('First by price floor','Premier prix plancher'),resource:t('Resources first','Ressources en priorité'),greedy:t('Margin first','Marge en priorité'),abstain:t('Decline','Refus')};
 let st=d.studies[scenario], results=st.test, r=results[focus], max=Math.max(...Object.values(results).map(x=>Math.abs(x.profit)),1),best=Object.keys(results).sort((a,b)=>results[b].profit-results[a].profit)[0];
 let bars=Object.entries(names).map(([id,label])=>{
   let v=results[id].profit;
   return `<div>${line(label,`<b class="${v<0?'negative':'positive'}">${fmt(v)}</b>`)}<div class="rail split"><span class="${v<0?'bad':''}" style="margin-left:${50+Math.min(0,v)*50/max}%;width:${Math.abs(v)*50/max}%"></span></div></div>`;
 }).join('');
 by('model').innerHTML=`<div class="row between rule"><span class=micro>${t('Shift per inquiry · MU','Variation par demande · UM')}</span>
 ${select([['primary',t('Original','Initial')],['-100','−100'],['0',t('New 0','Nouveau 0')],['200','+200'],['400','+400']],scenario,'price')}</div>
 <div class=grid><div><div class=micro>${t('Profit · all modeled costs charged','Bénéfice après tous les coûts modélisés')}</div>
 <div class=chart>${bars}</div></div><div class=card>
 <label class=micro for=focus>${t('Inspect a policy','Examiner une stratégie')}</label><p><select id=focus>${Object.entries(names).map(([v,s])=>`<option value="${v}" ${v===focus?'selected':''}>${s}</option>`).join('')}</select></p>
 <div class="metrics compact">${stat(fmt(r.accepted),t('Accepted','Acceptations'))}${stat(fmt(r.profit),t('Profit · MU','Bénéfice · UM'))}${stat(r.loss_paths+'/48',t('Loss paths','Cas de perte'))}</div>
 <div class="record">${line(t('Sales recognized','Ventes comptabilisées'),fmt(r.sales))}${line(t('Collected','Encaissements'),fmt(r.received))}${line(t('Receivable','Créances'),fmt(r.outstanding))}${line(t('Refunded escrow','Fonds restitués'),fmt(r.refund))}${line(t('Complete costs','Coûts totaux'),fmt(r.cost))}${line(t('Including reinvestment','Dont réinvestissement'),fmt(r.reinvested))}${line(t('Resource surplus','Surplus de ressources'),fmt(r.resource_surplus))}${line(t('Security surplus or gap','Solde de sécurité'),fmt(r.security_net))}${line(t('Worst regret','Regret maximal'),fmt(r.worst_regret))}</div>
 <div class="rule small">${line(t('Selected in development','Choix initial'),names[st.selected])}${line(t('Highest test profit','Meilleur bénéfice à l’essai'),names[best])}</div>
 <p class="small summary">${t('The security balance compares fees with a separate service cost. No case fully covered it. Regret is the largest shortfall against the best tested policy on one path.','Le solde de sécurité compare les frais au coût distinct du service. Aucun cas n’en a couvert la totalité. Le regret mesure le plus grand écart par rapport à la meilleure stratégie testée sur une trajectoire donnée.')}</p>
 </div></div>
 <p class=small>${t('Eight development paths selected each rule. Fresh test inputs are synthetic. Shifted cases share draws with each other, separate from the original sample. Better prices are hypothetical. No evidence of recursive self-improvement emerged.','Huit trajectoires de développement ont servi au choix initial. Les essais reposent sur des données synthétiques. Les scénarios de sensibilité emploient les mêmes tirages entre eux, distincts de l’échantillon initial. La hausse des prix est hypothétique. Rien ne démontre une autoamélioration récursive.')}</p>`;
 wire('price',v=>{scenario=v;model()});
 by('focus').onchange=e=>{focus=e.target.value;model();by('focus').focus({preventScroll:true})};
}
function horizon(){
 let x=d.scale[scale],last=x.years.at(-1),a=x.window_profit_to_AGI_reference,b=last.annual_profit_to_ASI_reference;
 const name={demand:t('Customers','Clientèle'),energy:t('Energy','Énergie'),rights:t('Rights','Droits'),physical:t('Equipment','Équipement'),liquidity:t('Cash','Trésorerie'),review:t('Review','Vérification'),settlement:t('Settlement','Règlement')};
 const ratio=q=>q?fmt(q.numerator)+' / '+fmt(q.denominator)+' ≈ '+q.approx.replace('.',t('.',',')):'—';
 by('horizon').innerHTML=`${select([t('Fast','Rapide'),t('Delayed','Différé'),t('Slow','Lent'),t('Adverse','Défavorable'),t('Stalled','Stagnation')].map((s,i)=>[i,s]),scale,'mode')}
 <div class=grid><div><div class=micro>${t('AGI / ASI','IAG / SIA')} &nbsp; ${x.AGI||'—'} / ${x.ASI||'—'}</div>
 <div class=table><table><thead><tr><th>${t('Year','Année')}</th><th>${t('Starts','Départs')}</th><th>${t('Accepted','Acceptés')}</th><th>${t('Profit','Bénéfice')}</th></tr></thead><tbody>${x.years.map(y=>`<tr><td>${y.year}</td><td>${fmt(y.attempts)}</td><td>${fmt(y.accepted)}</td><td class="${y.profit<0?'negative':'positive'}">${fmt(y.profit)}</td></tr>`).join('')}</tbody></table></div>
 <p class=small>${t('All annual outlays precede collection. Nonpositive contributions can halt production. In the adverse case, fixed charges exhaust operating capacity.','Les dépenses annuelles précèdent les encaissements. Une marge insuffisante peut interrompre la production. Dans le scénario défavorable, les charges fixes épuisent la capacité d’exploitation.')}</p></div>
 <div class=card><div class=micro>2034 &nbsp; / &nbsp; ${t('Annual limits · starts','Plafonds annuels · mandats')}</div>
 <div class=chart>${Object.entries(last.limits).sort((a,b)=>a[1]-b[1]).map(([k,v])=>bar(name[k],v,Math.max(...Object.values(last.limits)))).join('')}</div>
 <p class=small>${t('Smallest limit','Plafond le plus bas')} · <b>${last.cap.map(k=>name[k]).join(' + ')}</b></p>
 </div></div><div class="grid rule"><div><h3>${t('A scale benchmark','Un repère de croissance')}</h3><p>${last.unconstrained_attempts_for_3B?t('To earn US$3 billion in a year at these terms, the model needs at least ','Pour dégager un bénéfice annuel de 3 milliards de dollars américains à ces conditions, il faudrait lancer au moins ')+fmt(last.unconstrained_attempts_for_3B)+t(' starts even before applying the capacity limits. No tested case reaches it.',' mandats, même avant d’appliquer les plafonds. Aucun scénario testé n’atteint ce seuil.'):t('At these terms, no volume covers the US$3 billion annual benchmark.','À ces conditions, aucun volume ne permet d’atteindre le repère annuel de 3 milliards de dollars américains.')}</p></div>
 <div><p class=small>${t('AGI-only profit in the window ÷ hypothetical cumulative opportunity','Bénéfice de la période d’IAG seule ÷ occasion cumulative hypothétique')}</p><code>${ratio(a)}</code>
 <p class=small>${t('2034 ASI profit ÷ hypothetical annual output at one million times the US$128 trillion reference','Bénéfice de 2034 en contexte de SIA ÷ production annuelle hypothétique égale à un million de fois la référence de 128 000 milliards de dollars américains')}</p><code>${ratio(b)}</code>
 <p class=small>${t('Fractions, not percentages. A dash means the phase is absent.','Les valeurs sont des fractions. Le tiret indique une phase absente.')}</p></div></div>`;
 wire('mode',v=>{scale=+v;horizon()});
}
render();
addEventListener('hashchange',()=>{if(['#en','#fr'].includes(location.hash)){fr=location.hash==='#fr';render()}});
</script></body></html>'''
if a.french:
    html=html.replace('lang="en"','lang="fr-CA"',1).replace("let fr=location.hash.startsWith('#fr')","let fr=location.hash!=='#en'").replace('>Skip to content</a>','>Aller au contenu</a>')
if a.hosted:
    title,missing,lang=('La première économie productive','Votre navigateur n’affiche pas les PDF intégrés.','FR') if a.french else ('The first productive economy','Your browser does not display embedded PDFs.','EN')
    pdf='Productive-Economy-'+lang+'.pdf'
    fallback=f'''<noscript><article class="wrap"><h1>{title}</h1>
    <p><a href="Productive-Economy-EN.pdf" download>PDF · EN</a> · <a href="Productive-Economy-FR.pdf" download>PDF · FR</a> · <a href="Evidence.zip" download>ZIP</a> · <a href="SHA256SUMS" download>SHA-256</a></p>
    <object type="application/pdf" data="{pdf}" width="100%" height="800"><p>{missing} <a href="{pdf}" download>PDF · {lang}</a></p></object></article></noscript>'''
    html=html[:html.index('<noscript>')]+fallback+html[html.index('</noscript>')+len('</noscript>'):]
    html=html.replace("base-uri 'none'","object-src 'self'; base-uri 'none'").replace("+' · ZIP</a>'", "+' · ZIP</a> <a href=SHA256SUMS>SHA-256</a>'")
payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
a.output.write_text(html.replace('@@DATA@@',payload),encoding='utf-8')
print(a.output.name,digest(a.output),len(data['events']))
