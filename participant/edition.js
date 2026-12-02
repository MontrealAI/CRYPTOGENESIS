"use strict";

const copy = {
  en: {
    skip:"Skip to content", edition:"Research edition", navExplorer:"Explorer", navWallet:"Wallet",
    navOperate:"Operate", navReview:"Reproduce", historical:"Certified archive · Valueless research network",
    explorerTitle:"Follow ownership through two retirements.",
    explorerIntro:"Two signature families were modeled as unavailable for signing in this rehearsal. Compare account balances, enrolled defenses and validator votes before and after each retirement.",
    historyTitle:"Block explorer", selectLabel:"Block", ownershipHeading:"Ownership", accountHeading:"Account",
    balanceHeading:"Balance", versionHeading:"Policy version", consensusHeading:"Finality",
    detailsHeading:"Inspect the certified commitments", watchOnly:"Offline · Unsigned requests",
    walletTitle:"Prepare a test transfer.", walletIntro:"Use the last recorded state to prepare a transfer for independent review. Only public account data is used. The archived network cannot receive funds or submissions.",
    requestHeading:"Transfer request", fromLabel:"From account", toLabel:"To account",
    amountLabel:"Whole valueless units", preview:"Review request", download:"Download unsigned JSON",
    localWalletHeading:"Try a live local wallet", localWalletText:"In a terminal at the release root, start the separate four-validator GENESIS network on your computer. Linux or macOS requires Python 3.12+, OpenSSL 3.5+ with ML-DSA and SLH-DSA, libsodium and Make.",
    walletSteps:"Open the console, create a disposable wallet, claim 100 test units and send one to bob. The console shows the finalized balance and block.",
    openWallet:"Open my local wallet", localStop:"Keep the service on loopback. Press Ctrl+C in its terminal to stop. Its credentials and signing journals stay in runs/operator.",
    operationKicker:"Operator desk · Valueless profiles", operateTitle:"Run your own rehearsal.",
    operateIntro:"Start on one computer. The GENESIS demo and the native post-quantum migration use different profiles and have separate prerequisites.",
    demoHeading:"First local chain", demoText:"From the release root on Linux or macOS, run these commands in order. Use Python 3.12+, OpenSSL 3.5+ with the required signature algorithms and libsodium. Choose a new directory.",
    demoExpected:"The doctor exercises the installed signatures. The demo starts four loopback validators and closes them after the run. The last command replays the resulting public history.",
    assignHeading:"Prepare an independent deployment", assignText:"Before starting a role on an authorized host, record the following assignments and check the public topology against the independent pins.",
    serviceDoc:"Open the operator instructions", migrationHeading:"Run the native post-quantum migration",
    migrationText:"On a qualified Linux x86-64 host, stage the pinned SQIsign and FAEST inputs and the reserve build tools. This experiment starts four native peers, submits signed changes, and exports the monitored head. A new run creates fresh keys and commitments.",
    migrationDoc:"Native migration commands and requirements", reviewKicker:"Reproduction desk · Public verification",
    reviewTitle:"Rebuild the evidence.", reviewIntro:"Replay both certificate layers, compare the generated explorer data byte for byte and check an offline wallet request against the same history.",
    replayHeading:"Replay the included view", replayText:"The participant ZIP includes the original governed-four certificates under evidence/chains. For a source-only checkout, extract CRYPTOGENESIS-EMERGENCE-EVIDENCE.zip into evidence. At the release root, run the commands in the order shown. These archive pins reproduce a historical exercise. Operational recovery needs pins from separately trusted operators.",
    sources:"Prepare the pinned verifier source archives on a supported Linux machine. Set SQISIGN_ARCHIVE and FAEST_ARCHIVE to their local paths. Set CMAKE_ROOT if the build needs a staged CMake installation.",
    reserveDoc:"Get verifier source identities and prerequisites", reviewRequest:"Save an unsigned request from the wallet as unsigned-transfer.json. In the same shell, the independent verifier checks the exact head, nonce, policy, recipient, amount and expiry.",
    scopeHeading:"What the view establishes", scopeText:"The release data comes from a signed four-validator rehearsal on one host. The browser reads a packaged copy. The command above independently checks genesis possession, the ledger archive, every round seal and the terminal commitment.",
    reviewerHeading:"External review", reviewerText:"Record the exact source and device identities, assumptions, independent findings and corrective retests. Separate operators, physical custody, hardware rollback protection and external production approval remain open.",
    externalDoc:"Open the security review package", footnote:"Valueless research distribution",
    genesis:"Genesis", retirement:"Retirement", head:"Last block", current:"Active signature algorithms",
    retired:"Retired families", validators:"Validator set after this block", quorum:"Required votes",
    signers:"Certificate signers", round:"Consensus round", chain:"Genesis commitment",
    tip:"Block commitment", none:"None", genesisEvent:"Genesis allocation",
    balance:"Available at the archived head", invalid:"Enter a positive whole amount within the available balance. Choose two different enrolled accounts.",
    prepared:"Unsigned request ready. Review the account, amount and expiry before downloading.",
    roles:["Assign each validator a host, administrator and custody device. A planned provider loss must preserve three of four or five of seven mutually reachable voters.",
      "Enroll separate witness and checkpoint custodian committees and a trusted checkpoint distribution path. Record shared infrastructure and recovery administrators.",
      "Stage the reviewed source, peer certificates, protected state and role-specific systemd unit on each host. Independently rehearse downtime, renewal and restoration."],
    governance:"Governance", familyNames:{"lattice":"ML-DSA (module lattice)","hash-based":"SLH-DSA (hash based)","isogeny-research":"SQIsign (isogeny research)"},
    actions:{transfer:"Transfer",set_recovery:"Recovery enrollment",retire_family:"Family retirement",recover:"Account recovery",rotate_validator:"Validator key rotation",replace_validator:"Validator replacement",admit_reserve:"Reserve admission",rotate:"Account key rotation",clear_recovery:"Recovery removal"}
  },
  fr: {
    skip:"Aller au contenu", edition:"Édition de recherche", navExplorer:"Explorateur", navWallet:"Portefeuille",
    navOperate:"Exploiter", navReview:"Reproduire", historical:"Archive certifiée · Réseau de recherche sans valeur",
    explorerTitle:"Suivez les avoirs à travers deux retraits.",
    explorerIntro:"Cet essai a simulé l’indisponibilité de deux familles de signatures. Comparez les soldes, les défenses inscrites et les votes des validateurs avant et après chaque retrait.",
    historyTitle:"Explorateur de blocs", selectLabel:"Bloc", ownershipHeading:"Avoirs", accountHeading:"Compte",
    balanceHeading:"Solde", versionHeading:"Version de politique", consensusHeading:"Finalisation",
    detailsHeading:"Consulter les engagements certifiés", watchOnly:"Hors ligne · Demandes non signées",
    walletTitle:"Préparez un transfert d’essai.", walletIntro:"Préparez une demande pour examen indépendant à partir du dernier état enregistré. Seules les données publiques des comptes sont utilisées. Le réseau archivé ne peut recevoir ni fonds ni demandes.",
    requestHeading:"Demande de transfert", fromLabel:"Compte source", toLabel:"Compte destinataire",
    amountLabel:"Unités entières sans valeur", preview:"Examiner la demande", download:"Télécharger le JSON non signé",
    localWalletHeading:"Essayer le portefeuille local", localWalletText:"Dans un terminal à la racine de la distribution, lancez sur votre ordinateur le réseau GENESIS distinct à quatre validateurs. Sous Linux ou macOS, il faut Python 3.12+, OpenSSL 3.5+ avec ML-DSA et SLH-DSA, libsodium et Make.",
    walletSteps:"Ouvrez la console, créez un portefeuille jetable, demandez 100 unités d’essai et envoyez-en une à bob. Consultez ensuite le solde finalisé et le bloc dans la console.",
    openWallet:"Ouvrir mon portefeuille local", localStop:"Gardez le service sur l’interface locale. Appuyez sur Ctrl+C dans son terminal pour l’arrêter. Ses clés et journaux de signature restent dans runs/operator.",
    operationKicker:"Espace exploitation · Profils sans valeur", operateTitle:"Exécutez votre propre essai.",
    operateIntro:"Commencez sur un ordinateur. La démonstration GENESIS et la migration postquantique native utilisent des profils distincts et ont leurs propres prérequis.",
    demoHeading:"Première chaîne locale", demoText:"À la racine de la distribution sous Linux ou macOS, exécutez ces commandes dans l’ordre. Il faut Python 3.12+, OpenSSL 3.5+ avec les signatures requises et libsodium. Choisissez un nouveau répertoire.",
    demoExpected:"Le diagnostic exerce les signatures installées. La démonstration lance quatre validateurs sur l’interface locale et les arrête après l’essai. La dernière commande rejoue l’historique public obtenu.",
    assignHeading:"Préparer un déploiement indépendant", assignText:"Avant de lancer un rôle sur un hôte autorisé, consignez les attributions suivantes et vérifiez la topologie publique par rapport aux empreintes reçues séparément.",
    serviceDoc:"Ouvrir le guide d’exploitation", migrationHeading:"Exécuter la migration postquantique native",
    migrationText:"Sur un hôte Linux x86-64 qualifié, préparez les sources SQIsign et FAEST épinglées et les outils de compilation. Cet essai lance quatre pairs natifs, soumet les changements signés et exporte la dernière attestation observée. Chaque exécution crée de nouvelles clés et empreintes.",
    migrationDoc:"Commandes et prérequis de migration", reviewKicker:"Espace de reproduction · Vérification publique",
    reviewTitle:"Reconstituez les preuves.", reviewIntro:"Rejouez les deux couches de certification, comparez octet par octet les données de l’explorateur et vérifiez une demande hors ligne à partir du même historique.",
    replayHeading:"Reproduire la vue fournie", replayText:"Le ZIP de participation contient les certificats d’origine dans evidence/chains. Pour une copie du code seul, décompressez CRYPTOGENESIS-EMERGENCE-EVIDENCE.zip dans evidence. À la racine de la distribution, exécutez les commandes dans l’ordre. Les empreintes fournies reproduisent cet essai historique. Une reprise opérationnelle exige des empreintes obtenues auprès d’exploitants de confiance distincts.",
    sources:"Préparez les archives sources épinglées sur une machine Linux prise en charge. Définissez SQISIGN_ARCHIVE et FAEST_ARCHIVE avec leurs chemins locaux. Définissez CMAKE_ROOT si la compilation utilise une installation CMake préparée.",
    reserveDoc:"Consulter les sources des vérificateurs et les prérequis", reviewRequest:"Enregistrez une demande du portefeuille sous unsigned-transfer.json. Dans le même terminal, le vérificateur indépendant contrôle le dernier bloc, le nonce, la politique, le destinataire, le montant et l’expiration.",
    scopeHeading:"Portée des résultats", scopeText:"Les données proviennent d’un essai signé à quatre validateurs sur un seul hôte. Le navigateur lit la copie distribuée. La commande ci-dessus vérifie la possession à la genèse, le registre, chaque certificat de ronde et l’engagement terminal.",
    reviewerHeading:"Examen externe", reviewerText:"Consignez les versions du code et du matériel, les hypothèses, les constatations indépendantes et les résultats après correction. La séparation des exploitants, la garde physique, la protection matérielle contre le retour en arrière et l’approbation externe de production restent à établir.",
    externalDoc:"Ouvrir le dossier de révision de sécurité", footnote:"Distribution de recherche sans valeur",
    genesis:"Genèse", retirement:"Retrait", head:"Dernier bloc", current:"Algorithmes de signature actifs",
    retired:"Familles retirées", validators:"Validateurs après ce bloc", quorum:"Votes requis",
    signers:"Signataires du certificat", round:"Ronde de consensus", chain:"Engagement de genèse",
    tip:"Engagement du bloc", none:"Aucune", genesisEvent:"Répartition à la genèse",
    balance:"Disponible au dernier bloc archivé", invalid:"Entrez un montant entier positif dans la limite du solde disponible. Choisissez deux comptes inscrits distincts.",
    prepared:"Demande non signée prête. Vérifiez le compte, le montant et l’expiration avant de la télécharger.",
    roles:["Attribuez un hôte, un administrateur et un dispositif de garde à chaque validateur. La perte prévue d’un fournisseur doit laisser trois votants sur quatre ou cinq sur sept mutuellement joignables.",
      "Inscrivez des comités distincts de témoins et de gardiens, avec un canal fiable de diffusion des points de contrôle. Consignez les dépendances partagées et les administrateurs de reprise.",
      "Installez sur chaque hôte le code examiné, les certificats des pairs, l’état protégé et l’unité systemd du rôle. Exercez les interruptions, le renouvellement et la restauration de manière indépendante."],
    governance:"Gouvernance", familyNames:{"lattice":"ML-DSA (réseaux modulaires)","hash-based":"SLH-DSA (hachage)","isogeny-research":"SQIsign (recherche sur les isogénies)"},
    actions:{transfer:"Transfert",set_recovery:"Inscription de clés de secours",retire_family:"Retrait d’une famille",recover:"Récupération du compte",rotate_validator:"Rotation des clés du validateur",replace_validator:"Remplacement d’un validateur",admit_reserve:"Admission d’une réserve",rotate:"Rotation des clés du compte",clear_recovery:"Retrait des clés de secours"}
  }
};

