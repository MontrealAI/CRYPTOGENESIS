'use strict';
const el = id => document.getElementById(id);
let fr = new URLSearchParams(location.search).get('lang') === 'fr';
let data = null, busy = false;
const names = {
  'community-00001': ['LIGHT · Community TEST 00001', 'LIGHT · Community TEST 00001'],
  'constitutional-v333': ['Constitutional TESTnet · v8.8.8', 'Réseau TEST constitutionnel · v8.8.8'],
};
const strings = {
  lang: ['Français', 'English'],
  caption: ['LOCAL CONSOLE', 'CONSOLE LOCALE'],
  notice: [
    'This preview cannot start a network, sign or grant TEST. Local STOP records an instruction on this volume only. It cannot shut down cloud hosts.',
    'Cet aperçu ne peut démarrer un réseau, signer ou distribuer des TEST. L’arrêt local inscrit une consigne sur ce volume uniquement. Les hôtes infonuagiques restent hors de son contrôle.',
  ],
  label: ['Local operator token', 'Jeton local de commande'],
  launch: ['Launch', 'Lancer'], recover: ['Recover', 'Rétablir'], stop: ['Local STOP', 'Arrêt local'],
  help: [
    'Use only the local console token from the file below. Never enter a wallet recovery phrase or signing key.',
    'Utilisez uniquement le jeton de la console locale dans le fichier indiqué. Ne saisissez jamais de phrase de récupération ni de clé de signature.',
  ],
};
function render() {
  document.documentElement.lang = fr ? 'fr' : 'en';
  const labels = {
    ...strings,
    net: data ? names[data.network] : ['TEST', 'TEST'],
    status: data ? ['Locked preview', 'Aperçu verrouillé'] : ['Unavailable', 'Indisponible'],
    persisted: !data ? ['', ''] : data.stop_requested
      ? ['Local STOP recorded', 'Arrêt local enregistré']
      : ['No local STOP recorded', 'Aucun arrêt local enregistré'],
  };
  for (const [id, pair] of Object.entries(labels)) el(id).textContent = pair[+fr];
  el('token-path').textContent = data ? 'runtime/' + data.network + '/operator' : '';
  el('auth').disabled = el('stop').disabled = busy || !data || data.stop_requested;
}
async function refresh() {
  try {
    const response = await fetch('/status', {redirect: 'error', cache: 'no-store'});
    const value = await response.json();
    if (!response.ok || !Object.hasOwn(names, value.network) || value.status !== 'LOCKED'
        || value.preview !== true || typeof value.stop_requested !== 'boolean') throw Error();
    data = value;
  } catch { data = null; }
  render();
}
el('lang').onclick = () => { fr = !fr; el('result').textContent = ''; render(); };
el('stop').onclick = async () => {
  const token = el('auth').value;
  el('auth').value = '';
  el('result').textContent = '';
  busy = true;
  render();
  try {
    const response = await fetch('/stop', {
      method: 'POST', headers: {Authorization: 'Bearer ' + token}, redirect: 'error',
    });
    if (!response.ok) el('result').textContent = fr ? 'Commande refusée' : 'Command denied';
  } catch { el('result').textContent = fr ? 'Résultat incertain' : 'Outcome unknown'; }
  busy = false;
  await refresh();
};
render();
refresh();
setInterval(refresh, 5000);
