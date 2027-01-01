const $=id=>document.getElementById(id)
let fr=edition.fr, current=null,archive=null,stage=null,worker=null,uri=null,failed=false,usedOffline=false,local=null
let sim=[true,true,true,true], role=0
const t=(en,q)=>fr?q:en
const link=(en,q)=>t(en,q)
const esc=v=>String(v??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const data=(label,value)=>'<div><dt>'+label+'</dt><dd>'+esc(value)+'</dd></div>'
const fmt=n=>Number(n).toLocaleString(fr?'fr-CA':'en-CA')
const download=(name,b)=>{
 const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([b],{type:'application/octet-stream'}));a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
const mark='<svg aria-hidden="true" viewBox="0 0 50 50" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M25 48C25 26 4 34 2 17Q6 3 19 4L25 20L31 4Q44 3 48 17C46 34 25 26 25 48ZM25 39L9 10M25 39L16 7M25 39L41 10M25 39L34 7M25 40L4 17M25 40L46 17"/><path fill="currentColor" d="M25 21L30 30L25 38L20 30Z"/></svg>'
const mode=edition.mode
function render(){
 document.documentElement.lang=fr?'fr-CA':'en'
 const run=t('Run a NODE','Démarrer un nœud'),explore=t('Explore','Explorer')
 const menu=t('Downloads','Téléchargements')
 const book=t('Field guide','Guide pratique')
 const previous=$('query')?.value||'', previousResult=$('receipt')?.textContent
 $('app').innerHTML=`
 <a class="skip" href="#run">${t('Skip to the NODE','Passer au nœud')}</a>
 <header id="home"><a href="#home" class="brand">${mark} SOVEREIGN Ω</a>
 <nav aria-label="${t('Main','Principal')}"><a href="#explore">${explore}</a><a href="#guide">Guide</a><a href="#downloads">${mode==='web'?menu:t('Tools','Outils')}</a><button id="lang" lang="${fr?'en':'fr-CA'}">${t('Français','English')}</button></nav></header>
 <main>
 <div class="hero"><div class="intro"><span class="label">${t('Internet edition','Édition Internet')} 　/　 v8.8.8 ∞</span>
 <h1>NODE</h1><p class="deck">${t('If one archive disappears, who keeps your receipt?', 'Si une archive disparaît, qui garde votre reçu?')}</p>
 <div class="row"><a class="btn primary" id="begin" href="#run">${run} ↓</a><a class="btn" href="#explore">${explore} ↗</a></div></div>
 <img id="cover" width="1774" height="887" alt="${t('A small automaton lights a golden ginkgo whose veins hold entire cities.','Un petit automate illumine un ginkgo doré dont les nervures portent des villes entières.')}"></div>
 <div class="rule"><span>${t('Read-only TEST edition','Édition TEST en lecture seule')}</span><span>${t('No private key. No enrollment. No payment.','Sans clé privée, sans inscription ni paiement.')}</span></div>
 ${mode==='local'?'<section id="native" class="dark"><div class="cols"><div><span class="label">01　 /　 '+t('On this computer','Sur cet ordinateur')+'</span><h2>'+t('Your native NODE','Votre nœud natif')+'</h2><p>'+t('The local app follows only your approved TEST profile. Pause stops this follower. No signing controls are available.','L’application locale suit uniquement le profil TEST autorisé. La pause arrête ce processus de synchronisation. Aucune commande de signature.')+'</p><div class="row" id="controls"></div></div><div class="well" id="panel"></div></div></section>':''}
 <section id="run" tabindex="-1"><div class="cols"><div><span class="label">01　 /　 TEST-Y　 ·　 ${t('29 December 2026','29 décembre 2026')}</span>
 <h2>${t('Follow the evidence.','Suivez les preuves.')}</h2>
 <p>${t('Start as an observer. Verify 31 public records from the original Genesis through block 15. The current network height is unknown.','Commencez comme observateur. Vérifiez les 31 pièces publiques de la Genèse au bloc 15. La hauteur actuelle du réseau est inconnue.')}</p>
 <p class="note">${t('Online mode retrieves missing records from GitHub Pages and GitHub’s source archive. Both share one provider. Only public data may be cached here.','En ligne, le lecteur récupère les pièces manquantes à partir de GitHub Pages et du dépôt GitHub. Ces deux sources partagent le même fournisseur. Seules les données publiques peuvent être conservées ici.')}</p>
 <div class="row"><button id="online" class="solid">${t('Verify online','Vérifier en ligne')}</button>
 ${mode==='web'?'<a class="btn" href="#downloads">'+t('Install the native NODE','Installer le nœud natif')+'</a>':'<button id="offline">'+t('Open offline copy','Ouvrir la copie hors ligne')+'</button>'}</div>
 <details><summary>${t('Use a backup or compare Genesis','Utiliser une sauvegarde ou comparer la Genèse')}</summary>
 <p>${t('Only the original public TEST-Y-H15.zip is accepted. Files are read locally.','Seule l’archive publique TEST-Y-H15.zip d’origine est acceptée. La lecture se fait localement.')}</p>
 <code>${edition.genesis}</code><label for="backup">${t('Public ZIP file','Archive ZIP publique')}</label><input id="backup" type="file" accept=".zip"></details>
 </div><div class="well dark">
 <span class="label">${t('Archive verification','Vérification des archives')}</span><h3 id="status" role="status"></h3>
 <progress id="bar" value="0" max="32" aria-label="${t('Verification','Vérification')}"></progress>
 <dl id="metrics"></dl><p id="hint" class="note"></p>
 <div class="row"><button id="stop">${t('Stop','Arrêter')}</button><button id="save">${t('Save archive','Enregistrer l’archive')}</button><button id="report">JSON</button></div>
 <details><summary>${t('Chain and finality','Chaîne et finalité')}</summary><div id="proof"></div></details>
 </div></div>
 <div class="split"><div><h3>${t('A payment with no reply','Un paiement resté sans réponse')}</h3>
 <p>${t('Try the transfer at block 13. Your lookup stays on this device. An absent receipt leaves the payment unresolved. Do not send it again.','Essayez le virement du bloc 13. La recherche reste sur cet appareil. Si le reçu est introuvable, le paiement reste à confirmer. Ne le renvoyez pas.')}</p></div>
 <div><label for="query">${t('Original public transfer ID','Identifiant public du virement d’origine')}</label><input id="query" spellcheck="false" maxlength="64" autocomplete="off">
 <div class="row"><button id="lookup" class="solid">${t('Find my receipt','Retrouver mon reçu')}</button><button id="sample">${t('Block 13','Bloc 13')}</button></div><output id="receipt"></output></div></div></section>
 <img class="plate" loading="lazy" id="land" width="1774" height="887" alt="${t('A golden road passes around a dark city to reach a second archive across the falls.','Une voie dorée contourne la ville éteinte et rejoint une autre archive au-delà des chutes.')}">
 <section class="dark" id="explore"><div class="split"><div><span class="label">02　 /　 ${t('Interactive model · no telemetry','Modèle interactif · aucune télémétrie')}</span>
 <h2>${t('Take a city offline.','Déconnectez une ville.')}</h2>
 <p>${t('The first directory has already introduced a second archive. Break a route and see what your NODE can still retrieve.','Le premier répertoire a déjà fait connaître une seconde archive. Coupez une liaison et voyez ce que votre nœud peut encore récupérer.')}</p>
 <div class="row" id="switches"></div><button id="reset">${t('Reset the model','Réinitialiser le modèle')}</button></div>
 <div><div id="map"></div><p id="maptext" aria-live="polite"></p></div></div></section>
 <section id="roles" class="dark"><div class="split"><div><h3>${t('How do you want to help?','Comment souhaitez-vous contribuer?')}</h3><div id="choose" class="row"></div></div><p id="story" aria-live="polite"></p></div></section>
 <section id="guide"><div class="cols"><div><span class="label">03　 /　 ${book}</span><h2>${t('One step at a time.','Une étape à la fois.')}</h2>
 <label for="search">${t('Search the guide','Rechercher dans le guide')}</label><input id="search" type="search"><p id="count" role="status"></p></div><div id="chapters"></div></div></section>
 <section id="downloads"><div class="cols"><div><span class="label">04　 /　 ${t('Keep a copy','Gardez une copie')}</span><h2>${mode==='web'?menu:t('Your toolkit','Votre trousse')}</h2>
 <p>${t('Unsigned TEST software. Compare the exact file with an independently obtained SHA-256 before opening it. Keep the original receipt and a second copy.','Logiciel TEST non signé. Avant d’ouvrir le fichier, comparez son empreinte SHA-256 à celle obtenue par une voie indépendante. Gardez le reçu d’origine et une deuxième copie.')}</p>
 <div id="checkfile"></div></div><div id="files"></div></div></section>
 </main>
 <footer><span>SOVEREIGN Ω NODE ∞</span><a href="https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8262165226">${t('Evidence register','Registre des preuves')}</a>
 <a href="https://github.com/MontrealAI/CRYPTOGENESIS/pull/459">${t('Source history','Historique du code')}</a><a href="#home">↑ ${t('Top','Haut')}</a></footer>`
 $('cover').src=edition.art[0];$('land').src=edition.art[1]
 $('lang').onclick=()=>{fr=!fr;render();$('lang').focus()}
 $('query').value=previous
 if(previousResult&&current)find()
 $('online').onclick=()=>start(null)
 if($('offline'))$('offline').onclick=()=>start(Uint8Array.from(atob(snapshot),c=>c.charCodeAt(0)))
 $('stop').onclick=()=>{clear();failed=true;refresh()}
 $('backup').onchange=async e=>{
  const file=e.target.files[0];if(!file)return
  e.target.value=''
  if(file.size!==edition.bytes){clear();failed=true;return refresh()}
  try{start(new Uint8Array(await file.arrayBuffer()))}catch{clear();failed=true;refresh()}
 }
 $('query').removeAttribute('maxlength')
 $('query').oninput=()=>$('receipt').textContent=''
 $('query').onkeydown=e=>{if(e.key==='Enter')find()}
 $('lookup').onclick=find
 $('sample').onclick=()=>{$('query').value=edition.id;find()}
 $('save').onclick=()=>download('TEST-Y-H15.zip',archive)
 $('report').onclick=()=>download('TEST-Y-proof.json',JSON.stringify({...current,transport:stage,retryPayment:false},null,2))
 $('reset').onclick=()=>{sim.fill(true);draw()}
 refresh();draw();manual();files()
 if(mode==='local'){panel();$('begin').href='#native'}
}
function find(){
 if(!current)return
 const id=$('query').value.trim().toLowerCase(),r=current.receipts.find(r=>r.id===id)
 if(!/^[a-f0-9]{64}$/.test(id)){$('receipt').textContent=t('Use exactly 64 hexadecimal characters.','Utilisez exactement 64 caractères hexadécimaux.');return}
 $('receipt').textContent=r?t('Verified in block ','Virement vérifié au bloc ')+r.height+' · '+r.actor+' → '+r.to+' · '+r.amount+t(' atoms + fee ',' atomes + frais de ')+r.fee+'\n'+r.id:t('No match in this copy. Do not resend.','Aucun résultat dans cette copie. Ne renvoyez rien.')
}
function clear(){
 if(worker)worker.terminate();if(uri)URL.revokeObjectURL(uri)
 worker=uri=current=archive=stage=null
 $('receipt').textContent=''
}
function start(bytes){
 clear();failed=false;usedOffline=!!bytes
 const error=()=>{clear();failed=true;refresh()}
 try{
  uri=URL.createObjectURL(new Blob([verifier],{type:'text/javascript'}))
  const task=worker=new Worker(uri)
  task.onerror=()=>{if(task===worker)error()}
  task.onmessage=({data})=>{
   if(task!==worker)return
   if(data.hold)return error()
   if(data.progress)stage=data.progress
   if(data.v){current=data.v;archive=data.archive;stage=data.s;worker.terminate();worker=null;URL.revokeObjectURL(uri);uri=null}
   refresh()
  }
  const backup=mode==='web'?new URL('../test-y/TEST-Y-H15.zip',location.href).href:null
  worker.postMessage({bytes,backup},bytes?[bytes.buffer]:[])
 }catch{return error()}
 refresh()
}
function refresh(){
 const v=current,p=stage||{}
 $('status').textContent=v?t('History verified','Historique vérifié'):failed?t('Verification stopped','Vérification interrompue'):worker?(p.phase==='signatures'?t('Checking signatures…','Vérification des signatures…'):t('Getting records…','Récupération des pièces…')):t('Ready to verify','Prêt à vérifier')
 $('bar').value=v?32:(p.count||0)
 $('metrics').innerHTML=data(t('Records','Pièces'),(p.count||0)+' / 31')+data('Signatures',v?'180 / 180':'—')+data(t('Height checked','Hauteur vérifiée'),v?.height)+data(t('Sources used','Sources utilisées'),p.routes?.length)+data(t('Bytes received','Octets reçus'),fmt(p.received||0))+data(t('Reused records','Pièces réutilisées'),p.reused||0)
 $('hint').textContent=failed?t('Check your connection or select the original ZIP. Retry to reuse intact records.','Vérifiez la connexion ou choisissez le ZIP d’origine. Relancez la vérification pour réutiliser les pièces intactes.'):v?(usedOffline?t('Local copy.','Copie locale.'):t('Public archive.','Archive publique.'))+' '+(p.readOnly?t('Cache unavailable. Save the ZIP.','Cache indisponible. Enregistrez le ZIP.'):t('This checkpoint cannot report current activity.','Ce point de contrôle ne renseigne pas sur l’activité actuelle.')):t('No transaction will be sent.','Aucune transaction ne sera envoyée.')
 $('proof').innerHTML=v?'<p>ML-DSA-65 + SLH-DSA-SHA2-128f · '+t('45 validator votes, 30 witness approvals and 15 authorizations. Signed state roots only.','45 votes de validation, 30 attestations et 15 autorisations. Racines d’état signées seulement.')+'</p>'+['chain','stateRoot','tip','archive_sha256'].map(k=>'<b>'+k+'</b><code>'+esc(v[k])+'</code>').join(''):'—'
 $('stop').hidden=!worker
 for(const n of ['sample','lookup','save','report'])$(n).disabled=!v
 for(const n of ['online','offline','backup'])if($(n))$(n).disabled=!!worker
}
function draw(){
 const labels=[t('Directory','Répertoire'),t('Archive A','Archive A'),t('Archive B','Archive B'),t('Saved route','Route connue')]
 const [dir,a,b,cache]=sim
 const one=dir&&a,two=(cache||dir)&&b
 const point=(x,y,i,on)=>'<circle cx="'+x+'" cy="'+y+'" r="22" class="'+(on?'':'off')+'"/><text x="'+x+'" y="'+(y+6)+'" text-anchor="middle">'+(on?'✓':'×')+'</text><text x="'+x+'" y="'+(y+51)+'" text-anchor="middle">'+esc(i)+'</text>'
 const path=(d,on)=>'<path d="'+d+'" class="'+(on?'lit':'off')+'"/>'
 $('map').innerHTML='<svg class="map" viewBox="0 0 460 355" aria-hidden="true">'+path('M119 35Q120 119 96 163',one)+path('M120 35Q250 58 360 163',dir&&b)+path('M340 35L360 163',cache&&b)+path('M96 163Q90 271 230 290',one)+path('M360 163Q360 280 230 290',two)+point(119,35,labels[0],dir)+point(340,35,labels[3],cache)+point(96,163,labels[1],a)+point(360,163,labels[2],b)+point(230,290,t('Your NODE','Votre nœud'),one||two)+'</svg>'
 const sw=$('switches')
 sw.innerHTML=labels.map((s,i)=>'<button aria-pressed="'+sim[i]+'">'+s+' '+(sim[i]?'✓':'×')+'</button>').join('')
 Array.from(sw.children).forEach((el,i)=>el.onclick=()=>{sim[i]=!sim[i];draw();sw.children[i].focus()})
 $('maptext').textContent=one&&two?t('Two routes are available. A shared provider could still take both offline.','Deux voies sont disponibles. Une panne chez un fournisseur commun pourrait les couper toutes les deux.'):two&&!dir?t('The saved route to B still works. Verify its current authorization before using it.','La route enregistrée vers B fonctionne encore. Vérifiez si son autorisation est toujours valide.'):one||two?t('One route remains. Verify signed history before trusting the copy.','Il reste une voie. Vérifiez les signatures avant de vous fier à la copie.'):t('No route. Keep the last verified copy. Restore a source and an authenticated route to continue.','Aucune voie. Gardez la dernière copie vérifiée. Rétablissez une source et une route authentifiée pour poursuivre.')
 const roles=[
 [t('Observer','Observateur'),t('Start here. Check history and recover a receipt. A native observer can also follow an authorized, evolving TEST profile with outbound connections.','Commencez ici. Vérifiez l’historique et retrouvez un reçu. Un observateur natif peut aussi suivre un réseau TEST autorisé en établissant des connexions sortantes.')],
 [t('Archive','Archives'),t('Save verified evidence for other readers. The native tool can publish signed, checked history over an approved TLS endpoint. Keep a second copy with a different operator.','Gardez des preuves vérifiées pour d’autres lecteurs. L’outil natif peut diffuser l’historique signé et vérifié par une connexion TLS autorisée. Confiez une deuxième copie à un exploitant distinct.')],
 [t('Relay','Relais'),t('A reachable relay serves approved records to a client behind a firewall. A relay cannot authorize a vote. Internet access to the relay must be arranged separately.','Un relais accessible fournit les pièces approuvées aux clients derrière un pare-feu. Il ne peut autoriser un vote. Il faut prévoir un accès Internet au relais.')],
 [t('Service','Services'),t('Measure bytes served and successful retrievals. Neither identity count nor a local counter establishes a right to compensation.','Mesurez les octets fournis et les récupérations réussies. Le nombre d’identités et les compteurs locaux ne donnent aucun droit à une rémunération.')],
 [t('Validator','Validateur'),t('Restricted. An admitted validator checks proposed changes and votes. The historical profile required three of four validators. This application cannot enroll you.','Accès restreint. Un validateur admis vérifie les modifications proposées et vote. Le profil historique exigeait trois voix sur quatre. Cette application ne permet pas de s’inscrire.')],
 [t('Witness','Témoin'),t('Restricted. Witnesses attest to a checkpoint after finality. The historical copy requires two of three. This is separate from spending or signing transactions.','Accès restreint. Les témoins attestent un point de contrôle après la finalisation. La copie historique en exige deux sur trois. Ils n’autorisent aucune dépense à ce titre.')]]
 const choices=$('choose')
 choices.innerHTML=roles.map(([s],i)=>'<button aria-pressed="'+(i===role)+'">'+s+'</button>').join('')
 Array.from(choices.children).forEach((el,i)=>el.onclick=()=>{role=i;draw();choices.children[i].focus()})
 $('story').textContent=roles[role][1]
}
function manual(){
 const rows=[
 [t('On Windows, macOS or Linux','Sous Windows, macOS ou Linux'),t('Download Internet-Node.zip. Check its SHA-256 before extraction, then open NODE.html in a current browser. On macOS use Finder. On Windows choose Extract all. On Linux use your archive manager. If local scripts are restricted, use the published page. Keep your system protections enabled.','Téléchargez Internet-Node.zip et vérifiez son empreinte SHA-256. Sur Mac, utilisez le Finder. Sous Windows, choisissez Extraire tout. Sous Linux, utilisez votre gestionnaire d’archives. Ouvrez NODE.html dans un navigateur à jour. Si les scripts locaux sont bloqués, utilisez la page publiée. Gardez les protections du système activées.')],
 [t('Connect to an evolving TEST network','Suivre un réseau TEST en activité'),t('On Linux x86-64, install the native follower. Use only an authorized settings file with an independent fingerprint. It contains the chain identity, witness policy and initial contacts. The native client requires a compatible profile. Public TEST-Y has no open enrollment.','Sous Linux x86-64, installez le logiciel de synchronisation natif. Utilisez un fichier de paramètres autorisé dont vous avez reçu l’empreinte séparément. Il définit la chaîne, les règles d’attestation et les premiers contacts. Le profil doit être compatible. L’inscription publique à TEST-Y est fermée.')],
 [t('Install the native client and open the console','Installer le client natif et ouvrir la console'),t('Requires Python 3.12, OpenSSL 3.5 or later, libsodium, SQLite and cryptography 42 or later. Open the extracted Internet-Node folder. Use a new installation path, an operator-approved SETTINGS file, its PIN and a private DATA directory. The console stays on this machine.','Il faut Python 3.12, OpenSSL 3.5 ou une version ultérieure, libsodium, SQLite et cryptography 42 ou une version ultérieure. Ouvrez le dossier extrait. Choisissez un nouveau dossier d’installation, un fichier SETTINGS approuvé, son empreinte PIN et un répertoire DATA privé. La console reste sur cet ordinateur.'),'python3 -IB Install.py INSTALL\npython3 -IB Control.py INSTALL SETTINGS PIN DATA'],
 [t('After an interruption','Après une interruption'),t('Reopen with the same data directory. The native follower replays saved proofs and requests missing seals. Keep the last verified receipt if progress stops. A fresh device requires the same authenticated profile and a reachable approved source. A competing or expired checkpoint is a reason to stop.','Rouvrez le même dossier de données. Le client natif revérifie les preuves locales et demande les sceaux manquants. En cas d’arrêt, gardez le dernier reçu vérifié. Il faut le même profil authentifié et une source autorisée accessible sur un nouvel appareil. Un point de contrôle incompatible ou expiré impose un arrêt.')],
 [t('Back up and restore','Sauvegarder et restaurer'),t('For TEST-Y, save the verified ZIP on another device. Select it under Use a backup. For the native observer, stop it before copying the whole private directory. Audit the copy and compare the chain, height, tip and receipt. Do not copy signing keys into this tool.','Pour TEST-Y, conservez le ZIP vérifié sur un autre appareil. Choisissez Utiliser une sauvegarde. Pour l’observateur natif, arrêtez-le avant de copier le dossier privé au complet. Vérifiez la copie et comparez la chaîne, la hauteur, l’empreinte du dernier bloc et le reçu. Ne copiez aucune clé de signature dans cet outil.'),'python3 -IB INSTALL/launch.py audit SETTINGS PIN DATA --receipt ID'],
 [t('Update or remove','Mettre à jour ou désinstaller'),t('Install beside the old edition. Compare the two against a stopped copy. Keep the latest verified state. Never move a signer backwards. Remove the old application folder only after checking the backup. Clear the site’s public cache in your browser settings if desired.','Installez la mise à jour à côté de l’ancienne version. Comparez les deux sur une copie prise à l’arrêt. Conservez le dernier état vérifié. Ne rétablissez jamais un ancien état de signature. Après vérification de la sauvegarde, supprimez le dossier de l’ancienne application. Au besoin, effacez le cache public dans les paramètres du navigateur.')],
 [t('Receipts and settlement','Reçus et règlement'),t('The payer signs a transaction. Validators certify a state change. Witnesses attest to a checkpoint. Readers compare the original envelope ID against that history. Only separate native execution can recompute balances and contract results.','Le payeur signe une transaction. Les validateurs certifient un changement d’état. Les témoins attestent un point de contrôle. Le lecteur recherche l’identifiant de l’enveloppe d’origine dans cet historique. Il faut réexécuter les opérations dans le moteur natif pour recalculer les soldes et les résultats des contrats.')],
 [t('For AI agents','Pour les agents d’IA'),t('Node.js 24 reads a closed public checkpoint. Check status, chain, archive_sha256 and freshness. Exit 4 means unresolved, 2 means verification stopped. Never retry a payment automatically. The separate native CLI prints one JSON object per poll.','Node.js 24 lit un historique public délimité. Vérifiez status, chain, archive_sha256 et freshness. Le code 4 indique un résultat indéterminé, le code 2 un arrêt de vérification. Ne relancez jamais un paiement automatiquement. Le client natif produit un objet JSON par interrogation.'),'node Internet.cjs --home CACHE --receipt ID\npython3 -IB INSTALL/launch.py watch SETTINGS PIN DATA --once --receipt ID']]
 const el=$('chapters')
 el.innerHTML=rows.map(([h,s,c])=>'<details><summary>'+h+'</summary><p>'+s+'</p>'+(c?'<code>'+esc(c)+'</code>':'')+'</details>').join('')
 const fold=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
 $('search').oninput=()=>{
  const q=fold($('search').value.trim());let n=0
  Array.from(el.children).forEach(d=>{d.hidden=!fold(d.textContent).includes(q);d.open=!!q&&!d.hidden;if(!d.hidden)n++})
  $('count').textContent=n+t(' sections',' rubriques')
 }
}
function files(){
 const labels=[t('Portable NODE','Nœud portatif'),t('Native follower · Linux','Client natif · Linux'),t('Headless · Node.js 24','Sans interface · Node.js 24'),t('Single-file reader','Lecteur autonome'),t('English guide','Guide anglais'),t('French guide','Guide français'),t('Founder briefing','Note au Fondateur'),t('Evidence register','Registre des preuves'),t('Components','Composants'),t('Build record','Provenance')]
 if(mode!=='web'){
  $('files').innerHTML='<p>'+t('This file contains the original signed checkpoint. For the native follower and companion documents, see the project repository.','Ce fichier renferme le point de contrôle signé d’origine. Le client natif et la documentation complémentaire se trouvent dans le dépôt du projet.')+'</p><a class="btn" href="https://github.com/MontrealAI/CRYPTOGENESIS">'+t('Repository','Dépôt')+' ↗</a>'
  return
 }
 $('files').innerHTML=edition.downloads.map(([name,n,h],i)=>'<article><div><strong>'+labels[i]+'</strong><p class="note">'+name+' · '+fmt(n)+t(' bytes',' octets')+'</p></div><a class="btn" href="'+name+'" download="'+name+'" aria-label="'+t('Download ','Télécharger ')+name+'">↓ '+t('Get','Obtenir')+'</a></article>').join('')+'<div class="row"><a href="SHA256SUMS" download="SHA256SUMS">SHA-256</a><a href="../node/'+(fr?'fr':'index')+'.html">'+t('Previous edition','Édition précédente')+'</a></div>'
 $('checkfile').innerHTML='<label for="check">'+t('Compare a downloaded file','Comparer un fichier téléchargé')+'</label><input type="file" id="check"><output id="answer"></output>'
 $('check').onchange=async e=>{
  const f=e.target.files[0];$('answer').textContent=''
  if(!f)return
  try{
   const choices=edition.downloads.filter(r=>r[1]===f.size);if(!choices.length)throw Error()
   const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await f.arrayBuffer())),x=>x.toString(16).padStart(2,'0')).join('')
   const r=choices.find(r=>r[2]===hash);if(!r)throw Error()
   if(e.target.files[0]===f)$('answer').textContent=t('Matches ','Conforme à ')+r[0]+'\n'+hash
  }catch{if(e.target.files[0]===f)$('answer').textContent=t('No match. Do not open.','Aucune correspondance. N’ouvrez pas le fichier.')}
 }
}
function panel(){
 const r=local?.report||{},v=r.verified||r.historical,now=Date.now()/1000
 const valid=local?.running&&r.status==='verified'&&r.verified&&r.verified.valid_until>now&&r.observed_at<=now&&now-r.observed_at<=Math.max(60,r.retry_seconds+30)
 const status=!local?t('Console unavailable','Console indisponible'):!local.running?t('Stopped','À l’arrêt'):valid?t('Verified TEST checkpoint','Point de contrôle TEST vérifié'):r.status==='hold'?t('Waiting for valid evidence','En attente de preuves valides'):v?t('Historical copy only','Copie historique seulement'):t('Connecting…','Connexion…')
 const rows=[['Mode',r.scope],[t('Role','Rôle'),r.role],[t('Height','Hauteur'),r.published],[t('Staged','En attente'),r.staged],[t('Witness target','Cible attestée'),r.witness_target],[t('Contacts','Contacts'),r.peers],[t('Bytes reserved','Octets réservés'),r.payload_reserved],[t('Storage · bytes','Stockage · octets'),r.storage_bytes],[t('Bytes served','Octets fournis'),r.served_bytes],[t('Next poll · s','Prochaine vérification · s'),r.retry_seconds]]
 const received=r.observed_at?new Date(r.observed_at*1000).toISOString():'—'
 $('panel').innerHTML='<span class="label">'+esc(received)+'</span><h3 id="nativeState">'+status+'</h3><dl>'+rows.map(([l,x])=>data(l,x)).join('')+'</dl><code>'+esc(r.chain)+'</code><p>'+t('Original receipt','Reçu d’origine')+' · '+(valid&&v?.receipt?esc(v.receipt.id):'—')+'</p>'+(r.failures?.length?'<p>'+t('Check disk space, contact validity and connectivity.','Vérifiez l’espace disque, la validité des coordonnées et la connexion.')+'</p><code>'+esc(r.failures.join(', '))+'</code>':'')
 if(!$('controls').children.length)for(const [a,l] of [['start',t('Start','Démarrer')],['pause',t('Pause','Suspendre')],['retry',t('Reconnect','Reconnecter')]]){
  const b=document.createElement('button');b.id='cmd-'+a;b.textContent=l;b.onclick=()=>control(a);$('controls').append(b)
 }
}
let busy=false
async function control(cmd='status'){
 if(busy)return
 busy=true
 try{
  const res=await fetch('/v1/'+cmd,{method:cmd==='status'?'GET':'POST',cache:'no-store',credentials:'omit',redirect:'error',headers:{'X-Omega-Local':'1'},signal:AbortSignal.timeout(12000)})
  if(!res.ok)throw Error()
  local=await res.json()
 }catch{local=null}finally{busy=false;panel()}
}
render()
if(mode==='local'){control();setInterval(()=>control(),4000)}
