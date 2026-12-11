'use strict';

const copy = {
  en: {
    skip: 'Skip to the ceremony', switch: 'Afficher en français', checking: 'Verifying the enrolled founding package',
    tagline: 'The birth of a sovereign economy', footer: 'Protected founding session', decisions: 'Founding decisions',
    record: 'Founding record', opening: 'Native SOV opening state', allocation: 'Allocation', constitution: 'Constitution',
    bootstrap: 'Genesis ceremony', initiate: 'INITIATE GENESIS ∞', ceremonyId: 'Ceremony ID',
    downloadEnrollment: 'Download enrollment request',
    browserAccess: 'Browser access', browserRequest: 'Download public-opening request',
    browserSignature: 'Signed public-opening receipt', browserProfile: 'Download the SOV browser profile',
    browserPending: 'Send the request to the enrolled Founder signer and return its detached public-opening receipt.',
    browserReady: 'Browser opening verified. Distribute the profile and its pin through independent authenticated channels.',
    browserHeld: 'Browser opening is held. The operator can inspect the retained commissioning and opening records.',
    browserPin: 'Independently retained profile pin',
    uninitialized: 'The First Block Ω', uninitializedDetail: 'Open the protected ceremony to prepare the founding record.',
    uninitializedHelp: 'Starting creates a private ceremony. Each consent and authorization is a separate protected decision.',
    softwareRelease: 'Software release', initiation: 'Ready to initiate Genesis', genesisComplete: 'Genesis complete',
    go: 'GO · Verified', pending: 'Pending', started: 'Initiated',
    enrolling: 'Founding enrollment', enrollingDetail: 'The operations team is enrolling the opening roles.',
    enrollingHelp: 'The system will assemble the proposed Genesis from the public records returned by the enrolled custodians and operators.',
    awaiting_stage: 'Genesis draft assembled', awaiting_stageDetail: 'Independent Genesis review and protected staging are pending.',
    awaiting_stageHelp: 'The review covers the proposed opening balances, Constitution, continuity charter and validator topology.',
    awaiting_release: 'Official software verification pending',
    awaiting_releaseDetail: 'The protected session is waiting for the exact immutable software release.',
    awaiting_releaseHelp: 'Enrollment can continue while the operations team verifies the signed distribution.',
    awaiting_review: 'Independent acceptance in progress', awaiting_reviewDetail: 'The operations team is collecting the authenticated founding evidence.',
    awaiting_reviewHelp: 'The decision screen opens after the independent signatures and enrollment records verify.',
    authorization_closed: 'Authorization window closed', authorization_closedDetail: 'The operations team must verify the current authorization.',
    authorization_closedHelp: 'Your ceremony is retained. The system checks the authorized records before it advances.',
    draftChain: 'Proposed SOV chain', draftSupply: 'Proposed opening supply',
    founder: 'Permanent Founder Authority', reserves: 'Institutional reserve mandates', receipts: 'Founding receipts',
    package: 'Software, validators and witnesses', download: 'Download signing request',
    signature: 'Signed receipt from the enrolled signer', verify: 'Verify signed receipt',
    confirm: 'Confirm sealed Genesis review', refresh: 'Verify founding progress',
    ready: 'Protected founding decisions', commissioned: 'Publication and native commissioning verified', held: 'Founding held',
    awaiting_publication: 'Founder decisions authenticated · Publication pending',
    awaiting_commissioning: 'Immutable release verified · First-block witnessing pending',
    readyDetail: 'Review the founding record and follow the protected steps in order.',
    awaiting_publicationDetail: 'The signed release advances through the protected publication workflow.',
    awaiting_commissioningDetail: 'The production operators and independent witnesses complete commissioning.',
    commissionedDetail: 'The published software and independently witnessed native SOV first block are verified. Public opening proceeds through the authenticated founding decision.',
    noSession: 'Open the protected session prepared by the enrolled operator.',
    unavailable: 'The protected session could not be verified. The operator can resume from the retained receipts.',
    badFile: 'Choose the JSON receipt returned by the enrolled signer for this step.',
    receiptRejected: 'The receipt could not be verified. Check the selected decision and enrolled signer.',
    noRelease: 'The official immutable release is still pending.', done: 'Verified',
    precision: '9 decimal places · Zero issuance after Genesis',
    founder_consent: 'Constitutional Founder consent', personal_consent: 'Personal custody consent',
    sealed_review: 'Sealed Genesis review', continuity_adoption: 'Continuity adoption',
    constitution_adoption: 'Constitutional adoption', founder_activation: 'Financial activation authorization',
    founder_consentHelp: 'Use the enrolled constitutional Founder signer to consent to these exact Genesis terms.',
    personal_consentHelp: 'Use the separate personal account signer to consent to custody of the Founder’s opening allocation.',
    sealed_reviewHelp: 'Review the sealed chain identity, opening balances and enrolled validator commitments in the founding record.',
    continuity_adoptionHelp: 'Read the exact DYNASTY ∞ charter and sign the protected decision that adopts it for this Genesis.',
    constitution_adoptionHelp: 'Read the exact Constitution and sign the protected decision that adopts it for this Genesis.',
    founder_activationHelp: 'Sign the separate authorization covering native SOV financial operation on this exact chain and topology. Operators use the verified distribution and authorized Genesis package.',
    signerHelp: 'Use your enrolled signing device, then return its signed JSON receipt here.',
    'frontier-reserve': 'FRONTIER reserve', 'network-security': 'Network security',
    ecosystem: 'Ecosystem', treasury: 'Treasury', founderAllocation: 'Founder’s personal account',
    identity: 'Constitutional office', authorityPolicy: 'Authority policy', source: 'Source commit', tree: 'Git tree',
    chain: 'Native SOV chain', test: 'Separate TEST chain', root: 'Genesis state root', topology: 'Enrolled topology',
    validators: 'Enrolled validator seats', witnesses: 'Enrolled observer certificates', stage: 'Protected staging run',
    independent: 'Independent founding review', genesisReview: 'Independent Genesis review', release: 'Official release',
    manifest: 'Downloaded manifest SHA-256', published: 'Published',
    deadline: 'Founding approval expires', openingPin: 'Opening witness policy', currentPin: 'Continuing witness policy',
    firstBlock: 'Independently witnessed first block', witnessed: 'Opening witnessed', height: 'Witnessed height',
    certifiedState: 'Witnessed state root', approval: 'Founding approval', mandate: 'Mandate commitment', purpose: 'Purpose',
    recipients: 'Authorized recipients', none: 'None', perPayment: 'Maximum per payment', limit: 'Mandate total limit',
    heights: 'Valid block heights', evidenceNames: {
      security: 'Security', operators: 'Operators', hardware: 'Hardware and custody', recovery: 'Recovery', legal: 'Legal',
      'founder-authority': 'Founder Authority', 'reserve-mandates': 'Reserve mandates',
      'founder-continuity': 'Founder continuity', economics: 'Economics',
    },
  },
  fr: {
    skip: 'Aller à la cérémonie', switch: 'Switch to English', checking: 'Vérification du dossier de fondation authentifié',
    tagline: 'La naissance d’une économie souveraine', footer: 'Séance de fondation protégée', decisions: 'Décisions de fondation',
    record: 'Dossier de fondation', opening: 'État initial du SOV natif', allocation: 'Dotation', constitution: 'Constitution',
    bootstrap: 'Cérémonie de la Genèse', initiate: 'INITIER LA GENÈSE ∞', ceremonyId: 'Identifiant de la cérémonie',
    downloadEnrollment: 'Télécharger la demande d’inscription',
    browserAccess: 'Accès par navigateur', browserRequest: 'Télécharger la demande d’ouverture publique',
    browserSignature: 'Reçu d’ouverture publique signé', browserProfile: 'Télécharger le profil Web SOV',
    browserPending: 'Transmettez la demande au signataire fondateur inscrit, puis importez son reçu d’ouverture publique.',
    browserReady: 'L’ouverture Web est vérifiée. Diffusez le profil et son empreinte par des canaux authentifiés indépendants.',
    browserHeld: 'L’ouverture Web est suspendue. L’opérateur peut examiner les preuves de mise en service et d’ouverture conservées.',
    browserPin: 'Empreinte du profil conservée indépendamment',
    uninitialized: 'Le premier bloc Ω', uninitializedDetail: 'Ouvrez la séance protégée pour préparer le dossier de fondation.',
    uninitializedHelp: 'Cette action ouvre une séance privée. Chaque consentement et chaque autorisation fait l’objet d’une décision protégée distincte.',
    softwareRelease: 'Publication du logiciel', initiation: 'Prêt à initier la Genèse', genesisComplete: 'Genèse achevée',
    go: 'FEU VERT · Vérifié', pending: 'En attente', started: 'Initiée',
    enrolling: 'Inscription des participants', enrollingDetail: 'L’équipe des opérations inscrit les titulaires des rôles de fondation.',
    enrollingHelp: 'Le système assemblera le projet de Genèse à partir des données publiques des dépositaires et des opérateurs habilités.',
    awaiting_stage: 'Projet de Genèse assemblé', awaiting_stageDetail: 'L’examen indépendant et la préparation protégée de la version sont en attente.',
    awaiting_stageHelp: 'L’examen porte sur les soldes initiaux proposés, la Constitution, la charte de continuité et le réseau de validation.',
    awaiting_release: 'Vérification du logiciel officiel en attente',
    awaiting_releaseDetail: 'La séance protégée attend la version immuable exacte.',
    awaiting_releaseHelp: 'Les inscriptions peuvent se poursuivre pendant que l’équipe vérifie la distribution signée.',
    awaiting_review: 'Acceptation indépendante en cours', awaiting_reviewDetail: 'L’équipe des opérations réunit les preuves de fondation authentifiées.',
    awaiting_reviewHelp: 'Les décisions s’afficheront après vérification des signatures indépendantes et des inscriptions.',
    authorization_closed: 'Période d’autorisation fermée', authorization_closedDetail: 'L’équipe des opérations doit vérifier les autorisations en vigueur.',
    authorization_closedHelp: 'Votre dossier est conservé. Le système vérifie les autorisations avant de poursuivre.',
    draftChain: 'Chaîne SOV proposée', draftSupply: 'Masse monétaire initiale proposée',
    founder: 'Autorité constitutionnelle permanente de la fondation', reserves: 'Mandats des réserves institutionnelles',
    receipts: 'Preuves de fondation', package: 'Logiciels, validateurs et témoins', download: 'Télécharger la demande de signature',
    signature: 'Reçu signé par le signataire enregistré', verify: 'Vérifier le reçu signé',
    confirm: 'Confirmer l’examen de la Genèse scellée', refresh: 'Vérifier l’avancement de la fondation',
    ready: 'Décisions de fondation protégées', commissioned: 'Publication et mise en service native vérifiées', held: 'Fondation en attente',
    awaiting_publication: 'Décisions du Fondateur authentifiées · Publication en attente',
    awaiting_commissioning: 'Version immuable vérifiée · Attestation du premier bloc en attente',
    readyDetail: 'Consultez le dossier de fondation, puis suivez les étapes protégées dans l’ordre.',
    awaiting_publicationDetail: 'La version signée suit le processus protégé de publication.',
    awaiting_commissioningDetail: 'Les opérateurs du réseau et les témoins indépendants terminent la mise en service.',
    commissionedDetail: 'Les logiciels publiés et le premier bloc de SOV natif attesté indépendamment sont vérifiés. L’ouverture au public relève de la décision de fondation authentifiée.',
    noSession: 'Ouvrez la séance protégée préparée par l’opérateur habilité.',
    unavailable: 'La séance protégée n’a pu être vérifiée. L’opérateur peut reprendre à partir des reçus conservés.',
    badFile: 'Choisissez le reçu JSON retourné par le signataire enregistré pour cette étape.',
    receiptRejected: 'Le reçu n’a pu être vérifié. Vérifiez la décision sélectionnée et le signataire enregistré.',
    noRelease: 'La publication de la version officielle immuable reste en attente.', done: 'Vérifié',
    precision: '9 décimales · Aucune émission après la Genèse',
    founder_consent: 'Consentement constitutionnel du Fondateur', personal_consent: 'Consentement relatif à la garde personnelle',
    sealed_review: 'Examen de la Genèse scellée', continuity_adoption: 'Adoption de la continuité',
    constitution_adoption: 'Adoption de la Constitution', founder_activation: 'Autorisation d’activation financière',
    founder_consentHelp: 'Utilisez le dispositif constitutionnel enregistré du Fondateur pour consentir aux conditions de cette Genèse.',
    personal_consentHelp: 'Utilisez le dispositif distinct du compte personnel pour consentir à la garde de la dotation initiale du Fondateur.',
    sealed_reviewHelp: 'Vérifiez l’identité de la chaîne scellée, les soldes initiaux et les engagements des validateurs dans le dossier.',
    continuity_adoptionHelp: 'Lisez la charte exacte de DYNASTY ∞ et signez la décision protégée qui l’adopte pour cette Genèse.',
    constitution_adoptionHelp: 'Lisez la Constitution exacte et signez la décision protégée qui l’adopte pour cette Genèse.',
    founder_activationHelp: 'Signez l’autorisation distincte des opérations financières en SOV natif sur cette chaîne et cette topologie. Les opérateurs utilisent la distribution vérifiée et le dossier de Genèse autorisé.',
    signerHelp: 'Utilisez le dispositif de signature enregistré, puis déposez ici son reçu JSON signé.',
    'frontier-reserve': 'Réserve FRONTIER', 'network-security': 'Sécurité du réseau',
    ecosystem: 'Écosystème', treasury: 'Trésorerie', founderAllocation: 'Compte personnel du Fondateur',
    identity: 'Fonction constitutionnelle', authorityPolicy: 'Politique d’autorité', source: 'Révision source', tree: 'Arbre Git',
    chain: 'Chaîne SOV native', test: 'Chaîne TEST distincte', root: 'Racine d’état de la Genèse', topology: 'Topologie enregistrée',
    validators: 'Sièges de validation enregistrés', witnesses: 'Certificats d’observation enregistrés', stage: 'Exécution de préparation protégée',
    independent: 'Examen indépendant de fondation', genesisReview: 'Examen indépendant de la Genèse', release: 'Version officielle',
    manifest: 'SHA-256 du manifeste téléchargé', published: 'Publication',
    deadline: 'Échéance de l’autorisation de fondation', openingPin: 'Politique du témoin d’ouverture',
    currentPin: 'Politique d’observation continue', firstBlock: 'Premier bloc attesté indépendamment',
    witnessed: 'Attestation d’ouverture', height: 'Hauteur attestée', certifiedState: 'Racine d’état attestée',
    approval: 'Autorisation de fondation', mandate: 'Engagement du mandat', purpose: 'Objet',
    recipients: 'Bénéficiaires autorisés', none: 'Aucun', perPayment: 'Limite par paiement', limit: 'Plafond du mandat',
    heights: 'Hauteurs de bloc applicables', evidenceNames: {
      security: 'Sécurité', operators: 'Opérateurs', hardware: 'Équipement et garde', recovery: 'Reprise', legal: 'Juridique',
      'founder-authority': 'Autorité du Fondateur', 'reserve-mandates': 'Mandats des réserves',
      'founder-continuity': 'Continuité du Fondateur', economics: 'Économie',
    },
  },
};

