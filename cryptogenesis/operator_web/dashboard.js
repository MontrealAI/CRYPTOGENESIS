'use strict';

const phrases = {
  en: {
    skip: 'Skip to console', navigation: 'Console', language: 'Language', summary: 'Network summary',
    navNetwork: 'Network', navWallet: 'Wallet', navExperiment: 'Experiment', navExplorer: 'Explorer',
    genesis: 'GENESIS TESTNET', title: 'Cryptographic resilience',
    introduction: 'Inspect the live network, transact with valueless test assets and see what happens when a signature family is modeled as compromised.',
    checking: 'Connecting', online: 'Network online', degraded: 'Network degraded', offline: 'Network offline',
    networkPending: 'Waiting for node status', height: 'Finalized height', validators: 'Validators online',
    epoch: 'Policy epoch', authorization: 'Default authorization', defenses: 'Signature families', live: 'Live',
    validatorStatus: 'Validator status', waiting: 'Waiting for network data.', active: 'Active', retired: 'Retired',
    inactive: 'Inactive', nodeOnline: 'Online', nodeOffline: 'Offline', leader: 'Leader',
    quorumUnavailable: 'A quorum of validators is required to finalize wallet actions.',
    classical: 'Elliptic curve', lattice: 'Module lattice', hash: 'Stateless hash-based', factoring: 'Integer factorization',
    walletTitle: 'Testnet wallet', walletDescription: 'Create a local wallet, claim test assets and send a finalized transfer.',
    walletAccount: 'Account', balance: 'Balance', createWallet: 'Create wallet', requestAssets: 'Claim test assets', assetsClaimed: 'Test assets claimed',
    faucetUnavailable: 'Test faucet unavailable',
    recipient: 'Recipient account', amount: 'Amount', send: 'Send', recovery: 'Recovery credentials',
    amountRange: 'Enter a positive whole amount up to 9,223,372,036,854,775,807.',
    recoveryNotReady: 'Recovery credentials have not been prepared.', recoveryReady: 'Prepared recovery credentials are available.',
    prepareRecovery: 'Prepare recovery', recoverWallet: 'Recover and rotate keys',
    pendingWalletAction: 'A wallet action is awaiting finalization.', retryPending: 'Retry pending action',
    experimentTitle: 'Survival experiment', isolated: 'Isolated simulation',
    experimentDescription: 'Run three scenarios with valueless assets and a single modeled signature-family compromise in each. The live network is separate.',
    runExperiment: 'Run isolated experiment', noEvidence: 'No experiment evidence has been loaded.',
    regenerationTitle: 'Regeneration experiment', recordedLocal: 'Recorded local run',
    regenerationScope: 'The research profile uses RSA-PSS after Ed25519 retirement. The experiment covers classical single-family failures.',
    regenerationEmpty: 'Run make regeneration and reload the console to see the results.',
    quantumReserveOpen: 'Post-quantum replacement remains unqualified.',
    explorerTitle: 'Ledger explorer', noHead: 'Finalized block hash unavailable.', head: 'Finalized block hash',
    accounts: 'Accounts', nonce: 'Nonce', recentBlocks: 'Recent finalized blocks', noBlocks: 'No finalized blocks have been loaded.',
    noAccounts: 'No accounts have been loaded.', hashLabel: 'Hash', policy: 'Policy epoch',
    blockCreate: 'Account created', blockTransfer: 'Transfer', blockRotate: 'Signing keys rotated',
    blockRecoverySet: 'Recovery credentials prepared', blockRecover: 'Account recovered', blockRetire: 'Signature family retired',
    blockRecoveryClear: 'Recovery credentials removed', blockValidatorRotate: 'Validator keys rotated',
    blockTransactions: 'Transactions', blockEmpty: 'Empty block', sender: 'Sender',
    pass: 'Passed', fail: 'Failed', resultUnavailable: 'Result unavailable',
    pending: 'Working…', completed: 'Complete.', requestFailed: 'The request could not be completed.',
    experimentPending: 'Running the isolated testnets…', evidenceFailed: 'Experiment evidence is temporarily unavailable.',
    blocksFailed: 'Block data is temporarily unavailable.', footer: 'GENESIS runs with valueless test assets.',
    walletComplete: 'Wallet created.', faucetComplete: 'Test assets credited.', transferComplete: 'Transfer finalized.',
    prepareComplete: 'Recovery credentials prepared.', recoverComplete: 'Recovery finalized and signing keys rotated.',
    experimentComplete: 'The isolated experiment finished. Open each scenario to inspect the recorded checks.',
    blocked: 'Blocked', partial: 'Partially verified', verified: 'Verified', notVerified: 'Not verified',
    safeDegraded: 'Degraded operation. No independent replacement has qualified.', restoration: 'Redundancy restoration',
    remaining: 'Surviving families', residentFixture: 'The simulation uses disposable test signing keys.',
    experimentFailed: 'The experiment finished with failed checks. Open each scenario for details.',
    researchTitle: 'Research journal', boundedModel: 'Bounded model', researchEvidence: 'Model checks',
    noResearch: 'Run the custody study to generate a local proposal and its verification record.',
    proposalPending: 'The research journal has not reached the proposal stage.',
    modelQualified: 'Verified in the bounded model. This proposal requires governance review.',
    modelReviewReady: 'Ready for review within the bounded model. This proposal requires governance approval.',
    modelBlocked: 'A counterexample blocked the proposal in the bounded model.',
    modelGovernance: 'This proposal requires governance review.',
    researchProposal: 'Review recommendations', researchSources: 'Source evidence', runResearch: 'Run custody study',
    researchComplete: 'Custody study recorded in the local research journal.',
    superseded: 'Superseded', proposed: 'Proposed', qualified: 'Qualified', activated: 'Activated',
  },
  fr: {
    skip: 'Aller à la console', navigation: 'Console', language: 'Langue', summary: 'Résumé du réseau',
    navNetwork: 'Réseau', navWallet: 'Portefeuille', navExperiment: 'Expérience', navExplorer: 'Explorateur',
    genesis: 'RÉSEAU DE TEST GENESIS', title: 'Résilience cryptographique',
    introduction: 'Consultez le réseau en direct, transférez des actifs de test sans valeur et observez les effets d’une compromission simulée d’une famille de signatures.',
    checking: 'Connexion en cours', online: 'Réseau en ligne', degraded: 'Réseau dégradé', offline: 'Réseau hors ligne',
    networkPending: 'En attente de l’état des nœuds', height: 'Hauteur finalisée', validators: 'Validateurs en ligne',
    epoch: 'Époque de la politique', authorization: 'Autorisation par défaut', defenses: 'Familles de signatures', live: 'En direct',
    validatorStatus: 'État des validateurs', waiting: 'En attente des données du réseau.', active: 'Active', retired: 'Retirée',
    inactive: 'Inactive', nodeOnline: 'En ligne', nodeOffline: 'Hors ligne', leader: 'Proposeur',
    quorumUnavailable: 'Les opérations du portefeuille nécessitent un quorum de validateurs pour être finalisées.',
    classical: 'Courbe elliptique', lattice: 'Réseau modulaire', hash: 'Hachage sans état', factoring: 'Factorisation d’entiers',
    walletTitle: 'Portefeuille de test', walletDescription: 'Créez un portefeuille local, obtenez des actifs de test et finalisez un transfert.',
    walletAccount: 'Compte', balance: 'Solde', createWallet: 'Créer un portefeuille', requestAssets: 'Obtenir des actifs de test', assetsClaimed: 'Actifs de test obtenus',
    faucetUnavailable: 'Distribution de test indisponible',
    recipient: 'Compte destinataire', amount: 'Montant', send: 'Envoyer', recovery: 'Clés de récupération',
    amountRange: 'Entrez un montant entier positif d’au plus 9 223 372 036 854 775 807.',
    recoveryNotReady: 'Les clés de récupération restent à préparer.', recoveryReady: 'Les clés de récupération préparées sont disponibles.',
    prepareRecovery: 'Préparer la récupération', recoverWallet: 'Récupérer et renouveler les clés',
    pendingWalletAction: 'Une opération du portefeuille attend sa finalisation.', retryPending: 'Réessayer l’opération en attente',
    experimentTitle: 'Expérience de résilience', isolated: 'Simulation isolée',
    experimentDescription: 'Exécutez trois scénarios avec des actifs sans valeur. Chacun simule la compromission d’une seule famille de signatures. Le réseau en direct est distinct.',
    runExperiment: 'Lancer l’expérience isolée', noEvidence: 'Aucun résultat d’expérience n’a été chargé.',
    regenerationTitle: 'Expérience de régénération', recordedLocal: 'Exécution locale consignée',
    regenerationScope: 'Le profil de recherche utilise RSA-PSS après le retrait d’Ed25519. L’expérience couvre la défaillance classique d’une seule famille à la fois.',
    regenerationEmpty: 'Exécutez make regeneration et rechargez la console pour consulter les résultats.',
    quantumReserveOpen: 'La qualification d’un remplacement postquantique reste à établir.',
    explorerTitle: 'Explorateur du registre', noHead: 'Empreinte du bloc finalisé indisponible.', head: 'Empreinte du bloc finalisé',
    accounts: 'Comptes', nonce: 'Nonce', recentBlocks: 'Derniers blocs finalisés', noBlocks: 'Aucun bloc finalisé n’a été chargé.',
    noAccounts: 'Aucun compte n’a été chargé.', hashLabel: 'Empreinte', policy: 'Époque de la politique',
    blockCreate: 'Création de compte', blockTransfer: 'Transfert', blockRotate: 'Renouvellement des clés de signature',
    blockRecoverySet: 'Préparation de la récupération', blockRecover: 'Récupération de compte', blockRetire: 'Retrait d’une famille de signatures',
    blockRecoveryClear: 'Suppression des clés de récupération', blockValidatorRotate: 'Renouvellement des clés du validateur',
    blockTransactions: 'Transactions', blockEmpty: 'Bloc vide', sender: 'Expéditeur',
    pass: 'Réussite', fail: 'Échec', resultUnavailable: 'Résultat indisponible',
    pending: 'Opération en cours…', completed: 'Terminé.', requestFailed: 'La requête a échoué.',
    experimentPending: 'Exécution des réseaux de test isolés…', evidenceFailed: 'Les résultats de l’expérience sont temporairement indisponibles.',
    blocksFailed: 'Les données des blocs sont temporairement indisponibles.', footer: 'GENESIS utilise des actifs de test sans valeur.',
    walletComplete: 'Portefeuille créé.', faucetComplete: 'Actifs de test crédités.', transferComplete: 'Transfert finalisé.',
    prepareComplete: 'Clés de récupération préparées.', recoverComplete: 'Récupération finalisée et clés de signature renouvelées.',
    experimentComplete: 'L’expérience isolée est terminée. Ouvrez chaque scénario pour consulter les vérifications.',
    blocked: 'Bloqué', partial: 'Partiellement vérifié', verified: 'Vérifié', notVerified: 'Non vérifié',
    safeDegraded: 'Fonctionnement en mode dégradé. Aucune défense de remplacement indépendante n’a été qualifiée.',
    restoration: 'Rétablissement de la redondance', remaining: 'Familles intactes',
    residentFixture: 'La simulation utilise des clés de signature de test jetables.',
    experimentFailed: 'Certaines vérifications ont échoué. Ouvrez chaque scénario pour consulter les résultats.',
    researchTitle: 'Journal de recherche', boundedModel: 'Modèle borné', researchEvidence: 'Vérifications du modèle',
    noResearch: 'Lancez l’étude de garde des clés pour générer une proposition locale et son dossier de vérification.',
    proposalPending: 'Le journal de recherche n’a pas encore atteint l’étape de proposition.',
    modelQualified: 'Vérifiée dans le modèle borné. La proposition doit être examinée par la gouvernance.',
    modelReviewReady: 'Prête pour examen dans le modèle borné. La proposition doit être approuvée par la gouvernance.',
    modelBlocked: 'Un contre-exemple a bloqué la proposition dans le modèle borné.',
    modelGovernance: 'La proposition doit être examinée par la gouvernance.',
    researchProposal: 'Consulter les recommandations', researchSources: 'Sources', runResearch: 'Lancer l’étude de garde des clés',
    researchComplete: 'Étude de garde des clés consignée dans le journal de recherche local.',
    superseded: 'Remplacée', proposed: 'Proposée', qualified: 'Qualifiée', activated: 'Activée',
  },
};
const families = new Map([
  ['ed25519', ['Ed25519', 'classical']],
  ['ml-dsa-65', ['ML-DSA-65', 'lattice']],
  ['slh-dsa-sha2-128f', ['SLH-DSA-SHA2-128f', 'hash']],
  ['rsa-pss-3072-sha384', ['RSA-PSS-3072', 'factoring']],
]);
const familyNames = new Map([
  ['elliptic-curve', 'classical'], ['lattice', 'lattice'], ['hash-based', 'hash'], ['integer-factorization', 'factoring'],
]);
const completion = {
  wallet: 'walletComplete', faucet: 'faucetComplete', transfer: 'transferComplete',
  'prepare-recovery': 'prepareComplete', recover: 'recoverComplete', catastrophe: 'experimentComplete', 'retry-pending': 'completed',
  research: 'researchComplete',
};
const translatedStatus = {
  PASS: 'pass', FAIL: 'fail', VERIFIED: 'verified', BLOCKED: 'blocked',
  'PARTIALLY VERIFIED': 'partial', 'NOT VERIFIED': 'notVerified',
  SAFE_DEGRADED: 'safeDegraded', 'SAFE DEGRADED': 'safeDegraded',
  SUPERSEDED: 'superseded', PROPOSED: 'proposed', QUALIFIED: 'qualified', ACTIVATED: 'activated',
};
const transactionLabels = new Map([
  ['register', 'blockCreate'], ['transfer', 'blockTransfer'], ['rotate', 'blockRotate'],
  ['set_recovery', 'blockRecoverySet'], ['recover', 'blockRecover'], ['retire_family', 'blockRetire'],
  ['clear_recovery', 'blockRecoveryClear'], ['rotate_validator', 'blockValidatorRotate'],
]);
const maxAmount = 9223372036854775807n;
const state = {
  language: 'en', live: null, connectionFailed: false, wallet: null, evidence: null, evidenceFailed: false, regeneration: null,
  blocks: [], blocksFailed: false, refreshing: false, walletBusy: false, experimentBusy: false,
  walletFeedback: null, experimentFeedback: null, research: null, researchBusy: false, researchFeedback: null,
};

