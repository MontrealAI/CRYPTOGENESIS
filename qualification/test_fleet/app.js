'use strict';
const el=id=>document.getElementById(id);
let fr=false, state='UNKNOWN';
const states={UNKNOWN:['Unavailable','Indisponible'],LOCKED:['Locked','Verrouillé'],STOPPED:['Stopped','Arrêté'],HOLD:['Review required','Examen requis'],RETRY:['Waiting to retry','Nouvelle tentative prévue'],PROCESS_RUNNING:['Process running','Processus actif']};
function render(){
 document.documentElement.lang=fr?'fr':'en';
 const labels={lang:['Français','English'],caption:['SUPERVISOR','SUPERVISEUR'],status:states[state]||states.UNKNOWN,notice:['Process status only. Settlement and witness renewal are unverified.','État du processus seulement. Règlement et renouvellement des attestations non vérifiés.'],label:['Operator token · one action','Jeton opérateur · une action'],launch:['LAUNCH','LANCER'],recover:['Recover','Rétablir'],stop:['STOP','ARRÊTER']};
 for(const [id,pair] of Object.entries(labels))el(id).textContent=pair[+fr];
}
async function refresh(){
 try{const r=await fetch('/status');if(!r.ok)throw Error();const data=await r.json();el('net').textContent=data.network;state=data.status}
 catch{state='UNKNOWN'}render();
}
el('lang').onclick=()=>{fr=!fr;el('result').textContent='';render()};
for(const action of ['launch','recover','stop']) el(action).onclick=async()=>{
 const token=el('auth').value;el('auth').value='';el('result').textContent='';
 try{const r=await fetch('/'+action,{method:'POST',headers:{Authorization:'Bearer '+token},redirect:'error'});
 el('result').textContent=r.ok?(fr?'Commande reçue':'Command received'):(fr?'Commande refusée':'Command denied')}
 catch{el('result').textContent=fr?'Résultat inconnu':'Outcome unknown'}await refresh();
};
render();refresh();setInterval(refresh,5000);