const bootstrapStates = ['uninitialized', 'enrolling', 'awaiting_stage', 'awaiting_release', 'awaiting_review', 'authorization_closed'];
const steps = ['founder_consent', 'personal_consent', 'sealed_review', 'continuity_adoption',
  'constitution_adoption', 'founder_activation'];
const reserves = ['frontier-reserve', 'network-security', 'ecosystem', 'treasury'];
const byId = (id) => document.getElementById(id);
const initialToken = location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(initialToken)) {
  sessionStorage.setItem('genesis-session', initialToken);
  history.replaceState(null, '', '/');
}
const token = sessionStorage.getItem('genesis-session');
let language = navigator.language.startsWith('fr') ? 'fr' : 'en';
let record;
let fault;
let busy = false;
const words = () => copy[language];
const locale = () => language === 'fr' ? 'fr-CA' : 'en-CA';

function date(unix) {
  return new Intl.DateTimeFormat(locale(), {dateStyle: 'medium', timeStyle: 'long'}).format(new Date(unix * 1000));
}

function sov(atoms) {
  const value = BigInt(atoms);
  const whole = (value / 1_000_000_000n).toLocaleString(locale());
  const fraction = (value % 1_000_000_000n).toString().padStart(9, '0').replace(/0+$/, '');
  return fraction ? whole + (language === 'fr' ? ',' : '.') + fraction : whole;
}