function byId(id) {
  return document.getElementById(id);
}

function text(key) {
  return Object.hasOwn(phrases[state.language], key) ? phrases[state.language][key] : key;
}

function set(id, value) {
  const target = byId(id);
  if (target.textContent !== String(value)) target.textContent = value;
}

function element(tag, value, className) {
  const item = document.createElement(tag);
  if (value !== undefined && value !== null) item.textContent = value;
  if (className) item.className = className;
  return item;
}

function number(value) {
  if (typeof value === 'string' && /^(?:0|[1-9][0-9]{0,18})$/.test(value)) value = BigInt(value);
  return (typeof value === 'bigint' || Number.isSafeInteger(value))
    ? value.toLocaleString(state.language === 'fr' ? 'fr-CA' : 'en-CA') : '—';
}

function walletFrom(value) {
  if (typeof value === 'string') return { id: value };
  const id = value?.id ?? value?.account;
  return typeof id === 'string' ? {
    id, balance: value.balance, recovery_ready: value.recovery_ready, faucet_claimed: value.faucet_claimed,
  } : null;
}

function statusText(value) {
  if (typeof value !== 'string') return '';
  return text(translatedStatus[value.toUpperCase()] ?? value);
}

function familyName(id) {
  return families.get(id)?.[0] ?? text(familyNames.get(id) ?? id);
}

