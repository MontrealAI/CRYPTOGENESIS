'use strict'
const $=id=>document.getElementById(id)
const secret=location.hash.slice(1)
history.replaceState(null,'','/')
let fr=navigator.language.startsWith('fr'),current,edited=false,saving=false
const words={
 kicker:['PROOF MIRROR','MIROIR DE PREUVES'], title:['Help preserve the network','Aidez à préserver le réseau'],
 intro:['Keep a verified copy of public TEST history for others. No wallet, signing seat or cloud account required.',
 'Conservez une copie vérifiée de l’historique public TEST. Aucun portefeuille, siège de validation ou compte infonuagique requis.'],
 coverage:['What to keep','Données à conserver'],full:['Full history','Historique complet'],selected:['Selected proofs','Preuves choisies'],
 all:['Verify every available block and follow new certified blocks.','Vérifier chaque bloc disponible et suivre les nouveaux blocs certifiés.'],
 some:['Keep blocks 1 through the receipt height for independent verification. Later blocks are excluded.',
 'Conserver les blocs depuis le premier jusqu’au bloc du reçu pour une vérification autonome. Les blocs suivants sont exclus.'],
 fixed:['Coverage is fixed for this store. Use a separate empty store to change it.','La couverture est fixe pour cette archive. Utilisez un autre dossier vide pour la modifier.'],
 height:['Receipt block','Bloc du reçu'],disk:['Proof storage · MiB','Stockage des preuves · Mio'],
 traffic:['Daily proof transfers · MiB','Transferts de preuves par jour · Mio'],
 limits:['Intake pauses at the storage limit. No automatic deletion. Transfer limits reset at 00:00 UTC. Allow extra space for indexes and network overhead.',
 'À la limite de stockage, la réception s’arrête sans suppression. Les limites de transfert sont réinitialisées à 0 h UTC. Prévoyez les index et le trafic auxiliaire.'],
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
 storage:['Reserved proof space','Espace réservé'],bytes:['Transfers today','Transferts du jour'],reach:['Peer reachability','Accès des pairs']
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
 $('phase').textContent=current?t(data.trafficLimited?'trafficFull':({disk:'diskFull',traffic:'trafficFull',selected:'subset'}[data.phase]||data.phase)):t('disconnected')
 $('phase').dataset.on=String(on && ['waiting','selected'].includes(data.phase) && !data.trafficLimited)
 $('explain').textContent=t(!current?.authorized?'unbound':on?'serving':'quiet')
 const mib=v=>v==null?'—':(v/1048576).toLocaleString(fr?'fr-CA':'en-CA',{maximumFractionDigits:2})+(fr?' Mio':' MiB')
 const values={verified:data.verified?'#'+data.verified:'—',range:data.verified?'1 – '+data.verified:'—',
  syncAt:data.synced?new Date(data.synced).toLocaleString(document.documentElement.lang):'—',
  storage:mib(data.disk),bytes:mib(data.inbound==null?null:data.inbound+data.outbound),
  reach:t(data.reachable||'unknown')}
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
  if(update){edited=false;$('error').textContent=''}
 }catch{if(ticket===seq)current=null}
 finally{if(update)saving=false;draw()}
}
$('lang').onclick=()=>{fr=!fr;draw()}
$('form').oninput=()=>{edited=true;describe();$('start').disabled=!current?.authorized||saving}
$('form').onsubmit=e=>{e.preventDefault();if(!saving && current?.authorized)refresh({enabled:true,
 disk:Number($('disk').value)*1048576,traffic:Number($('traffic').value)*1048576,
 through:$('select').checked?Number($('height').value):0})}
$('stop').onclick=()=>refresh({...current.settings,enabled:false})
refresh();setInterval(()=>{if(!saving)refresh()},4000)
