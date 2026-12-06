import {escrowMission, reconcile, sha256Hex} from './escrow.mjs';

const french = document.documentElement.lang === 'fr';
const byId = id => document.getElementById(id);
const form = byId('escrow');
const rows = byId('effects');
const result = byId('escrow-result');
const artifact = byId('artifact');
const artifactResult = byId('artifact-result');
const copy = french ? {
  ESCROW_RECONCILED: 'Le total correspond au montant financé et à l’état déclaré.',
  ESCROW_MISMATCH: 'Le total des paiements, remboursements et fonds restants diffère du montant financé.',
  DUPLICATE_EFFECT: 'Deux opérations portent le même identifiant.',
  PHASE_MISMATCH: 'Un dépôt fermé doit avoir un solde nul. Un dépôt ouvert doit conserver un solde positif.',
  MALFORMED_EVIDENCE: 'Vérifiez les identifiants et saisissez des montants entiers valides.',
  INVALID_CONTRACT: 'Saisissez un montant financé positif.',
  ARTIFACT_MATCH: 'Le fichier correspond à la taille et à l’empreinte attendues.',
  ARTIFACT_MISMATCH: 'La taille ou l’empreinte du fichier diffère.',
  ARTIFACT_UNAVAILABLE: 'Choisissez un fichier de 64 Mio au plus et ouvrez le studio dans un contexte HTTPS.',
  FILE_TOO_LARGE: 'Le fichier ou la taille attendue dépasse 64 Mio.',
  CHECKING: 'Calcul de l’empreinte…', ACCOUNTED: 'Total comptabilisé', BYTES: 'octets',
  PASS: 'Réussi', FAIL: 'Échec', ABSTAIN: 'Indéterminé'
} : {
  ESCROW_RECONCILED: 'The total matches the funding and the declared escrow state.',
  ESCROW_MISMATCH: 'The payments, refunds and outstanding funds do not add up to the funded amount.',
  DUPLICATE_EFFECT: 'Two entries use the same reference.',
  PHASE_MISMATCH: 'A closed escrow must have zero outstanding funds. An open escrow must have a positive balance.',
  MALFORMED_EVIDENCE: 'Check the entry references and enter valid whole amounts.',
  INVALID_CONTRACT: 'Enter a positive funded amount.',
  ARTIFACT_MATCH: 'The file matches the expected size and digest.',
  ARTIFACT_MISMATCH: 'The file size or digest differs from the expected value.',
  ARTIFACT_UNAVAILABLE: 'Choose a file of at most 64 MiB and open the studio in an HTTPS context.',
  FILE_TOO_LARGE: 'The file or expected size exceeds 64 MiB.',
  CHECKING: 'Calculating the digest…', ACCOUNTED: 'Accounted total', BYTES: 'bytes',
  PASS: 'Passed', FAIL: 'Failed', ABSTAIN: 'Undetermined'
};

function show(target, checked) {
  target.dataset.status = checked.status;
  target.querySelector('strong').textContent = copy[checked.status];
  target.querySelector('p').textContent = copy[checked.reason];
  target.querySelector('code').textContent = checked.detail ?? '';
  target.hidden = false;
}

let escrowSequence = 0;
function resetEscrow() {
  escrowSequence += 1;
  result.hidden = true;
  byId('exports').hidden = true;
}

function addRow(entry = {id: '', kind: 'payment', amount: ''}) {
  if (rows.children.length === 256) return;
  const row = byId('effect-row').content.firstElementChild.cloneNode(true);
  row.querySelector('[name=effect-id]').value = entry.id;
  row.querySelector('[name=effect-kind]').value = entry.kind;
  row.querySelector('[name=effect-amount]').value = entry.amount;
  row.querySelector('button').addEventListener('click', () => {
    row.remove();
    byId('add-effect').disabled = false;
    byId('add-effect').focus();
    resetEscrow();
  });
  rows.append(row);
  byId('add-effect').disabled = rows.children.length === 256;
  return row;
}

byId('add-effect').addEventListener('click', () => {
  addRow()?.querySelector('input').focus();
  resetEscrow();
});

function example() {
  byId('funded').value = '100000000000000000003';
  byId('phase').value = 'closed';
  byId('outstanding').value = '0';
  rows.replaceChildren();
  addRow({id: 'completed-recovery', kind: 'payment', amount: '100000000000000000000'});
  addRow({id: 'unused-reservation', kind: 'refund', amount: '3'});
  resetEscrow();
}

function download(name, value) {
  const file = new Blob([JSON.stringify(value, null, 2) + '\n'], {type: 'application/json'});
  const url = URL.createObjectURL(file);
  const link = Object.assign(document.createElement('a'), {href: url, download: name});
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

form.addEventListener('input', resetEscrow);
byId('load-example').addEventListener('click', example);
form.addEventListener('submit', async event => {
  event.preventDefault();
  const current = ++escrowSequence;
  byId('exports').hidden = true;
  const claim = {kind: 'escrow-reconciliation', funded: byId('funded').value, phase: byId('phase').value};
  const effects = Array.from(rows.children, row => ({
    id: row.querySelector('[name=effect-id]').value,
    kind: row.querySelector('[name=effect-kind]').value,
    amount: row.querySelector('[name=effect-amount]').value
  }));
  const evidence = {effects, outstanding: byId('outstanding').value};
  const checked = reconcile(claim, evidence);
  if (checked.accounted !== undefined) checked.detail = `${copy.ACCOUNTED} · ${checked.accounted}`;
  show(result, checked);
  if (checked.status === 'ABSTAIN' || !globalThis.crypto?.subtle) return;
  const mission = await escrowMission(claim, evidence);
  if (current !== escrowSequence) return;
  byId('mission-export').onclick = () => download('validation-mission.json', mission);
  byId('evidence-export').onclick = () => download('validation-evidence.json', evidence);
  byId('exports').hidden = false;
});

let checkSequence = 0;
artifact.addEventListener('input', () => {
  checkSequence += 1;
  artifactResult.hidden = true;
});
artifact.addEventListener('submit', async event => {
  event.preventDefault();
  const current = ++checkSequence;
  const file = byId('local-file').files[0];
  const expectedBytes = Number(byId('expected-size').value);
  const expectedHash = byId('expected-hash').value.toLowerCase();
  if (!file || !globalThis.crypto?.subtle) {
    show(artifactResult, {status: 'ABSTAIN', reason: 'ARTIFACT_UNAVAILABLE'});
    return;
  }
  if (Math.max(file.size, expectedBytes) > 64 * 1024 * 1024) {
    show(artifactResult, {status: 'ABSTAIN', reason: 'FILE_TOO_LARGE'});
    return;
  }
  show(artifactResult, {status: 'ABSTAIN', reason: 'CHECKING'});
  try {
    const observed = await sha256Hex(await file.arrayBuffer());
    if (current !== checkSequence) return;
    const matches = observed === expectedHash && file.size === expectedBytes;
    show(artifactResult, {status: matches ? 'PASS' : 'FAIL', reason: matches ? 'ARTIFACT_MATCH' : 'ARTIFACT_MISMATCH',
                          detail: `${file.size} ${copy.BYTES} · ${observed}`});
  } catch {
    if (current === checkSequence) show(artifactResult, {status: 'ABSTAIN', reason: 'ARTIFACT_UNAVAILABLE'});
  }
});

example();