function trustedSnapshot() {
  const nodes = Array.isArray(state.live?.nodes) ? state.live.nodes : [];
  const online = nodes.filter(node => node.online === true);
  const latest = online.reduce((current, node) => node.height > (current?.height ?? -1) ? node : current, null);
  return { nodes, online, latest };
}

function renderNetwork() {
  const { nodes, online, latest } = trustedSnapshot();
  const status = state.connectionFailed || (state.live && !online.length) ? 'offline'
    : !state.live ? 'checking' : online.length < nodes.length ? 'degraded' : 'online';
  const pill = byId('connection-status');
  pill.dataset.status = status;
  const pillText = pill.querySelector('b');
  if (pillText.textContent !== text(status)) pillText.textContent = text(status);
  set('network-name', state.live?.network ?? text('networkPending'));
  set('height-value', number(latest?.height));
  set('validator-value', state.live ? `${number(online.length)} / ${number(nodes.length)}` : '—');
  set('epoch-value', number(latest?.epoch));
  const active = Array.isArray(latest?.active) ? latest.active : [];
  const known = [...new Set([...families.keys(), ...active])];
  set('policy-value', active.length ? `${number(latest.threshold ?? 2)} / ${number(active.length)}` : '—');
  set('head', latest?.head ? `${text('head')} · ${latest.head}` : text('noHead'));
  const familyRows = latest ? known.map(id => {
    const [name, foundation] = families.get(id) ?? [id, null];
    const item = element('li');
    const label = element('span');
    label.appendChild(element('strong', name, 'mono'));
    if (foundation) label.appendChild(element('small', text(foundation)));
    const activated = active.includes(id);
    const retired = (latest?.retired ?? []).includes(id) || (latest.epoch > 0 && !activated && families.has(id));
    const value = element('span', text(activated ? 'active' : retired ? 'retired' : 'inactive'), 'row-value');
    value.dataset.active = activated ? 'true' : retired ? 'retired' : 'inactive';
    item.append(label, value);
    return item;
  }) : [];
  byId('families').replaceChildren(...familyRows);
  byId('family-note').hidden = familyRows.length > 0;
  const nodeRows = nodes.map(node => {
    const item = element('li');
    const label = element('span');
    label.appendChild(element('strong', node.id, 'mono'));
    if (node.id === state.live.leader) label.appendChild(element('small', text('leader')));
    const level = node.online && Number.isSafeInteger(node.height) ? ` · #${number(node.height)}` : '';
    const value = element('span', `${text(node.online ? 'nodeOnline' : 'nodeOffline')}${level}`, 'row-value');
    value.dataset.active = String(Boolean(node.online));
    item.append(label, value);
    return item;
  });
  byId('nodes').replaceChildren(...nodeRows);
  byId('node-note').hidden = nodeRows.length > 0;
  renderAccounts(latest?.accounts);
}

