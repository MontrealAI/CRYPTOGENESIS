'use strict'
const $=id=>document.getElementById(id)
const secret=location.hash.slice(1)
history.replaceState(null,'','/')
let fr=navigator.language.startsWith('fr'),current,edited=false,saving=false
const words={
 guide:['START HERE · SIGNER-FREE','COMMENCER ICI · SANS VALIDATION'],
 one:['Check your setup.','Vérifier la configuration.'],
 incomplete:['Waiting for the approved network files and local transport identity. You can save preferences now.',
 'En attente des fichiers réseau approuvés et de l’identité de transport locale. Vous pouvez enregistrer vos préférences.'],
 pending:['Files present. Waiting for the approved policy fingerprint.','Fichiers présents. En attente de l’empreinte approuvée.'],
 staged:['Files present. The node checks their authenticity at startup.','Fichiers présents. Le nœud vérifie leur authenticité au démarrage.'],
 two:['Choose what to keep.','Choisir les preuves.'],
 scope:['Set limits below. Nothing is shared until you start the mirror.','Fixez les limites ci-dessous. Le partage commence à votre demande.'],
 three:['Check your contribution.','Vérifier votre contribution.'],
 verifyPeer:['After sync, ask a reader on another network to verify an old receipt. Peer reads alone do not confirm Internet access.',
 'Après synchronisation, faites vérifier un ancien reçu sur un autre réseau. Les lectures seules ne confirment pas l’accès Internet.'],
 configure:['Choose coverage and limits ↓','Choisir les preuves et les limites ↓'],
 draft:['Save preferences · stay offline','Enregistrer hors ligne'],
 saved:['Saved locally. Sharing stays off.','Préférences enregistrées. Partage désactivé.'],
 free:['Free on volume','Espace libre'],allocated:['Local allocation','Occupation locale'],backup:['Local backups included','Sauvegardes locales incluses'],
 host:['Host traffic observed','Trafic observé sur l’hôte'],gap:['Partial host count','Mesure partielle de l’hôte'],
 sent:['Proof bytes shared with peers','Preuves livrées aux pairs'],reads:['Direct / relayed reads','Lectures directes / relayées'],
 repaired:['Repairs this session','Réparations de la session'],
 throttled:['Some transfers refused · daily limit','Certains transferts refusés · limite quotidienne'],
 receiveLimit:['Daily intake limit · reads may continue','Limite de réception · lecture encore possible'],
 kicker:['PROOF MIRROR','MIROIR DE PREUVES'], title:['Help preserve the network','Aider à préserver le réseau'],
 intro:['Keep a verified copy of public TEST history for others. No wallet, signing seat or cloud account required.',
 'Conservez une copie vérifiée de l’historique public TEST. Aucun portefeuille, siège de validation ou compte infonuagique requis.'],
 coverage:['What to keep','Données à conserver'],full:['Full history','Historique complet'],selected:['Selected proofs','Preuves choisies'],
 all:['Verify every available block and follow new certified blocks.','Vérifier chaque bloc disponible et suivre les nouveaux blocs certifiés.'],
 some:['Keep blocks 1 through the receipt height for independent verification. Later blocks are excluded.',
 'Conserver les blocs depuis le premier jusqu’au bloc du reçu pour une vérification autonome. Les blocs suivants sont exclus.'],
 fixed:['Coverage is fixed for this store. Use a separate empty store to change it.','La couverture est fixe pour cette archive. Utilisez un autre dossier vide pour la modifier.'],
 height:['Receipt block','Bloc du reçu'],disk:['Local storage · MiB','Stockage local · Mio'],
 traffic:['Daily traffic · MiB','Trafic par jour · Mio'],
 limits:['Intake pauses at the storage limit. No automatic deletion. Transfer limits reset at 00:00 UTC. Host measurements can lag. Keep hard storage and network limits on your host.',
 'À la limite de stockage, la réception s’arrête sans suppression. Les limites de transfert sont réinitialisées à 0 h UTC. Les mesures peuvent tarder. Limitez aussi le disque et le trafic sur l’hôte.'],
 start:['Start proof mirror','Démarrer le miroir'],save:['Apply and restart','Appliquer et redémarrer'],stop:['Stop sharing','Arrêter le partage'],
 local:['Private controls · Valueless TEST','Commandes privées · TEST sans valeur'],
 wallet:['The wallet verifies finality.','Le portefeuille vérifie la finalité.'],
 off:['Off','Désactivé'],replay:['Verifying history','Vérification en cours'],sync:['Synchronizing','Synchronisation'],
 paused:['Sync paused','Synchronisation suspendue'],diskFull:['Storage limit · intake paused','Stockage limité · réception suspendue'],
 trafficFull:['Transfer limit reached','Limite de transfert atteinte'],repair:['Recovering proofs','Récupération des preuves'],
 waiting:['History verified · Waiting for updates','Historique vérifié · En attente de mises à jour'],subset:['Selected proofs retained','Preuves choisies conservées'],
 unknown:['Unconfirmed','Non confirmée'],direct:['Recent direct read','Lecture directe récente'],relay:['Recent relayed read','Lecture relayée récente'],
 unbound:['Operator setup required. Authenticate chain and routing files before enabling.', 'Configuration requise. Authentifiez les fichiers de chaîne et de routage avant l’activation.'],
 quiet:['No proofs are being shared.','Aucune preuve partagée.'],serving:['The proof service is running. Check recent peer reads below. Live quorum remains unconfirmed.',
 'Le service de preuves fonctionne. Consultez les lectures récentes. Le quorum reste à confirmer.'],
 disconnected:['Dashboard disconnected. Reopen the private link.','Tableau de bord déconnecté. Rouvrez le lien privé.'],
 denied:['Check the configuration and limits.','Vérifiez la configuration et les limites.'],
 verified:['Verified block','Bloc vérifié'],range:['Retained range','Blocs conservés'],syncAt:['Last peer sync','Dernière synchro réseau'],
 storage:['Reserved proof space','Espace réservé'],bytes:['Transfers today','Transferts du jour'],reach:['Recent peer activity','Activité récente des pairs']
}
const t=k=>words[k][Number(fr)]
function describe(){
 $('pick').hidden=!$('select').checked
 $('height').required=$('select').checked
 $('height').disabled=!!current?.fixed||!$('select').checked
 $('modeHelp').textContent=t($('select').checked?'some':'all')+(current?.fixed?' '+t('fixed'):'')
}
function draw(){
 document.documentElement.lang=fr?'fr':'en'
 $('lang').textContent=fr?'EN':'FR'
 for(const el of document.querySelectorAll('[data-word]')) el.textContent=t(el.dataset.word)
 const data=current?.status||{},cfg=current?.settings
 const on=!!data.serving
 $('trustState').textContent=t(current?.authorized?'staged':current?.filesPresent?'pending':'incomplete')
 $('setup').hidden=!!(cfg?.enabled && on)
 const counted=data.contribution
 $('phase').textContent=current?t(data.trafficLimited?'trafficFull':on&&data.partial?'throttled':on&&data.intakeLimited?'receiveLimit':({disk:'diskFull',traffic:'trafficFull',selected:'subset'}[data.phase]||data.phase)):t('disconnected')
 $('phase').dataset.on=String(on && ['waiting','selected'].includes(data.phase) && !data.trafficLimited && !data.partial && !data.intakeLimited)
 $('explain').textContent=t(!current?.authorized?'unbound':on?'serving':'quiet')
 const mib=v=>v==null?'—':(v/1048576).toLocaleString(fr?'fr-CA':'en-CA',{maximumFractionDigits:2})+(fr?' Mio':' MiB')
 const values={verified:data.verified?'#'+data.verified:'—',range:data.verified?'1 – '+data.verified:'—',
  syncAt:data.synced?new Date(data.synced).toLocaleString(document.documentElement.lang):'—',
  storage:mib(data.disk),bytes:mib(data.inbound==null?null:data.inbound+data.outbound),
  free:mib(current?.free),allocated:mib(data.allocated),backup:mib(data.backup),
  [data.hostGap?'gap':'host']:mib(data.hostBytes),reads:counted?counted.direct+' / '+counted.relay:'—',
  sent:mib(counted?.bytes),repaired:data.repaired??'—',reach:t(data.reachable||'unknown')}
 $('metrics').replaceChildren()
 for(const [key,value] of Object.entries(values)){
   const row=document.createElement('div')
   for (const [tag,s] of [['dt',t(key)],['dd',value]]) {
     const el=document.createElement(tag);el.textContent=s;row.append(el)
   }
   $('metrics').append(row)
 }
 if (cfg && !edited) {
   $('select').checked=!!cfg.through
   $('full').checked=!cfg.through
   $('height').value=cfg.through||2
   for(const k of ['disk','traffic']) $(k).value=cfg[k]/1048576
 }
 for(const k of ['full','select','height']) $(k).disabled=!!current?.fixed
 $('draft').hidden=!!cfg?.enabled || !!current?.authorized
 $('draft').disabled=!current || saving || !edited
 $('start').textContent=t(cfg?.enabled?'save':'start')
 $('start').disabled=!current?.authorized||saving||!!(cfg?.enabled&&!edited)
 $('stop').disabled=!cfg?.enabled||saving
 describe()
}
let seq=0
async function refresh(update){
 const ticket=++seq
 if(update){saving=true;draw()}
 try{
  const r=await fetch('/state',{method:update?'POST':'GET',credentials:'omit',redirect:'error',
   cache:'no-store',headers:{'X-Local-Control':secret,'Content-Type':'application/json'},
   body:update?JSON.stringify(update):undefined,signal:AbortSignal.timeout(18000)})
  if (ticket!==seq) return
  if (r.status===409){$('error').textContent=t('denied');return}
  if (!r.ok) throw Error()
  current=await r.json()
  if(update){edited=false;$('error').textContent=update.enabled?'':t('saved')}
 }catch{if(ticket===seq)current=null}
 finally{if(update)saving=false;draw()}
}
$('lang').onclick=()=>{fr=!fr;draw()}
$('form').oninput=()=>{edited=true;describe();$('draft').disabled=!current||saving;$('start').disabled=!current?.authorized||saving}
$('configure').onclick=()=>{$('form').scrollIntoView();$('disk').focus({preventScroll:true})}
function apply(enabled){if(!saving && current && (!enabled || current.authorized))refresh({enabled,
 disk:Number($('disk').value)*1048576,traffic:Number($('traffic').value)*1048576,
 through:$('select').checked?Number($('height').value):0})}
$('form').onsubmit=e=>{e.preventDefault();apply(true)}
$('draft').onclick=()=>{if(!current?.settings.enabled && $('form').reportValidity())apply(false)}
$('stop').onclick=()=>refresh({...current.settings,enabled:false})
refresh();setInterval(()=>{if(!saving)refresh()},4000)