function pairs(element, rows) {
  const children = [];
  for (const [label, value] of rows) {
    if (value === null || value === undefined) continue;
    const title = document.createElement('dt');
    title.textContent = label;
    const data = document.createElement('dd');
    data.textContent = String(value);
    children.push(title, data);
  }
  element.replaceChildren(...children);
}

function allocationLabel(role) {
  return words()[role === 'founder' ? 'founderAllocation' : role] || role;
}

function renderRecord(state) {
  const w = words();
  const info = state.readback;
  const authority = info.founder_authority;
  byId('supply').textContent = sov(info.opening_supply_atoms);
  byId('money').textContent = w.precision;
  byId('constitution').textContent = state.constitution;
  byId('charter').textContent = state.charter;
  const allocations = [...reserves, 'founder'].map((role) => {
    const row = document.createElement('tr');
    row.insertCell().textContent = allocationLabel(role);
    const account = document.createElement('span');
    account.className = 'account';
    account.textContent = authority.allocation_accounts[role];
    row.cells[0].append(account);
    const amount = BigInt(info.allocations_atoms[role]);
    const balance = row.insertCell();
    balance.textContent = sov(amount);
    const share = document.createElement('span');
    share.className = 'account';
    const basisPoints = amount * 10_000n / BigInt(info.opening_supply_atoms);
    share.textContent = new Intl.NumberFormat(locale(), {style: 'percent', minimumFractionDigits: 2})
      .format(Number(basisPoints) / 10_000);
    balance.append(share);
    return row;
  });
  byId('allocations').replaceChildren(...allocations);
  pairs(byId('authority'), [[w.identity, authority.identity], [w.authorityPolicy, authority.policy_commitment],
    ['DYNASTY ∞', authority.continuity_charter]]);
  const mandates = reserves.flatMap((role) => {
    const mandate = info.reserve_mandates[role];
    const title = document.createElement('h4');
    title.textContent = allocationLabel(role);
    const data = document.createElement('dl');
    const terms = mandate.terms;
    pairs(data, [[w.mandate, mandate.id], [w.purpose, terms.purpose], [w.perPayment, sov(terms.per_payment_atoms) + ' SOV'],
      [w.limit, sov(terms.total_atoms) + ' SOV'], [w.recipients, terms.recipients.join(', ') || w.none],
      [w.heights, terms.from_height + '–' + terms.through_height]]);
    return [title, data];
  });
  byId('reserves').replaceChildren(...mandates);
  pairs(byId('package'), [[w.source, state.source], [w.tree, state.tree], [w.chain, info.chain_id],
    [w.test, info.test_chain_id], [w.root, info.genesis_state], [w.topology, info.topology_sha256],
    [w.validators, info.validators], [w.witnesses, info.observer_leaves], [w.stage, state.staging_run],
    [w.independent, state.review.review_id], [w.genesisReview, info.review], [w.deadline, date(state.founding_valid_until)],
    ...Object.entries(state.review.evidence).map(([name, digest]) => [w.evidenceNames[name] || name, digest])]);
  const decision = state.decisions;
  const release = state.publication;
  const observation = state.observation;
  byId('receipts').hidden = !decision && !release && !observation;
  pairs(byId('receipt-record'), [[w.continuity_adoption, decision?.continuity_adoption_id],
    [w.constitution_adoption, decision?.adoption_id], [w.founder_activation, decision?.activation_id],
    [w.release, release?.tag], [w.manifest, release?.manifest_sha256],
    [w.published, release ? date(Date.parse(release.published_at) / 1000) : null],
    [w.firstBlock, observation?.first_block], [w.approval, observation?.approval_id],
    [w.witnessed, observation ? date(observation.opening_witness_time) : null],
    [w.openingPin, observation?.opening_witness_pin], [w.currentPin, observation?.checkpoint_witness_pin],
    [w.height, observation?.checkpoint_height], [w.certifiedState, observation?.checkpoint_state]]);
}