function renderAccounts(accounts) {
  const list = accounts && typeof accounts === 'object' ? Object.entries(accounts).sort(([a], [b]) => a.localeCompare(b)) : [];
  const accountRows = list.map(([id, account]) => {
    const row = element('tr');
    row.append(element('td', id, 'mono'), element('td', number(account.balance), 'mono'), element('td', number(account.nonce), 'mono'));
    return row;
  });
  if (!accountRows.length) {
    const row = element('tr');
    const empty = element('td', text('noAccounts'), 'muted');
    empty.colSpan = 3;
    row.appendChild(empty);
    accountRows.push(row);
  }
  byId('account-table').replaceChildren(...accountRows);
  const options = list.filter(([id]) => id !== state.wallet?.id).map(([id]) => {
    const option = element('option');
    option.value = id;
    return option;
  });
  byId('account-options').replaceChildren(...options);
}

function renderWallet() {
  const { latest, online } = trustedSnapshot();
  const registered = state.wallet?.id;
  const account = registered ? latest?.accounts?.[registered] : null;
  const recoveryReady = Boolean(state.wallet?.recovery_ready);
  const faucetClaimed = Boolean(state.wallet?.faucet_claimed);
  const faucetAvailable = state.live?.faucet_available !== false;
  const pending = Boolean(state.live?.pending_action);
  const writeQuorum = state.live?.quorum ?? 3;
  const quorumReady = online.length >= writeQuorum;
  const available = quorumReady && !state.connectionFailed && !state.walletBusy;
  const writable = available && !pending;
  set('wallet-id', registered || '—');
  set('wallet-balance', number(account?.balance ?? state.wallet?.balance));
  set('recovery-status', text(recoveryReady ? 'recoveryReady' : 'recoveryNotReady'));
  byId('create-wallet').disabled = !writable || Boolean(registered);
  const faucetLabel = faucetClaimed ? 'assetsClaimed' : faucetAvailable ? 'requestAssets' : 'faucetUnavailable';
  set('request-assets', text(faucetLabel));
  byId('request-assets').disabled = !writable || !registered || faucetClaimed || !faucetAvailable;
  for (const id of ['recipient', 'amount', 'send-transfer', 'prepare-recovery']) {
    byId(id).disabled = !writable || !registered;
  }
  byId('recover-wallet').disabled = !writable || !registered || !recoveryReady;
  byId('pending-wallet-action').hidden = !pending;
  byId('retry-pending').disabled = !available || !pending;
  byId('wallet-quorum').hidden = !state.live || quorumReady;
}

