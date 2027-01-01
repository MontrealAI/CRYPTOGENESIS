"""Embed verified local TEST-Y parity for each independent record range."""
from base64 import b64encode
from pathlib import Path
from hashlib import sha256
import json,sys
root=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root.parent
work=(src/'work.json').read_bytes()
data=dict(work=json.loads(work),inventory=sha256(work).hexdigest(),shards={})
assert data['work']['commit']=='e182f87cda44834c68e74d972fd1a9135703f575'
assert len(data['work']['files'])==31
for batch,names in data['work']['batches'].items():
    folder=src/'run'/batch
    test=json.loads((folder/'order.json').read_bytes())['tests'][1]
    parity=(folder/'repair.xor').read_bytes()
    assert test['status']=='PASS' and test['batch']==batch
    assert test['sha256']==sha256(parity).hexdigest() and len(parity)==test['bytes']
    confirm=bytearray(len(parity))
    for name in names:
        source=(src/'public'/name).read_bytes()
        iden=data['work']['files'][name]
        assert len(source)==iden['bytes'] and sha256(source).hexdigest()==iden['sha256']
        for i,c in enumerate(source):confirm[i]^=c
    assert bytes(confirm)==parity
    data['shards'][batch]=dict(sha=test['sha256'],data=b64encode(parity).decode())