// Navigation only. All authority continues to come from the verified founding session.
const acts = {
  en: ['Arrival', 'Initiation', 'Sovereign identity', 'Monetary origin', 'Dynasty',
       'Constitution', 'Founding authorization', 'Manifestation', 'First block', 'Public opening'],
  fr: ['Arrivée', 'Lancement', 'Identité souveraine', 'Origine monétaire', 'Dynastie',
       'Constitution', 'Autorisation de fondation', 'Manifestation', 'Premier bloc', 'Ouverture publique'],
};

function ceremonyStage(snapshot, error) {
  if (!snapshot || error) return null;
  switch (snapshot.milestone) {
    case 'uninitialized': return snapshot.publication ? 2 : 1;
    case 'enrolling': return 3;
    case 'awaiting_review':
    case 'awaiting_release':
    case 'awaiting_stage': return 4;
    case 'ready':
      return ({founder_consent: 3, personal_consent: 3, sealed_review: 4,
        continuity_adoption: 5, constitution_adoption: 6, founder_activation: 7})[snapshot.step] || null;
    case 'awaiting_publication': return 8;
    case 'awaiting_commissioning': return 9;
    case 'commissioned': return snapshot.observation ? 10 : null;
    default: return null;
  }
}

function actRows(snapshot, error, lang) {
  const stage = ceremonyStage(snapshot, error);
  if (!stage) return [];
  const fr = lang === 'fr';
  const label = fr ? 'Acte' : 'Act';
  const opening = snapshot.browser_access;
  const rows = [[label + ' ' + stage + ' / 10', acts[lang][stage - 1]]];
  if (stage === 10) {
    rows.push([fr ? 'Accès du navigateur' : 'Browser access',
      opening?.profile && !opening.held ? copy[lang].browserReady :
        (opening?.request && !opening.held ? copy[lang].browserPending : copy[lang].browserHeld)]);
  }
  return rows;
}

