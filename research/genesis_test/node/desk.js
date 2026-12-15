'use strict'
const $=id=>document.getElementById(id)
const token=location.hash.slice(1)
history.replaceState(null,'','/')
let fr=navigator.language.startsWith('fr'), busy=false, last, backup, error=false
const t=(en,français)=>fr?français:en
const stages={
  new:['Verify your first six blocks','Vérifiez vos six premiers blocs'],
  archive:['Historical replay','Relecture historique'],
  stopped:['Observer stopped','Observateur arrêté'],
  starting:['Starting','Démarrage'],
  checking:['Checking','Vérification'],
  following:['Following signed history','Suivi du registre signé'],
  syncing:['Catching up','Synchronisation'],
  refused:['Could not verify','Vérification impossible'],
  stale:['Checkpoint expired','Attestation expirée'],
  'peer unavailable':['No matching peer','Aucun pair concordant'],
  'feed unavailable':['Feed unavailable','Source indisponible'],
  'no heartbeat':['Observer silent','Observateur sans réponse'],
  offline:['Local console unavailable','Console locale indisponible']
}
function render(){
  document.documentElement.lang=fr?'fr':'en'
  $('lang').textContent=t('Français','English')
  $('scope').textContent=t('LOCAL OBSERVER · VALUELESS TEST · SIGNING OFF','OBSERVATEUR LOCAL · TEST SANS VALEUR · SIGNATURE DÉSACTIVÉE')
  const s=last||{stage:'offline'}
  const g=s.gateway||{}
  $('role').textContent=t('Gateway · optional','Passerelle · facultative')
  const on=g.state==='listening', off=g.state==='off'
  $('gs').textContent=(on?t('Local TLS listener active. Public access and finality unknown.',
    'Écoute TLS locale active. Accès public et finalité inconnus.'):off?
    t('Off. Activation requires a synchronized TEST observer.','Désactivée. Un observateur TEST synchronisé est requis.') :
    t('Off by default. Service or approval unavailable. Check the host before assuming shutdown.',
      'Désactivée par défaut. Service ou autorisation indisponible. Confirmez l’arrêt sur l’hôte.'))+
    (on||off?' '+g.gateway+' · '+(g.role==='payments'?t('Grants paused','Distribution suspendue'):t('Primary','Principale'))+
    ' · '+t('Until ','Jusqu’au ')+new Date(g.until*1000).toLocaleString(fr?'fr-CA':'en-CA')+' · SHA-256 '+g.approval:'')
  $('gateway-on').hidden=busy||!off||s.stage!=='following'||!s.writer||s.archive||s.chain!==g.chain||s.first!==g.first
  $('gateway-off').hidden=busy||(!on&&!s.restart_enabled)
  if(g.tls_until)$('gs').textContent+=' · TLS '+new Date(g.tls_until*1000).toLocaleString(fr?'fr-CA':'en-CA')
  $('gateway-on').textContent=g.managed?t('Activate and restart automatically while approved','Activer avec redémarrage automatique pendant la validité de l’autorisation'):t('Activate this gateway','Activer cette passerelle')
  $('gateway-off').textContent=s.restart_enabled?t('Stop and disable restart','Arrêter et désactiver le redémarrage'):t('Shut down gateway','Arrêter la passerelle')
  const label=stages[s.stage]||stages.refused
  $('stage').textContent=s.join?t('Join TESTnet','Rejoindre le réseau TEST'):t(...label)
  $('join').hidden=s.stage!=='new'||!s.join
  $('join').textContent=t('Join TESTnet','Rejoindre le réseau TEST')
  $('hint').textContent=s.join?
    t('Connect to approved peers and verify every block. No signing. Your observer reconnects when your user service starts.',
      'Connexion aux pairs approuvés et vérification de chaque bloc. Sans signature. Reconnexion au démarrage du service utilisateur.'):
    s.stage==='new'?
    t('Public joining is closed. Try the included TEST archive offline.',
      'Accès public fermé. Essayez l’archive TEST fournie hors ligne.'):
    s.stage==='offline'?t('Open the installed menu shortcut again. Check local setup if this persists.',
      'Rouvrez le raccourci installé. Si le problème persiste, vérifiez la configuration locale.'):
    s.archive?t('One host · archived only. Starting the observer repeats local checks.',
      'Un seul hôte · archive seulement. Le démarrage répète les contrôles locaux.'):
    s.stage==='syncing'?s.current+' / '+s.target:
    t('Only the last verified block is shown. An unchanged height alone cannot prove an outage.',
      'Seul le dernier bloc vérifié est affiché. Une hauteur inchangée ne prouve pas une panne.')
  $('setup').textContent=t('Verify offline','Vérifier hors ligne')
  $('start').textContent=t('Start observer','Démarrer l’observateur')
  $('stop').textContent=t('Stop observer','Arrêter l’observateur')
  $('backup').textContent=t('Back up and test restore','Sauvegarder et tester la reprise')
  $('setup').hidden=s.stage!=='new'
  $('start').hidden=!last||s.stage==='new'||s.writer
  $('stop').hidden=!s.writer
  $('backup').hidden=!s.height||s.writer
  $('notice').textContent=error?t('Action refused. Check the feed, original peer requirement and backup space.',
      'Action refusée. Vérifiez la source, les pairs requis et l’espace de sauvegarde.'):
      busy?t('Checking…','Vérification…'):''
  for(const b of document.querySelectorAll('nav button'))b.disabled=busy
  $('more').textContent=t('Checkpoint, peers and roster','Point de contrôle, pairs et sièges')
  $('details').hidden=!s.height
  $('rows').replaceChildren()
  $('facts').hidden=!s.height
  $('facts').replaceChildren()
  function row(name,value){
    const dt=document.createElement('dt'),dd=document.createElement('dd')
    dt.textContent=name
    dd.textContent=value
    $('rows').append(dt,dd)
  }
  function metric(name,value){
    const div=document.createElement('div'),strong=document.createElement('strong')
    div.textContent=name
    strong.textContent=value
    div.append(strong)
    $('facts').append(div)
  }
  const utc=v=>v?new Date(v*1000).toISOString():'—'
  if(s.height){
    metric(t('Verified block','Bloc vérifié'),s.height)
    metric(t('Observer process','Processus local'),s.writer?t('On','Actif'):t('Off','Arrêté'))
    row(t('Last check','Contrôle'),utc(s.updated))
    row(t('Peer check','Contrôle des pairs'),utc(s.last_peer_check))
    row(t('Enrolled mTLS required','Connexion mTLS inscrite requise'),s.peer_required?t('Yes','Oui'):t('No','Non'))
    const words={'matched':'concordance','conflict':'divergence','no response':'sans réponse',
      selected:'sélectionnée',unavailable:'indisponible',unverified:'non vérifiée',
      expired:'expirée',signed:'signée',behind:'en retard'}
    for(const [name,v] of Object.entries(s.peers||{}))row(name,fr?words[v]:v)
    for(const [n,v] of Object.entries(s.feeds||{}))row(t('Feed ','Source ')+n,fr?words[v]:v)
    row(t('Eligible at this block','Admissibles à ce bloc'),s.eligible.join(', '))
    row(t('Retired','Retirés'),s.retired.join(', ')||'—')
    row(t('Chain','Chaîne'),s.chain)
    row(t('Block','Bloc'),s.block)
    row(t('Checkpoint','Point de contrôle'),s.checkpoint)
    row(t('Expiry','Expiration'),utc(s.expires))
    row(t('Recovery pin','Empreinte de reprise'),s.floor)
  }
  $('result').hidden=!backup
  if(backup){
    $('save').textContent=t('Cold restore checked in a temporary copy. Move the file off-host and retain both pins separately. Earlier backups may become stale.',
      'Reprise à froid vérifiée dans une copie temporaire. Déplacez le fichier hors de la machine et gardez les empreintes séparément. Les anciennes copies peuvent devenir périmées.')
    $('pins').textContent=backup.file+'\nSHA-256 '+backup.sha+'\nFLOOR '+backup.floor+'\n#'+backup.height
  }
  $('faq').textContent=t('Closing this tab keeps the observer running in your login session. Stop it before backup. The local console expires after 30 minutes. Validator enrollment is closed. No rewards or conversion.',
    'Fermer cet onglet laisse l’observateur actif dans votre session. Arrêtez-le avant la sauvegarde. La console locale expire après 30 minutes. Admission fermée. Aucune récompense ni conversion.')
}
let timer
async function act(action){
  if(busy)return
  clearTimeout(timer)
  busy=true
  if(action!=='status'){
    error=false
    backup=null
    render()
  }
  try{
    const r=await fetch('/'+action,{method:'POST',headers:{'X-Local':token,...(action==='gateway-on'?{'X-Approval':last.gateway.approval}:{})},
      cache:'no-store',credentials:'omit',redirect:'error',signal:AbortSignal.timeout(120000)})
    if(!r.ok)throw Error()
    last=await r.json()
    if(last.recovery)backup=last.recovery
  }catch{
    last=null
    error=action!=='status'
  }finally{
    busy=false
    render()
    timer=setTimeout(()=>act('status'),5000)
  }
}
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>act(b.id)
$('lang').onclick=()=>{fr=!fr;render()}
addEventListener('pageshow',()=>act('status'))
// Discard an old display when returning to a suspended tab or losing local service.
setInterval(()=>{
  if(last && last.stage==='following' &&
    (Date.now()>=last.expires*1000||Math.abs(Date.now()-last.updated*1000)>45000)){
    last.stage=Date.now()>=last.expires*1000?'stale':'no heartbeat'
    render()
  }
},1000)
document.addEventListener('visibilitychange',()=>{
  if(document.visibilityState==='visible'&&!busy){
    last=null
    render()
    act('status')
  }
})