function renderFeedback(id, feedback) {
  const custom = state.language === 'fr' ? feedback?.fr : feedback?.en;
  const fallback = feedback?.key ? text(feedback.key) : '';
  byId(id).dataset.error = String(Boolean(feedback?.error));
  set(id, custom || fallback);
}

function checkList(checks) {
  const list = element('ul');
  for (const check of checks) {
    const item = element('li');
    const verdict = check.passed === true ? 'pass' : check.passed === false ? 'fail' : 'resultUnavailable';
    const result = element('strong', text(verdict));
    result.dataset.pass = String(check.passed);
    const name = state.language === 'fr' ? check.name_fr ?? check.name : check.name;
    item.append(result, document.createTextNode(name ?? ''));
    list.appendChild(item);
  }
  return list;
}

function renderEvidence() {
  const scenarios = Array.isArray(state.evidence?.scenarios) ? state.evidence.scenarios : [];
  const container = byId('scenario-list');
  const expanded = new Set([...container.querySelectorAll('details[open]')].map(item => item.dataset.family));
  const parts = scenarios.map(scenario => {
    const family = scenario.family ?? scenario.algorithm;
    const label = typeof family === 'string' ? familyName(family) : text('resultUnavailable');
    const details = element('details', null, 'scenario');
    details.dataset.family = family;
    details.open = expanded.has(String(family));
    const summary = element('summary', label);
    const checks = Array.isArray(scenario.checks) ? scenario.checks : [];
    const total = checks.length ? `${number(checks.filter(check => check.passed === true).length)} / ${number(checks.length)}` : '';
    const verdict = [statusText(scenario.status), total].filter(Boolean).join(' · ');
    if (verdict) summary.appendChild(element('span', verdict));
    details.appendChild(summary);
    if (checks.length) details.appendChild(checkList(checks));
    const description = state.language === 'fr' ? scenario.restoration_fr ?? scenario.restoration : scenario.restoration;
    if (typeof description === 'string') details.appendChild(element('p', `${text('restoration')} · ${statusText(description)}`));
    const surviving = scenario.details?.remaining;
    if (Array.isArray(surviving) && surviving.length) {
      const labels = surviving.map(familyName).join(' · ');
      details.appendChild(element('p', `${text('remaining')} · ${labels}`, 'scenario-detail'));
    }
    if (typeof scenario.details?.mode === 'string' && scenario.details.mode.startsWith('disposable test key')) {
      details.appendChild(element('p', text('residentFixture'), 'scenario-detail'));
    }
    return details;
  });
  container.replaceChildren(...parts);
  set('evidence-note', text(state.evidenceFailed ? 'evidenceFailed' : 'noEvidence'));
  byId('evidence-note').hidden = parts.length > 0;
  byId('run-experiment').disabled = state.experimentBusy;
  renderFeedback('experiment-feedback', state.experimentFeedback);
}