function render() {
  const w = words();
  document.documentElement.lang = locale();
  byId('language').textContent = language === 'en' ? 'FR' : 'EN';
  byId('language').lang = language === 'en' ? 'fr' : 'en';
  byId('language').setAttribute('aria-label', w.switch);
  for (const element of document.querySelectorAll('[data-copy]')) element.textContent = w[element.dataset.copy];
  const state = record?.milestone;
  byId('status').textContent = (fault && fault !== 'noRelease' ? w.held : w[state]) || w.checking;
  const problem = fault ? (w[fault] || w.unavailable) : '';
  byId('status-detail').textContent = problem || w[state + 'Detail'] || '';
  byId('status').parentElement.dataset.error = String(Boolean(fault));
  byId('lifecycle').hidden = !record;
  const released = Boolean(record?.publication);
  pairs(byId('lifecycle'), [
    ...actRows(record, fault, language),
    [w.softwareRelease, released ? w.go : w.pending],
    [w.initiation, state === 'uninitialized' ? (released ? w.go : w.pending) : w.started],
    [w.genesisComplete, record?.observation ? w.go : w.pending],
  ]);
  const bootstrapping = bootstrapStates.includes(state);
  byId('bootstrap').hidden = !bootstrapping;
  byId('workspace').hidden = !record || bootstrapping;
  if (bootstrapping) {
    byId('bootstrap-detail').textContent = w[state + 'Help'];
    byId('initiate').hidden = state !== 'uninitialized';
    byId('download-enrollment').hidden = !record.enrollment_request;
    pairs(byId('bootstrap-record'), [[w.ceremonyId, record.ceremony], [w.source, record.source], [w.tree, record.tree],
      [w.release, record.publication?.tag], [w.manifest, record.publication?.manifest_sha256],
      [w.draftChain, record.draft?.chain_id],
      [w.draftSupply, record.draft ? sov(record.draft.opening_supply_atoms) + ' SOV' : null]]);
    return;
  }
  if (!record) return;

  const active = record.step;
  const items = steps.map((step) => {
    const item = document.createElement('li');
    item.textContent = w[step];
    if (step === active) item.setAttribute('aria-current', 'step');
    if (record.completed.includes(step)) {
      item.dataset.done = 'true';
      const tag = document.createElement('span');
      tag.className = 'step-state';
      tag.textContent = '· ' + w.done;
      item.append(tag);
    }
    return item;
  });
  byId('steps').replaceChildren(...items);
  byId('action').hidden = !active;
  byId('action-title').textContent = w[active] || '';
  byId('action-copy').textContent = active ? w[active + 'Help'] + (record.request ? ' ' + w.signerHelp : '') : '';
  byId('signed-actions').hidden = !record.request;
  byId('acknowledge').hidden = active !== 'sealed_review';
  byId('refresh').hidden = Boolean(active) || state === 'commissioned';
  const browser = record.browser_access;
  byId('browser-access').hidden = !browser;
  byId('browser-access-status').textContent = browser?.held ? w.browserHeld :
    browser?.profile ? w.browserReady : w.browserPending;
  byId('download-browser-request').hidden = !browser?.request;
  byId('browser-receipt-form').hidden = !browser?.request;
  byId('download-browser-profile').hidden = !browser?.profile;
  pairs(byId('browser-access-pin'), [[w.browserPin, browser?.pin]]);
  renderRecord(record);
}