html=r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; connect-src 'none'">
<title>Restore H15 · SOVEREIGN Ω</title>
<style>
:root{--ink:#0a1c2c;--text:#153549;--mute:#465f6c;--green:#056961;--pale:#e6f3ee;--line:#cedbd9;--ivory:#f9f8f3;--mint:#77e3cf;--gold:#ebd49c;--rust:#9d331d}*{box-sizing:border-box}body{margin:0;color:var(--text);font:16px/1.5 "Avenir Next",Arial,sans-serif;background:var(--ivory)}header,footer{background:var(--ink);color:white}header{background:radial-gradient(ellipse at 80% 75%,#12404d,#0a1c2c 60%)}.wrap{width:min(1080px,90%);margin:auto}.row,nav,.group,.file{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}nav{min-height:65px;border-bottom:1px solid #ffffff27}.logo{color:var(--gold);font:26px Georgia,serif}.label,code,.badge{font:12px/1.6 "SFMono-Regular",Consolas,monospace}.label{letter-spacing:.12em;font-weight:bold;text-transform:uppercase;color:var(--green)}header .label,footer .label{color:var(--mint)}button,a{font:inherit;border-radius:6px;color:inherit;background:transparent;border:1px solid var(--line);padding:10px 16px;cursor:pointer;text-decoration:none}button:hover,a:hover{opacity:.86}button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #d59937;outline-offset:4px}.group{gap:6px;justify-content:flex-start}.group button{font:bold 14px Arial;padding:10px 16px}.group button[aria-pressed=true]{color:white;background:var(--green);border-color:var(--green)}nav button{color:#c1d7de;border-color:#42606b}nav .group button[aria-pressed=true]{background:var(--mint);border-color:var(--mint);color:var(--ink)}h1,h2,h3{font:400 clamp(50px,6.7vw,88px)/1.04 Georgia,"Times New Roman",serif;margin:12px 0 16px;letter-spacing:-.045em}h1 i{color:var(--gold)}h2{font-size:34px}h3{font-size:25px}.hero{display:grid;grid-template-columns:1.45fr .75fr;align-items:center;padding:25px 0 34px;gap:6%}.hero p{color:#bbd1da;font-size:18px;max-width:52ch}.hero svg{width:100%;max-height:242px}main{display:grid;grid-template-columns:1fr .89fr;gap:5%;padding:45px 0 70px;align-items:start}section{min-width:0}.panel{background:#fff;border:1px solid var(--line);border-radius:12px;padding:25px 27px;box-shadow:0 8px 24px #0a1c2c06}.drop{border:1.5px dashed #62a89c;background:#eaf4ef;padding:22px 20px;border-radius:10px;margin:17px 0 12px}.drop.hover{background:#ccece0;border-color:#086e6a}.main,.download{display:inline-block;background:var(--green);color:white;border-color:var(--green);font-weight:bold}.download{width:100%;text-align:center;margin-top:8px}.note{color:var(--mute);font-size:14px}.tip{display:block;margin:14px 0;border-left:3px solid var(--green);padding:2px 14px;color:var(--mute)}.rule{border-top:1px solid var(--line);padding-top:22px;margin-top:26px}p{margin:10px 0 15px}p:last-child{margin-bottom:0}code{display:block;overflow-wrap:anywhere;user-select:all;margin:5px 0;color:var(--green)}details{border-top:1px solid var(--line);padding:8px 0}summary{cursor:pointer}.file{font:14px/1.6 monospace;margin-top:-21px;padding-left:18px;pointer-events:none}.badge{border-radius:5px;background:#edf1f3;padding:2px 7px;color:#4b6875}.good,.done{color:var(--green);background:var(--pale)}.failed,.bad{color:var(--rust);background:#fcf0e8}.fixed{color:#624309;background:#fff1c7}.meter{display:flex;gap:4px;margin:14px 0 8px}.meter span{flex:1;height:7px;background:#d6e2e0;border-radius:3px}.meter span.good{background:#148977}.meter span.bad{background:#b85332}.meter span.fixed{background:#c69421}.status{background:#eef2f2;border-radius:8px;padding:16px;margin:18px 0;overflow-wrap:anywhere}.status.done{background:var(--pale)}.status.failed{background:#fcf0e8}.status div{font-size:14px}footer{padding:36px 0;font-size:14px;color:#c3d5dc}footer code{color:#dfd1ae;max-width:100%}button:disabled{opacity:.6;cursor:progress}[hidden]{display:none!important}#reset{font-size:14px;padding:8px 12px}#status h3{margin:0 0 9px}.mark{color:var(--green)}.file strong{font-weight:500}
@media(max-width:780px){.hero,main{grid-template-columns:1fr;gap:24px}.hero svg{display:none}.hero{padding:35px 0}main{padding-top:30px}.panel{padding:19px}.hero p{font-size:16px}.label{font-size:11px}h2{font-size:31px}.group button{padding:9px 13px}.file{font-size:13px}nav .logo{font-size:22px}}
#skip{position:fixed;left:15px;top:10px;z-index:20;background:white;color:#0a1c2c;transform:translateY(-180%)}#skip:focus{transform:none}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
</style></head>
<body><a id="skip" href="#main">Skip to content</a><header><nav class=wrap><span class=logo>α × Ω</span><span class=label>TEST-Y &nbsp; / &nbsp; H15</span>
<div class=group><button id=lang-en lang=en>EN</button><button id=lang-fr lang=fr>FR</button></div></nav>
<div class="wrap hero"><div id=intro></div><svg aria-hidden="true" viewBox="0 0 350 245">
<g stroke="#84c6bd" fill="none" opacity=".65" stroke-width=".8" id=layers></g>
<path d="M29 114L175 47L321 114L175 181Z" fill="#123946" stroke="#ebd49c"/>
<g stroke="#77e3cf" opacity=".55"><path d="M78 92L224 159 M126 69L272 136 M78 136L224 69 M126 159L272 92"/></g>
<path d="M126 113L175 91L224 113L175 136Z" fill="#061825" stroke="#ebd49c" stroke-dasharray="3 3"/>
<path d="M175 52V109" stroke="#ebd49c" stroke-dasharray="3 4"/>
<path d="M126 42L175 19L224 42L175 65Z" fill="#ebd49c" stroke="white"/>
<g fill="#102d3e" font-family="monospace" font-size="16"><text x="175" y="48" text-anchor="middle">+1</text></g></svg></div></header>
<main id="main" class=wrap tabindex="-1"><section><div id=step1></div><div class=group id=options></div><div id=step2></div>
<div id=drop class=drop><div class="row"><button class=main id=choose></button><button id=reset></button><input id=files type=file hidden multiple></div><p class=note id=hint></p></div>
<div id=status aria-live=polite></div><div id=identity class=note></div>
</section><section class=panel><div id=inventory></div><div class=meter id=meter></div><div id=names></div></section></main>
<footer><div class=wrap id=foot></div></footer>
<noscript>Enable JavaScript for local recovery. Activez JavaScript pour la récupération hors ligne.</noscript>
<script>
'use strict';
const data=@@DATA@@,w=data.work,$=id=>document.getElementById(id);
let batch='H05',fr=location.hash==='#fr',epoch=0,status='empty',state=new Map(),url=null,repaired=null;
const t=(en,frc)=>fr?frc:en, num=x=>x.toLocaleString(t('en-US','fr-CA'));
for(let i=1;i<14;i++)$('layers').innerHTML+=`<path d="M29 ${114+i*4}l146 67 146 -67"/>`;
const hash=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
function reset(next=batch){
 epoch++;if(url)URL.revokeObjectURL(url);url=null;repaired=null;batch=next;state=new Map();status='empty';$('files').value='';render()
}
function render(){
 $('skip').textContent=t('Skip to content','Aller au contenu');
 document.documentElement.lang=t('en','fr-CA');document.title=t('Restore H15','Restaurer H15')+' · SOVEREIGN Ω';
 $('lang-en').setAttribute('aria-pressed',!fr);$('lang-fr').setAttribute('aria-pressed',fr);
 const names=w.batches[batch],min=names.length-1;
 $('intro').innerHTML=`<div class=label>${t('Offline recovery · public archive','Récupération hors ligne · archives publiques')}</div><h1>${t('Restore','Restaurer')} <i>H15</i></h1><p>${t('Recover one missing or damaged record per range. All files stay on this device. Your originals remain untouched.','Récupérez un fichier manquant ou endommagé par tranche. Tous les fichiers restent sur cet appareil. Les originaux demeurent intacts.')}</p>`;
 $('step1').innerHTML=`<div class=label>01 &nbsp; / &nbsp; ${t('Choose a range','Choisir une tranche')}</div><h2>${t('Blocks','Blocs')} ${{H05:'1–5',H10:'6–10',H15:'11–15'}[batch]}${batch==='H05'?t(' + Genesis',' + Genèse'):''}</h2>`;
 $('options').innerHTML=Object.keys(w.batches).map(k=>`<button aria-pressed="${batch===k}" data-batch="${k}">${k}</button>`).join('');
 document.querySelectorAll('[data-batch]').forEach(b=>b.onclick=()=>{reset(b.dataset.batch);document.querySelector('[data-batch="'+batch+'"]').focus({preventScroll:true})});
 $('step2').innerHTML=`<div class="label rule">02 &nbsp; / &nbsp; ${t('Choose the original records','Sélectionner les fichiers d’origine')}</div><p>${t('Extract the archive first. Select all ','Extrayez d’abord l’archive. Sélectionnez les ')}<b>${names.length}</b> ${t('listed files together, or the remaining ','fichiers indiqués en une seule fois, ou les ')}<b>${min}</b> ${t('if one is missing. Keep the exact names. The repair data is built in.','fichiers restants s’il en manque un. Conservez les noms exacts. Les données de réparation sont intégrées.')}</p>`;
 $('choose').textContent=t('Choose files','Choisir les fichiers');$('reset').textContent=t('Clear','Effacer');$('choose').disabled=status==='busy';
 $('hint').textContent=t('Or drop the files here. Omit folders, archives and repair.xor.','Vous pouvez aussi déposer les fichiers ici. Excluez les dossiers, les archives et repair.xor.');
 const msg={
 empty:[t('Ready for local files','En attente des fichiers'),t('No network connection or wallet is needed.','Aucun accès réseau ni portefeuille requis.')],
 busy:[t('Checking the records…','Vérification des fichiers…'),t('Comparing SHA-256 fingerprints locally.','Comparaison locale des empreintes SHA-256.')],
 complete:[t('All files match','Tous les fichiers concordent'),t('The range is intact. No download is needed.','La tranche est intacte. Aucun téléchargement requis.')],
 restored:[t('One record restored','Un fichier récupéré'),t('The repaired bytes match the recorded SHA-256. Save a separate copy and keep its exact filename.','Les octets récupérés correspondent à l’empreinte SHA-256 consignée. Enregistrez une copie distincte en conservant le nom exact.')],
 unknown:[t('Check the selected names','Vérifiez les noms sélectionnés'),t('An unexpected name or duplicate was found. Select only the listed files, once each.','Un nom inattendu ou un doublon a été repéré. Sélectionnez chaque fichier indiqué une seule fois.')],
 multiple:[t('More than one loss','Plusieurs fichiers à récupérer'),t('Obtain another trusted copy of the affected records until only one is missing or damaged, then select the set again.','Obtenez une autre copie fiable des fichiers touchés. Lorsqu’il n’en reste qu’un à récupérer, sélectionnez de nouveau l’ensemble.')],
 integrity:[t('Recovery stopped','Récupération interrompue'),t('An embedded or recovered fingerprint does not match. Use a verified copy of this application.','Une empreinte intégrée ou reconstituée ne concorde pas. Utilisez une copie vérifiée de cette application.')],
 read:[t('Cannot verify these files','Vérification impossible'),t('Use a local browser with Web Crypto and confirm file access.','Utilisez un navigateur local doté de Web Crypto et vérifiez l’accès aux fichiers.')]
 }[status];
 $('status').className='status '+(['empty','busy'].includes(status)?'':['restored','complete'].includes(status)?'done':'failed');
 $('status').innerHTML=`<h3>${msg[0]}</h3><div>${msg[1]}</div>`;
 if(status==='restored'&&url){
   let a=document.createElement('a');a.className='download';a.id='save';a.href=url;a.download=repaired;a.textContent=t('Save ','Enregistrer ')+repaired+' ↓';$('status').append(a);
   $('status').insertAdjacentHTML('beforeend',`<code>SHA-256 · ${w.files[repaired].sha256}</code>`)
 }
 $('identity').innerHTML=`<p class=tip>${t('This tool checks bytes against an embedded historical inventory. It does not verify native signatures, certify a live chain or recover wallet keys.','Cet outil vérifie les octets au moyen d’un inventaire historique intégré. Il ne vérifie pas les signatures natives, ne certifie pas la chaîne en activité et ne récupère aucune clé de portefeuille.')}</p>`;
 $('inventory').innerHTML=`<div class="row"><span class=label>${batch} · ${t('Inventory','Inventaire')}</span><span class=badge>${[...state.values()].filter(k=>['good','fixed'].includes(k)).length} / ${names.length}</span></div><h3>${t('Expected files','Fichiers attendus')}</h3><p class=note>${t('Select a filename to inspect its expected size and fingerprint.','Choisissez un fichier pour consulter sa taille et son empreinte attendues.')}</p>`;
 $('meter').innerHTML=names.map(k=>`<span class="${state.get(k)||''}"></span>`).join('');
 $('names').innerHTML=names.map(k=>{
  let role=state.get(k)||'wait',label={wait:t('Pending','En attente'),good:t('Verified','Vérifié'),fixed:t('Restored','Récupéré'),bad:t('Damaged','Endommagé'),missing:t('Missing','Manquant')}[role];
  return `<details><summary><span class="file"><strong>${k}</strong><span class="badge ${role==='missing'?'bad':role}">${label}</span></span></summary><div class=note>${num(w.files[k].bytes)} ${t('bytes','octets')} · SHA-256</div><code>${w.files[k].sha256}</code></details>`;
 }).join('');
 $('foot').innerHTML=`<div class=label>SOVEREIGN Ω &nbsp; / &nbsp; TEST-Y · H15</div><p>${t('Inventory source','Source de l’inventaire')} · MontrealAI/CRYPTOGENESIS · docs/test-y/ledger</p><code>${w.commit}</code>work.json · SHA-256<code>${data.inventory}</code>${batch} · repair.xor · SHA-256<code>${data.shards[batch].sha}</code>`;
}
async function inspect(files){
 reset();const token=epoch, names=w.batches[batch],shard=data.shards[batch],result=new Map(),selected=new Map();
 function finish(s){if(token!==epoch)return;state=result;status=s;render()}
 if(!files.length)return;
 for(const f of files){
  if(!names.includes(f.name)||selected.has(f.name))return finish('unknown');
  selected.set(f.name,f);
 }
 status='busy';render();
 try{
  const buf=Uint8Array.from(atob(shard.data),c=>c.charCodeAt(0));
  if(await hash(buf)!==shard.sha)return finish('integrity');
  const losses=[];
  for(const k of names){
   if(token!==epoch)return;
   const f=selected.get(k),spec=w.files[k];
   if(!f||f.size!==spec.bytes){losses.push(k);result.set(k,f?'bad':'missing');continue}
   const part=new Uint8Array(await f.arrayBuffer());
   if(part.length!==spec.bytes||await hash(part)!==spec.sha256){losses.push(k);result.set(k,'bad');continue}
   result.set(k,'good');
   for(let i=0;i<part.length;i++)buf[i]^=part[i];
  }
  if(losses.length>1)return finish('multiple');
  if(!losses.length)return finish(buf.some(x=>x)?'integrity':'complete');
  const target=losses[0],spec=w.files[target],out=buf.slice(0,spec.bytes);
  if(buf.subarray(spec.bytes).some(x=>x)||await hash(out)!==spec.sha256)return finish('integrity');
  if(token!==epoch)return;
  url=URL.createObjectURL(new Blob([out],{type:'application/octet-stream'}));repaired=target;
  result.set(target,'fixed');finish('restored')
 }catch{finish('read')}
}
$('lang-en').onclick=()=>{fr=false;render()};$('lang-fr').onclick=()=>{fr=true;render()};
$('choose').onclick=()=>$('files').click();$('reset').onclick=()=>reset();
$('files').onchange=e=>inspect(Array.from(e.target.files));
for(const event of ['dragover','drop'])window.addEventListener(event,e=>e.preventDefault());
$('drop').ondragover=e=>{e.preventDefault();$('drop').classList.add('hover')};
$('drop').ondragleave=()=>$('drop').classList.remove('hover');
$('drop').ondrop=e=>{e.preventDefault();$('drop').classList.remove('hover');inspect(Array.from(e.dataTransfer.files))};
render();
</script></body></html>'''
out=root/'Restore-H15.html'
out.write_text(html.replace('@@DATA@@',json.dumps(data,separators=(',',':')).replace('<',r'\u003c')),encoding='utf-8')
print(out.name,out.stat().st_size,sha256(out.read_bytes()).hexdigest())