const id = name => document.getElementById(name);
const lang = new URLSearchParams(location.search).get("lang") === "fr" ? "fr" : "en";
const words = copy[lang];
document.documentElement.lang = lang;
document.title = "CRYPTOGENESIS Ω · " + words.edition;
for (const [name, value] of Object.entries(words)) {
  if (id(name) && typeof value === "string") id(name).textContent = value;
}
id(lang === "en" ? "english" : "french").setAttribute("aria-current", "true");
if (lang === "fr") {
  id("serviceDoc").href = "docs/EVOLUTION-EXPLOITATION.fr.md";
  id("externalDoc").href = "docs/EVOLUTION-EXPLOITATION.fr.md#dossier-de-révision-externe";
}
id("sections").setAttribute("aria-label", lang === "en" ? "Research tools" : "Outils de recherche");
id("milestones").setAttribute("aria-label", lang === "en" ? "Milestones" : "Étapes clés");
function node(tag, value) {
  const el = document.createElement(tag);
  el.textContent = value;
  return el;
}
id("roles").replaceChildren(...words.roles.map(role => node("li", role)));
function definitions(target, entries) {
  const rows = entries.map(([label, value]) => {
    const line = document.createElement("div");
    line.append(node("dt", label), node("dd", value));
    return line;
  });
  target.replaceChildren(...rows);
}
function navigate() {
  const names = ["explorer", "wallet", "operate", "review"];
  const name = names.includes(location.hash.slice(1)) ? location.hash.slice(1) : "explorer";
  for (const section of names) {
    id(section).hidden = section !== name;
    const link = document.querySelector('#sections a[href="#' + section + '"]');
    if (section === name) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  for (const [button, language] of [["english","en"],["french","fr"]]) {
    id(button).href = "?lang=" + language + "#" + name;
  }
}
navigate();
window.addEventListener("hashchange", navigate);
id("skip").addEventListener("click", event => {
  event.preventDefault();
  id("content").focus();
});

const historyData = participantHistory;
const head = historyData.states.at(-1);
const names = Object.keys(head.accounts);
function addOption(select, value, label) { select.add(new Option(label, String(value))); }
for (const state of historyData.states) addOption(id("height"), state.height, "#" + state.height);
for (const [index, state] of historyData.states.entries()) {
  if (index && state.kind !== "retire_family" && state !== head) continue;
  const label = state === head ? words.head : index ? words.retirement : words.genesis;
  const button = node("button", label + " · " + state.height);
  button.type = "button";
  button.dataset.height = String(state.height);
  button.addEventListener("click", () => showHeight(state.height));
  id("milestones").append(button);
}
function showHeight(height) {
  const state = historyData.states[height];
  id("height").value = String(height);
  for (const button of id("milestones").children) button.setAttribute("aria-pressed", String(Number(button.dataset.height) === height));
  const actor = state.actor === "governance" ? words.governance : state.actor;
  const event = state.kind ? (words.actions[state.kind] || state.kind) + " · " + actor : words.genesisEvent;
  let detail = "";
  if (state.details) detail = Object.entries(state.details).map(([key, value]) =>
    key === "family" ? (words.familyNames[value] || value) : value).join(" · ");
  id("chosen").textContent = "#" + height + "  /  " + event + (detail ? "  /  " + detail : "");
  const rows = Object.entries(state.accounts).map(([name, account]) => {
    const row = document.createElement("tr");
    row.append(node("td",name), node("td",account.balance), node("td",account.version));
    return row;
  });
  id("accounts").replaceChildren(...rows);
  definitions(id("consensus"), [[words.quorum, state.quorum + " / " + state.members.length],
    [words.signers, state.voters?.join(", ") || "—"], [words.round, state.round ?? "—"]]);
  definitions(id("commitments"), [[words.chain,historyData.chain_id],[words.tip,state.tip],
    [words.current,state.active.join(", ")],[words.retired,state.retired.join(", ") || words.none],
    [words.validators,state.members.join(", ")]]);
}
showHeight(head.height);
id("height").addEventListener("change", () => showHeight(Number(id("height").value)));
for (const name of names) {
  addOption(id("from"),name,name);
  addOption(id("to"),name,name);
}
if (names.length > 1) id("to").selectedIndex = 1;
let draftJSON = null;
function resetDraft() {
  draftJSON = null;
  id("reviewDraft").hidden = true;
  id("draftStatus").textContent = "";
  id("draftBody").textContent = "";
  id("available").textContent = words.balance + " · " + head.accounts[id("from").value].balance;
}
id("draft").addEventListener("input",resetDraft);
resetDraft();
id("draft").addEventListener("submit", event => {
  event.preventDefault();
  resetDraft();
  const owner = id("from").value, to = id("to").value, amount = id("amount").value;
  const account = head.accounts[owner];
  if (!account || !Object.hasOwn(head.accounts, to) || owner === to || !/^[1-9][0-9]{0,18}$/.test(amount)
      || BigInt(amount) > BigInt(account.balance) || BigInt(amount) > 9223372036854775807n) {
    id("draftStatus").textContent = words.invalid;
    return;
  }
  const request = {schema:"cryptogenesis.offline-transaction.v1",
    anchor:{chain_id:historyData.chain_id,tip:head.tip,height:head.height},
    transaction:{protocol:1,chain_id:historyData.chain_id,kind:"transfer",actor:owner,nonce:"@nonce",
      policy_version:account.version,valid_until:head.height+20,payload:{to,amount:"@amount"}}};
  // Keep protocol integers exact even on browsers whose JSON parser uses binary64.
  draftJSON = JSON.stringify(request,null,2).replace('"nonce": "@nonce"','"nonce": '+BigInt(account.nonce))
    .replace('"amount": "@amount"','"amount": '+BigInt(amount))+"\n";
  id("draftBody").textContent = draftJSON;
  id("draftStatus").textContent = words.prepared;
  id("reviewDraft").hidden = false;
});
id("download").addEventListener("click", () => {
  if (!draftJSON) return;
  const url = URL.createObjectURL(new Blob([draftJSON],{type:"application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "unsigned-transfer.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url),1500);
});
definitions(id("pins"),[[words.chain,historyData.chain_id],[words.tip,head.tip]]);
id("replayCommand").textContent = [
  "CHAIN_ID='"+historyData.chain_id+"'", "TIP='"+head.tip+"'",
  'set -- evidence/chains/governed-four --chain-id "$CHAIN_ID" --tip "$TIP" \\',
  '  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE"',
  'if [ -n "${CMAKE_ROOT:-}" ]; then set -- "$@" --cmake-root "$CMAKE_ROOT"; fi',
  'python3 -m qualification.participant_snapshot "$@" --output replayed-history.js',
  "cmp participant/history.js replayed-history.js"
].join("\n");
id("reviewCommand").textContent = 'python3 -m qualification.participant_snapshot "$@" --review-request unsigned-transfer.json';
