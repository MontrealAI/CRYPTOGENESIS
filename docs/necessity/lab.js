'use strict';
const el = id => document.getElementById(id);
const fr = document.documentElement.lang === 'fr';
function calculate() {
  const proof = el('proof').selectedIndex;
  const a = el('nums').value.trim().split(/[\s,]+/);
  let message;
  if (proof === 0) message = fr ? 'Le reçu prouve le paiement. Il manque l’outil.' : 'The receipt proves payment. The tool is missing.';
  else if (proof === 1) message = fr ? 'Arrêt. Vérifiez le droit d’utilisation.' : 'Stop. Verify permission to use the tool.';
  else if (a.length > 12 || a.some(x => !/^-?\d{1,6}$/.test(x))) message = fr ? 'Entrez de 1 à 12 entiers de six chiffres maximum, séparés par des espaces.' : 'Enter 1–12 whole numbers of up to six digits, separated by spaces.';
  else {
    let sum = 0;
    const totals = a.map(x => sum += Number(x));
    const restored = totals.map((x,i) => x - (totals[i-1] || 0));
    message = (fr ? 'Cumuls' : 'Running totals') + ' → ' + totals.join(' · ') + '\n' +
      (fr ? 'Valeurs retrouvées' : 'Recovered values') + ' → ' + restored.join(' · ');
  }
  el('answer').textContent = message;
}
for (const id of ['proof','nums']) el(id).addEventListener('input',calculate);
calculate();
function jump() {
  const id = location.hash.slice(1);
  if (!id || !el(id)) return;
  if (el(id).tagName === 'DETAILS') el(id).open = true;
  el(id).scrollIntoView();
}
window.addEventListener('hashchange',jump);
jump();
