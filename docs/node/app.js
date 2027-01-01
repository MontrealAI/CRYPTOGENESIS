const $ = id => document.getElementById(id)
let fr = edition.lang === 'fr-CA', current, original, running = false, elapsed = 0, network = 0
const t = (en, french) => fr ? french : en
const size = n => n.toLocaleString(fr ? 'fr-CA' : 'en') + t(' bytes',' octets')
const esc = s => s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const line = (label,val) => '<div><dt>'+label+'</dt><dd>'+val+'</dd></div>'
const title = (a,b) => '<p class="eyebrow">'+a+'</p><h2>'+b+'</h2>'
const get = n => '<a class="button" download href="'+n+'">↓ '+n+'</a>'
function save(name,content) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([content],{type:'application/octet-stream'}))
  link.download = name
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
function downloadCards() {
  if (edition.offline) return ''
  const names = fr ? ['Trousse portative','Ligne de commande','Lecteur autonome','Guide anglais','Guide français','Rapport au Fondateur','Registre de qualification'] :
    ['Portable package','Headless package','Standalone reader','English guide','French guide','Founder report','Acceptance register']
  return '<section id="downloads">'+title('04  /  '+t('DISTRIBUTION','DISTRIBUTION'), t('Take a copy with you.','Gardez une copie.'))+
    '<p>'+t('One browser edition for macOS, Windows and Linux. Extract the ZIP and open NODE.html, or save the single HTML file. The separate command line requires Node.js 24. Local tests cover Linux x64. These unsigned TEST files have no native OS installer.',
    'Une édition Web pour macOS, Windows et Linux. Décompressez le ZIP et ouvrez NODE.html ou enregistrez le lecteur autonome. La ligne de commande exige Node.js 24. Essais locaux sous Linux x64. Fichiers TEST non signés, sans installateur natif.')+'</p><div class="downloads">'+
    ['Sovereign-Node-H15.zip','Node-Headless-H15.zip','Node-Offline.html','Node-EN.pdf','Node-FR.pdf','Node-Founder.pdf','acceptance.json'].map(n=>[n,edition.downloads[n]]).map(([n,[bytes,hash]],i)=>'<article><h3>'+names[i]+'</h3>'+get(n)+'<details><summary>'+size(bytes)+' · SHA-256</summary><code>'+hash+'</code></details></article>').join('')+
    '</div><h3>'+t('Check your download','Vérifier un fichier téléchargé')+'</h3><p>'+
    t('Select a public file from the list above. Its bytes stay on this device. Compare the digest with a separately trusted copy of the manifest before opening. A match on this site alone cannot authenticate the publisher.',
    'Choisissez un fichier public de la liste. Les octets demeurent sur cet appareil. Avant de l’ouvrir, comparez son empreinte à celle du manifeste obtenu par une voie indépendante. Ce site seul ne peut établir l’identité de l’éditeur.')+
    '</p><input id="auth" type="file" aria-label="'+t('Select download','Choisir un fichier')+'"><p id="digest" role="status"></p><div class="row">'+get('SHA256SUMS')+get('provenance.json')+get('sbom.json')+'</div></section>'
}
function render() {
  document.documentElement.lang = fr ? 'fr-CA':'en'
  const chapters = edition.book[fr?'fr':'en']
  const overview = t('Historical checkpoint · 29 Dec 2026','Point de contrôle historique · 29 déc. 2026')
  const mode = t('Observer','Observateur')
  $('app').innerHTML = '<a class="skip" href="#verify">'+t('Skip to verification','Passer à la vérification')+'</a>'+
  '<header id="top"><b>SOVEREIGN Ω</b><nav><a href="#verify">'+t('Verify','Vérifier')+'</a><a href="#guide">Guide</a>'+
  (edition.offline?'':'<a href="#downloads">'+t('Downloads','Fichiers')+'</a>')+'<button id="lang" lang="'+t('fr-CA','en')+'">'+t('Français','English')+'</button></nav></header>'+
  '<main><div class="hero"><div><p class="eyebrow">TEST-Y &nbsp; / &nbsp; '+mode+'</p><h1>NODE<span>v8.8.8 ∞</span></h1><p class="lead">'+
  t('Keep a receipt you can verify long after the sender goes offline.','Conservez un reçu que vous pourrez vérifier même après la déconnexion de l’expéditeur.')+
  '</p><a class="button" href="#verify">'+t('Check the evidence','Vérifier les preuves')+' ↓</a></div><img id="dawn" alt="'+t('A small robot lights the crystal of an opal and gold NODE','Un petit robot éclaire le cristal d’un nœud en opale et en or')+'"></div>'+
  '<section id="verify">'+title('01  /  '+overview,t('Read the chain.','Consulter la chaîne.'))+
  '<p>'+t('This observer checks a public copy up to block 15. Current height and network health are unknown. No enrollment, signing, spending or compensation.','L’observateur vérifie une copie publique jusqu’au bloc 15. La hauteur actuelle et l’état du réseau sont inconnus. Aucune inscription, signature, dépense ni rémunération.')+'</p>'+
  '<div class="well"><div class="row"><strong id="health" role="status"></strong><button id="again">'+t('Check again','Revérifier')+'</button></div>'+
  '<progress id="progress" max="32" value="0" aria-label="'+t('31 files and signature check','31 fichiers et contrôle des signatures')+'"></progress><dl id="metrics"></dl>'+
  '<details><summary>'+t('Network identity & finality','Identité du réseau et finalité')+'</summary><div id="proof"></div></details>'+
  '<div class="row"><button id="archive" disabled>'+t('Save verified ZIP','Enregistrer le ZIP vérifié')+'</button><button id="json" disabled>'+t('Export evidence','Exporter les preuves')+' · JSON</button></div>'+
  '<label for="import">'+t('Or verify your own public TEST-Y-H15.zip','Ou vérifiez votre copie publique de TEST-Y-H15.zip')+'</label><input type="file" id="import" accept=".zip"></div>'+
  '<div class="pair"><img id="leaf" alt="'+t('The robot holds a miniature copy of the crystal NODE','Le robot tient une réplique miniature du nœud de cristal')+'"><div><h3>'+t('Find the original transfer','Retrouver le virement d’origine')+'</h3>'+
  '<p>'+t('A reply went missing. Check the example at block 13. Your lookup stays here. Never enter a password or key.','Une réponse s’est perdue. Essayez l’exemple du bloc 13. La recherche reste locale. Ne saisissez jamais de mot de passe ni de clé.')+'</p>'+
  '<label for="tx">'+t('Signed envelope ID','Identifiant de l’enveloppe signée')+'</label><input type="text" id="tx" autocomplete="off" spellcheck="false" dir="ltr"><div class="row"><button id="find" disabled>'+t('Find transfer','Rechercher')+'</button><button id="example" disabled>'+t('Try block 13','Essayer le bloc 13')+'</button></div><output id="receipt" role="status"></output></div></div></section>'+
  '<section id="roles">'+title('02  /  ARCHITECTURE',t('Four roles. One history.','Quatre rôles. Un historique.'))+
  '<img class="wide" id="night" loading="lazy" alt="'+t('Links between independent mountain citadels, an illustration','Des citadelles reliées entre elles dans les montagnes, illustration')+'">'+
  '<div class="row" id="choices">'+[mode,t('Archive','Archives'),t('Relay','Relais'),t('Validator','Validateur')].map((s,i)=>'<button aria-pressed="'+(i===0)+'" data-role="'+i+'">'+s+'</button>').join('')+'</div><p id="role" aria-live="polite"></p>'+
  '<div class="flow">'+[t('Genesis pin','Genèse fixée'),t('3 of 4 validators','3 validateurs sur 4'),t('2 of 3 witnesses','2 témoins sur 3'),t('Local verification','Vérification locale')].map(s=>'<b>'+s+'</b>').join('')+'</div><p>'+t('H15 evidence path. Node count does not establish independent control.','Parcours des preuves H15. Le nombre de nœuds ne suffit pas pour établir l’indépendance.')+'</p></section>'+
  '<section id="guide">'+title('03  /  '+t('FIELD GUIDE','GUIDE PRATIQUE'),t('Operator handbook','Manuel d’exploitation'))+
  '<label for="search">'+t('Search all chapters','Chercher dans le manuel')+'</label><input id="search" type="search"><p id="matches" role="status"></p>'+
  chapters.map((c,i)=>'<details id="part'+i+'" class="chapter"><summary><small>'+String(i+1).padStart(2,'0')+'</small>'+esc(c[0][1])+'</summary><p class="lead">'+esc(c[0][2])+'</p>'+
  c.slice(1).map(([a,b])=>'<h3>'+esc(a)+'</h3><p>'+esc(b)+'</p>').join('')+'</details>').join('')+'</section>'+downloadCards()+
  '<footer><a href="#top">↑ SOVEREIGN Ω NODE</a> &nbsp; · &nbsp; <a href="https://github.com/MontrealAI/CRYPTOGENESIS/issues/188">'+t('Evidence register','Registre des preuves')+'</a> &nbsp; · &nbsp; <a href="https://github.com/MontrealAI/CRYPTOGENESIS/tree/main/research/node_continuity">'+t('Source & tests','Code et essais')+'</a></footer></main>'
  ;['dawn','night','leaf'].forEach((id,i)=>$(id).src=edition.art[i])
  $('lang').onclick=()=>{const id=$('tx').value, shown=$('receipt').textContent, q=$('search').value;fr=!fr;render();$('tx').value=id;if(shown)find();$('search').value=q;if(q)$('search').oninput();$('lang').focus()}
  const choose = i=>{
    $('role').textContent=[t('Available here. Read and verify the public record without voting.','Disponible ici. Consultez et vérifiez le registre public sans voter.'),
      t('Export the exact ZIP. The headless tool can also reassemble its bytes from several sources.','Exportez le ZIP exact. La trousse en ligne de commande peut aussi le reconstituer à partir de plusieurs sources.'),
      t('Laboratory only. A relay forwards records. Its address cannot certify a block.','En laboratoire seulement. Un relais transmet des pièces. Son adresse ne peut certifier un bloc.'),
      t('Closed to enrollment. Voting requires lawful admission and exclusive signing custody.','Inscription fermée. Le vote exige une admission conforme et la garde exclusive du moyen de signature.')][i]
    for(const b of $('choices').children)b.setAttribute('aria-pressed',String(b.dataset.role===String(i)))
  }
  for(const b of $('choices').children)b.onclick=()=>choose(b.dataset.role)
  choose(0)
  $('again').onclick=()=>verify()
  $('import').onchange=e=>{if(e.target.files[0])verify(e.target.files[0])}
  $('example').onclick=()=>{$('tx').value=edition.example; find()}
  $('find').onclick=find
  $('tx').oninput=()=>{$('receipt').textContent=''}
  $('tx').onkeydown=e=>{if(e.key==='Enter')find()}
  $('archive').onclick=()=>save('TEST-Y-H15.zip',original)
  $('json').onclick=()=>save('H15.json',JSON.stringify(current,null,2))
  const plain=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  $('search').oninput=()=>{
    let n=0
    const q=plain($('search').value.trim())
    chapters.forEach((c,i)=>{
      const row=$('part'+i)
      row.hidden=!plain(c.flat().join(' ')).includes(q)
      row.open=!!q&&!row.hidden
      if(!row.hidden)n++
    })
    $('matches').textContent=n+t(' chapters',' chapitres')
  }
  if($('auth'))$('auth').onchange=async e=>{
    const f=e.target.files[0], el=$('digest')
    el.textContent=''
    if(!f)return
    try {
      if(!Object.values(edition.downloads).some(x=>x[0]===f.size))throw Error()
      const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await f.arrayBuffer())),x=>x.toString(16).padStart(2,'0')).join('')
      const entry=Object.entries(edition.downloads).find(x=>x[1][1]===hash)
      if(!entry)throw Error()
      if(e.target.files[0]===f)el.textContent=t('Matches ','Conforme à ')+entry[0]+' · '+hash
    } catch { if(e.target.files[0]===f)el.textContent=t('No match. Do not open.','Aucune correspondance. N’ouvrez pas ce fichier.') }
  }
  statusView()
}
function find(){
  if(!current)return
  const id=$('tx').value.trim().toLowerCase()
  const r=current.receipts.find(x=>x.id===id)
  $('receipt').textContent=!/^[a-f0-9]{64}$/.test(id)?t('Use all 64 hexadecimal characters.','Saisissez les 64 caractères hexadécimaux.'):r?
    t('Found in block ','Retrouvé au bloc ')+r.height+' · '+r.actor+' → '+r.to+' · '+r.amount+t(' atoms + fee ',' atomes + frais de ')+r.fee+'\n'+r.id:
    t('Unresolved in these five transfers. Do not resend.','Aucun résultat parmi ces cinq virements. Ne renvoyez rien.')
}
let failed=false
function statusView(){
  const v=current
  $('health').textContent=v?t('Verified historical copy','Copie historique vérifiée'):running?t('Verifying…','Vérification…'):failed?t('Check failed. Use the original H15 ZIP or reopen a trusted copy.','Échec. Utilisez le ZIP H15 d’origine ou rouvrez une copie fiable.'):t('Ready','Prêt')
  $('health').className=failed?'warn':''
  $('progress').value=v?32:0
  $('again').disabled=$('import').disabled=running
  for(const id of ['example','find','archive','json'])$(id).disabled=!v
  $('metrics').innerHTML=line(t('Height checked','Hauteur vérifiée'),v?v.height:'—')+line('Signatures',v?v.signatures+' / 180':'—')+
    line(t('Connected peers','Pairs connectés'),'0')+line(t('Verified archive','Archive vérifiée'),v?size(edition.bytes):'—')+
    line(t('Network payload¹','Données reçues¹'),size(network))+line(t('Elapsed','Durée'),elapsed?(elapsed/1000).toFixed(2)+' s':'—')
  $('proof').innerHTML='<p>¹ '+t('Archive body this run. CPU and memory usage are unavailable. Signed roots checked without execution.','Corps de l’archive reçu à cet essai. Mesures du processeur et de la mémoire indisponibles. Racines signées vérifiées sans exécution.')+'</p>'+
    '<h4>'+t('Expected Genesis','Genèse attendue')+' · SHA-256</h4><code>'+edition.genesis+'</code>'+
    (v?'<h4>ML-DSA-65 + SLH-DSA-SHA2-128f</h4><p>45 '+t('validator votes · 30 witness approvals · 15 authorizations','votes de validation · 30 attestations · 15 autorisations')+'</p>'+
    ['chain','stateRoot','tip','archive_sha256'].map(k=>'<h4>'+k+'</h4><code>'+v[k]+'</code>').join(''):'')
}
async function verify(file){
  if(running)return
  current=original=null
  running=true;failed=false;elapsed=network=0
  $('receipt').textContent=''
  statusView()
  const start=performance.now()
  let w,url
  try {
    let buffer
    if(file){
      if(file.size!==edition.bytes)throw Error()
      buffer=await file.arrayBuffer()
    } else if(edition.offline){
      buffer=Uint8Array.from(atob(embedded),c=>c.charCodeAt(0)).buffer
    } else {
      const res=await fetch('../test-y/TEST-Y-H15.zip',{redirect:'error',mode:'same-origin',credentials:'omit',signal:AbortSignal.timeout(30000)})
      if(res.status!==200)throw Error()
      const out=new Uint8Array(edition.bytes)
      const reader=res.body.getReader()
      try {
        for(;;){
          const {value,done}=await reader.read()
          if(done)break
          out.set(value,network)
          network+=value.length
        }
      } finally {await reader.cancel()}
      if(network!==out.length)throw Error()
      buffer=out.buffer
    }
    url=URL.createObjectURL(new Blob([verifier],{type:'text/javascript'}))
    w=new Worker(url)
    const v=await new Promise((resolve,reject)=>{
      w.onerror=reject
      w.onmessageerror=reject
      w.onmessage=({data})=>{
        if(data.count){
          $('progress').value=data.count
          if(data.count===31)$('health').textContent=t('31 files matched. Checking signatures…','31 fichiers conformes. Vérification des signatures…')
        }else if(data.result)resolve(data.result)
        else reject()
      }
      w.postMessage(buffer)
    })
    original=buffer; current=v
  } catch { failed=true }
  finally {
    if(w)w.terminate()
    if(url)URL.revokeObjectURL(url)
    elapsed=performance.now()-start
    running=false
    $('import').value=''
    statusView()
  }
}
render()
verify()