function renderRegeneration() {
  const scenarios = Array.isArray(state.regeneration?.scenarios) ? state.regeneration.scenarios : [];
  const parts = scenarios.map(item => {
    const row = element('article', null, 'scenario');
    const sequence = item.sequence.map(familyName).join(' → ');
    const passed = Array.isArray(item.checks) ? item.checks.filter(check => check.passed === true).length : 0;
    row.append(
      element('strong', sequence),
      element('p', [text(item.status === 'passed' ? 'pass' : 'fail'),
                    `${number(passed)} / ${number(item.checks?.length)}`,
                    `${text('height')} ${number(item.height)}`].join(' · '), 'scenario-detail'),
    );
    return row;
  });
  byId('regeneration-results').replaceChildren(...parts);
  set('regeneration-note', text(parts.length ? 'quantumReserveOpen' : 'regenerationEmpty'));
}

function renderResearch() {
  const result = byId('research-result');
  const proposal = state.research?.proposal;
  const checks = state.research?.verification?.checks;
  const parts = [];
  if (proposal) {
    const title = state.language === 'fr' ? proposal.title_fr ?? proposal.title : proposal.title;
    const outcomes = {
      'verified in a bounded model': 'modelQualified',
      'Review-ready within the finite model': 'modelReviewReady',
      'blocked by a bounded-model counterexample': 'modelBlocked',
    };
    const outcome = Object.hasOwn(outcomes, proposal.qualification) ? outcomes[proposal.qualification] : 'modelGovernance';
    parts.push(element('p', title, 'proposal-title'), element('p', text(outcome), 'muted'));
    const restoration = state.language === 'fr' ? proposal.restoration_fr ?? proposal.restoration : proposal.restoration;
    if (typeof restoration === 'string') parts.push(element('p', restoration, 'muted'));
    const advice = state.language === 'fr' ? proposal.recommendation_fr ?? proposal.recommendation : proposal.recommendation;
    const recommendations = element('ol', null, 'proposal-list');
    for (const item of Array.isArray(advice) ? advice : []) recommendations.appendChild(element('li', item));
    if (recommendations.children.length) {
      const disclosure = element('details', null, 'scenario');
      disclosure.append(element('summary', text('researchProposal')), recommendations);
      parts.push(disclosure);
    }
    const sources = element('ol', null, 'source-list');
    for (const source of Array.isArray(proposal.sources) ? proposal.sources : []) {
      let url;
      try { url = new URL(source.url); } catch { continue; }
      if (url.protocol !== 'https:' || url.username || url.password) continue;
      const link = element('a', source.title);
      link.href = url.href;
      link.rel = 'noreferrer noopener';
      link.target = '_blank';
      const item = element('li');
      item.appendChild(link);
      sources.appendChild(item);
    }
    if (sources.children.length) {
      const disclosure = element('details', null, 'scenario');
      disclosure.append(element('summary', text('researchSources')), sources);
      parts.push(disclosure);
    }
  }
  if (Array.isArray(checks) && checks.length) {
    const disclosure = element('details', null, 'scenario');
    const passed = checks.filter(check => check.passed === true).length;
    const heading = element('summary', text('researchEvidence'));
    heading.appendChild(element('span', `${number(passed)} / ${number(checks.length)}`));
    disclosure.append(heading, checkList(checks));
    parts.push(disclosure);
  }
  result.replaceChildren(...parts);
  result.hidden = parts.length === 0;
  byId('research-note').hidden = Boolean(proposal);
  set('research-note', text(state.research ? 'proposalPending' : 'noResearch'));
  byId('run-research').disabled = state.researchBusy;
  renderFeedback('research-feedback', state.researchFeedback);
}