async function request(path, payload = {}, automatic = false) {
  if (busy) return;
  const previous = record?.step;
  busy = true;
  const actions = automatic ? [] : [...document.querySelectorAll('#workspace button, #receipt, #browser-receipt, #initiate')];
  actions.forEach((node) => { node.disabled = true; });
  try {
    const response = await fetch('/api/' + path, {
      method: 'POST', cache: 'no-store', credentials: 'omit',
      headers: {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token},
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(path === 'receipt' && response.status === 400 ? 'receiptRejected' : 'unavailable');
    record = await response.json();
    fault = path === 'refresh' && !automatic && !record.publication ? 'noRelease' : null;
    if (path === 'receipt') {
      byId('receipt-form').reset();
      byId('browser-receipt-form').reset();
    }
  } catch (error) {
    fault = error.message === 'receiptRejected' ? 'receiptRejected' : 'unavailable';
  } finally {
    busy = false;
    actions.forEach((node) => { node.disabled = false; });
    render();
    if (record?.step && record.step !== previous && path === 'receipt') byId('action-title').focus();
  }
}

byId('language').addEventListener('click', () => {
  language = language === 'en' ? 'fr' : 'en';
  render();
});
function downloadJson(filename, json) {
  if (!json) return;
  const url = URL.createObjectURL(new Blob([json], {type: 'application/json'}));
  const download = document.createElement('a');
  download.href = url;
  download.download = filename;
  download.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

byId('download').addEventListener('click', () => {
  if (record?.request) downloadJson('sovereign-' + record.step.replaceAll('_', '-') + '-request.json', record.request);
});
byId('download-enrollment').addEventListener('click', () => {
  downloadJson('sovereign-genesis-enrollment-request.json', record?.enrollment_request);
});
byId('download-browser-request').addEventListener('click', () => {
  downloadJson('sovereign-browser-opening-request.json', record?.browser_access?.request);
});
byId('download-browser-profile').addEventListener('click', () => {
  downloadJson('sovereign-sov-browser-profile.json', record?.browser_access?.profile);
});
async function uploadReceipt(input, step) {
  const file = byId(input).files[0];
  if (!file || !step || busy) return;
  let evidence;
  try {
    if (file.size > 256 * 1024) throw new Error('badFile');
    evidence = await file.text();
  } catch {
    fault = 'badFile';
    render();
    return;
  }
  await request('receipt', {step, evidence});
}
byId('receipt-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  await uploadReceipt('receipt', record?.step);
});
byId('browser-receipt-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  await uploadReceipt('browser-receipt', 'browser_public_opening');
});
byId('acknowledge').addEventListener('click', () => request('receipt', {
  step: 'sealed_review', evidence: JSON.stringify({review: record.readback.review}),
}));
byId('refresh').addEventListener('click', () => request('refresh'));
byId('initiate').addEventListener('click', () => request('initiate'));
if (token) {
  request('state');
  setInterval(() => {
    const state = record?.milestone;
    if (state === 'awaiting_publication') request('refresh', {}, true);
    if (state === 'ready' || state === 'awaiting_commissioning' || bootstrapStates.includes(state)) {
      request('state', {}, true);
    }
  }, 8000);
}
else { fault = 'noSession'; render(); }