function renderBlocks() {
  const container = byId('blocks');
  const expanded = new Set([...container.querySelectorAll('details[open]')].map(item => item.dataset.height));
  const rows = state.blocks.slice(-8).reverse().map(entry => {
    const block = entry.body ?? entry.block ?? entry;
    const transactions = Array.isArray(block.transactions) ? block.transactions : block.transaction ? [block.transaction] : [];
    const bodies = transactions.map(transaction => transaction.body ?? transaction);
    const heading = element('summary');
    heading.appendChild(element('strong', `#${number(block.height)}`));
    if (bodies.length === 1) {
      const kind = bodies[0].kind;
      heading.appendChild(element('span', text(transactionLabels.get(kind) ?? kind)));
    } else {
      const summary = bodies.length ? `${text('blockTransactions')} · ${number(bodies.length)}` : text('blockEmpty');
      heading.appendChild(element('span', summary));
    }
    const details = element('details');
    details.dataset.height = block.height;
    details.open = expanded.has(String(block.height));
    details.appendChild(heading);
    if (Number.isSafeInteger(block.epoch)) details.appendChild(element('p', `${text('policy')} · ${number(block.epoch)}`, 'mono'));
    const hash = entry.hash ?? entry.block_id ?? block.hash ?? block.id;
    if (typeof hash === 'string') details.appendChild(element('p', `${text('hashLabel')} · ${hash}`, 'mono'));
    for (const tx of bodies) {
      const payload = tx.payload ?? tx;
      const sender = tx.actor ? `${text('sender')} · ${tx.actor}` : '';
      const recipient = payload.to ? `${text('recipient')} · ${payload.to}` : '';
      const displayAmount = number(tx.display_amount ?? payload.amount);
      const amount = displayAmount !== '—' ? `${text('amount')} · ${displayAmount}` : '';
      const overview = [sender, recipient, amount].filter(Boolean).join(' · ');
      if (overview) details.appendChild(element('p', overview, 'mono'));
    }
    const item = element('li');
    item.appendChild(details);
    return item;
  });
  container.replaceChildren(...rows);
  set('block-note', text(state.blocksFailed ? 'blocksFailed' : 'noBlocks'));
  byId('block-note').hidden = rows.length > 0;
}

function setLanguage(language) {
  if (!Object.hasOwn(phrases, language)) return;
  state.language = language;
  document.documentElement.lang = language;
  document.title = `CRYPTOGENESIS Ω · ${text('genesis')}`;
  for (const target of document.querySelectorAll('[data-text]')) target.textContent = text(target.dataset.text);
  for (const target of document.querySelectorAll('[data-label]')) target.setAttribute('aria-label', text(target.dataset.label));
  for (const button of document.querySelectorAll('[data-language]')) button.setAttribute('aria-pressed', String(button.dataset.language === language));
  try { localStorage.setItem('cryptogenesis-language', language); } catch { /* Storage may be disabled. */ }
  renderNetwork();
  renderWallet();
  renderFeedback('wallet-feedback', state.walletFeedback);
  renderEvidence();
  renderRegeneration();
  renderBlocks();
  renderResearch();
}

async function request(path, options = {}, timeout = 8000) {
  const response = await fetch(path, {
    ...options,
    credentials: 'same-origin',
    cache: 'no-store',
    signal: AbortSignal.timeout(timeout),
  });
  if (response.status === 404 && ['/api/evidence', '/api/research', '/api/regeneration'].includes(path)) return null;
  const data = await response.json();
  if (!response.ok || data?.ok === false) {
    const failure = new Error('request failed');
    failure.details = data;
    throw failure;
  }
  return data;
}

async function refreshLive() {
  if (state.refreshing) return;
  state.refreshing = true;
  const previous = state.live;
  try {
    const next = await request('/api/live');
    state.live = next;
    state.connectionFailed = false;
    if (Object.hasOwn(next, 'wallet')) state.wallet = walletFrom(next.wallet);
  } catch {
    state.live = null;
    state.connectionFailed = true;
  } finally {
    state.refreshing = false;
    if (state.live !== null && JSON.stringify(previous) !== JSON.stringify(state.live)) {
      const previousHeight = Math.max(0, ...(previous?.nodes ?? []).map(node => node.height ?? 0));
      const height = trustedSnapshot().latest?.height ?? 0;
      if (height > previousHeight) void refreshBlocks();
    }
    if (!state.live || JSON.stringify(previous) !== JSON.stringify(state.live)) renderNetwork();
    renderWallet();
  }
}

async function refreshEvidence() {
  try {
    state.evidence = await request('/api/evidence');
    state.evidenceFailed = false;
  } catch {
    state.evidenceFailed = true;
  }
  renderEvidence();
}

async function refreshRegeneration() {
  try {
    state.regeneration = await request('/api/regeneration');
  } catch {
    state.regeneration = null;
  }
  renderRegeneration();
}

async function refreshBlocks() {
  try {
    const result = await request('/api/blocks');
    const blocks = Array.isArray(result) ? result : result?.blocks;
    state.blocks = Array.isArray(blocks) ? blocks : [];
    state.blocksFailed = false;
  } catch {
    state.blocks = [];
    state.blocksFailed = true;
  }
  renderBlocks();
}

async function refreshResearch() {
  try {
    state.research = await request('/api/research');
  } catch {
    state.research = null;
  }
  renderResearch();
}

async function postAction(action, fields = {}) {
  const isExperiment = action === 'catastrophe';
  const isResearch = action === 'research';
  const busy = isExperiment ? 'experimentBusy' : isResearch ? 'researchBusy' : 'walletBusy';
  const feedback = isExperiment ? 'experimentFeedback' : isResearch ? 'researchFeedback' : 'walletFeedback';
  const render = () => {
    if (isExperiment) renderEvidence();
    else if (isResearch) renderResearch();
    else {
      renderWallet();
      renderFeedback('wallet-feedback', state.walletFeedback);
    }
  };
  if (state[busy]) return false;
  state[busy] = true;
  state[feedback] = { key: isExperiment ? 'experimentPending' : 'pending' };
  render();
  try {
    const data = await request('/api/action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, ...fields }),
    }, isExperiment ? 240000 : 40000);
    if (Object.hasOwn(data, 'wallet')) state.wallet = walletFrom(data.wallet);
    const experimentFailed = isExperiment && data.status === 'failed';
    state[feedback] = { key: experimentFailed ? 'experimentFailed' : completion[action], error: experimentFailed };
    if (isExperiment) await refreshEvidence();
    else if (isResearch) await refreshResearch();
    else await refreshLive();
    return true;
  } catch (error) {
    const data = error.details;
    state[feedback] = { error: true, key: 'requestFailed', en: data?.message ?? data?.error, fr: data?.message_fr ?? data?.error_fr };
    if (!isExperiment && !isResearch) await refreshLive();
    return false;
  } finally {
    state[busy] = false;
    render();
  }
}

for (const button of document.querySelectorAll('[data-language]')) button.addEventListener('click', () => setLanguage(button.dataset.language));
for (const [id, action] of [
  ['create-wallet', 'wallet'], ['request-assets', 'faucet'], ['prepare-recovery', 'prepare-recovery'],
  ['recover-wallet', 'recover'], ['retry-pending', 'retry-pending'], ['run-experiment', 'catastrophe'],
  ['run-research', 'research'],
]) byId(id).addEventListener('click', () => void postAction(action));
byId('transfer-form').addEventListener('submit', async event => {
  event.preventDefault();
  const to = byId('recipient').value.trim();
  const amountField = byId('amount');
  const input = amountField.value;
  if (!to || !/^[0-9]{1,19}$/.test(input)) return;
  const amount = BigInt(input);
  if (amount < 1n || amount > maxAmount) {
    amountField.setCustomValidity(text('amountRange'));
    amountField.reportValidity();
    return;
  }
  const wireAmount = amount <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(amount) : amount.toString();
  if (await postAction('transfer', { to, amount: wireAmount })) byId('transfer-form').reset();
});
byId('amount').addEventListener('input', event => event.target.setCustomValidity(''));
let language = 'en';
try {
  language = new URL(location.href).searchParams.get('lang') ?? localStorage.getItem('cryptogenesis-language') ?? 'en';
} catch { /* The console can run without browser storage. */ }
setLanguage(language === 'fr' ? 'fr' : 'en');
void Promise.all([refreshLive(), refreshEvidence(), refreshRegeneration(), refreshBlocks(), refreshResearch()]);
window.setInterval(() => {
  if (!state.experimentBusy && !state.walletBusy && !state.researchBusy) void refreshLive();
}, 6000);
