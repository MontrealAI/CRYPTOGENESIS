"use strict";

const fr = {
  skip:"Accéder au portefeuille",wallet:"Portefeuille",overview:"Vue d’ensemble",send:"Envoyer",receive:"Recevoir",
  activity:"Vérifier",vault:"Coffre et récupération",navVault:"Coffre",local:"Autogarde locale",connecting:"Lecture de l’historique vérifié",
  balance:"Solde vérifié",units:"unités natives de base",selectAccount:"Choisir un compte",
  account:"Compte",accountGuide:"Choisissez le compte à consulter. Les clés de signature restent dans votre coffre.",
  accountId:"Identifiant du compte",switch:"Afficher le compte",network:"Réseau vérifié",height:"Hauteur de bloc",
  checkpoint:"Point de contrôle attesté",recovery:"Politique de récupération",fees:"Frais du réseau",transfer:"Transfert",
  registration:"Inscription parrainée",feeGuide:"Les montants sont en unités entières. Vérifiez les frais exacts avant de signer.",
  transferDetails:"Détails du transfert",recipient:"Identifiant du destinataire",amount:"Montant en unités natives de base",
  reviewTransfer:"Vérifier le transfert",sponsor:"Parrainer un compte",cardFile:"Fiche de réception (.json)",
  initialAmount:"Montant initial en unités de base",reviewSponsor:"Vérifier le parrainage",receiveCard:"Fiche de réception",
  receiveGuide:"Partagez un compte vérifié pour recevoir un paiement, ou envoyez une nouvelle fiche à un compte existant pour demander un parrainage.",
  keyVault:"Coffre de clés",buildCard:"Préparer une fiche",copy:"Copier l’identifiant",downloadCard:"Télécharger la fiche",
  certification:"Transaction certifiée",verifyGuide:"Retrouvez une transaction signée dans l’historique vérifié localement.",
  transactionId:"Identifiant de transaction",verifyTransaction:"Vérifier la transaction",createVault:"Créer un coffre de clés",
  vaultName:"Nom du coffre",passphrase:"Phrase secrète",confirmPass:"Répéter la phrase secrète",
  restoreBackup:"Restaurer une sauvegarde chiffrée",encryptedBackup:"Sauvegarde chiffrée (.json)",
  exportBackup:"Exporter la sauvegarde chiffrée",downloadBackup:"Télécharger la sauvegarde",credentials:"Identifiants du compte",
  operation:"Opération",set_recovery:"Préparer une politique de récupération",rotate:"Renouveler les clés de dépense",
  recover:"Récupérer l’accès au compte",clear_recovery:"Révoquer la politique de récupération",replacement:"Nouveau coffre de clés",
  reviewOperation:"Vérifier l’opération",importRequest:"Examiner une demande existante",requestFile:"Demande non signée (.json)",
  signingReview:"Vérifier avant de signer",downloadRequest:"Télécharger la demande",signRole:"Rôle de signature",
  authorize:"Autoriser",proof:"Prouver les nouvelles clés",approveSign:"Approuver et signer",fragmentFile:"Importer des fragments signés (.json)",
  downloadFragments:"Télécharger les fragments locaux",assemble:"Assembler la transaction signée",
  downloadEnvelope:"Télécharger la transaction signée",submitSigned:"Soumettre la transaction",
  active:"Actif",pending:"Parrainage requis",configured:"Préparée",unset:"À préparer",chooseVault:"Choisir un coffre",
  sessionRequired:"Ouvrez le lien de session affiché par l’application locale.",
  historyFailed:"L’historique attesté est indisponible.",failure:"Opération refusée. Vérifiez les données et l’état du réseau.",
  accountRequired:"Sélectionnez un compte dans la vue d’ensemble.",copied:"Identifiant copié.",
  equalPass:"Les phrases secrètes doivent correspondre.",vaultCreated:"Coffre créé sur cet appareil.",
  vaultRestored:"Sauvegarde vérifiée et coffre restauré.",cardActive:"Fiche reliée au compte vérifié.",
  cardPending:"Demandez à un compte existant de parrainer cette fiche.",verified:"Inclusion certifiée vérifiée",
  receiptPending:"Cette transaction est absente de l’historique attesté actuel.",gatewayStatus:"État signalé par le relais",
  fee:"Frais",expiry:"Valide jusqu’au bloc",anchor:"Point de contrôle",approval:"Empreinte de la demande",
  sponsor_account:"Parrainage",signedFragments:"Fragments signés. Assemblez ou échangez les preuves nécessaires.",
  assembled:"Transaction assemblée. Vérifiez son identifiant avant l’envoi.",queued:"Transmission au relais. Vérifiez ensuite l’inclusion.",
  validFile:"Choisissez un fichier JSON de moins de 256 Kio.",offline:"Relais d’envoi absent. Téléchargez la transaction signée.",
  walletReady:"Historique attesté vérifié",total:"Débit total",close:"Fermer"
};
const en = Object.fromEntries([...document.querySelectorAll("[data-t]")].map(el => [el.dataset.t, el.textContent]));
Object.assign(en, {
  active:"Active",pending:"Sponsorship required",configured:"Prepared",unset:"Prepare a policy",chooseVault:"Choose a vault",
  sessionRequired:"Open the session link printed by the local wallet application.",
  historyFailed:"Witnessed history is unavailable.",failure:"The wallet refused this operation. Check the inputs and network state.",
  accountRequired:"Choose an account in Overview first.",copied:"Account ID copied.",equalPass:"Passphrases must match.",
  vaultCreated:"Vault created on this device.",vaultRestored:"Backup verified and vault restored.",cardActive:"Card bound to the verified account.",
  cardPending:"Share this card with an existing account to request sponsorship.",verified:"Certified inclusion verified",
  receiptPending:"This transaction is absent from the currently witnessed history.",gatewayStatus:"Gateway report",
  fee:"Fee",expiry:"Valid through block",anchor:"Witness checkpoint",approval:"Request fingerprint",
  sponsor_account:"Sponsorship",signedFragments:"Fragments signed. Assemble or exchange the required proofs.",
  assembled:"Transaction assembled. Review its ID before submission.",queued:"Sent to the gateway. Verify inclusion separately.",
  validFile:"Choose a JSON file smaller than 256 KiB.",offline:"Gateway unavailable. Download the signed transaction.",
  walletReady:"Witnessed history verified",total:"Total debit",close:"Close"
});

const get = id => document.getElementById(id);
let language = localStorage.getItem("sovereign-language") === "fr" ? "fr" : "en";
let selected = localStorage.getItem("sovereign-account") || "";
let latest = null;
let card = null;
let draft = null;
let signed = null;
const localFragments = new Map();
const dialog = get("review-dialog");
let token = sessionStorage.getItem("sovereign-session") || "";
const fragment = location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(fragment)) {
  token = fragment;
  sessionStorage.setItem("sovereign-session", token);
  history.replaceState(null, "", location.pathname + "#overview");
}

const translate = key => (language === "fr" ? fr[key] : en[key]) || en[key] || key;
const set = (id, value) => { get(id).textContent = value; };
function notice(content, error = false, target = dialog.open ? "dialog-notice" : "notice") {
  const element = get(target);
  element.textContent = content || "";
  element.hidden = !content;
  element.dataset.error = String(error);
}
function number(value) {
  if (value === null || value === undefined) return "—";
  try {
    return new Intl.NumberFormat(language === "fr" ? "fr-CA" : "en-CA").format(BigInt(value));
  } catch {
    return String(value);
  }
}
function applyLocale() {
  document.documentElement.lang = language;
  for (const item of document.querySelectorAll("[data-t]")) {
    item.textContent = translate(item.dataset.t);
  }
  get("language").textContent = language === "fr" ? "EN" : "FR";
  get("language").setAttribute("aria-label", language === "fr" ? "English" : "Français");
  get("close-review").setAttribute("aria-label", translate("close"));
  updateOverview();
  if (draft) reviewFields();
}
function route() {
  const target = location.hash.slice(1);
  const section = [...document.querySelectorAll(".view")].find(view => view.id === target)?.id || "overview";
  for (const view of document.querySelectorAll(".view")) view.hidden = view.id !== section;
  for (const item of document.querySelectorAll("#navigation a")) {
    if (item.hash === "#" + section) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  notice("");
}
async function rpc(action, fields) {
  if (!token) throw new Error(translate("sessionRequired"));
  const response = await fetch("/api/" + action, {method:"POST", cache:"no-store", headers:{
    "Content-Type":"application/json","Authorization":"Bearer " + token
  }, body:JSON.stringify(fields)});
  const data = await response.json();
  if (!response.ok) throw new Error(language === "fr" ? translate("failure") : data.error);
  return data;
}
function encoded(value) {
  return btoa(String.fromCharCode(...new TextEncoder().encode(value)));
}
function updateOverview() {
  set("network-label", latest ? translate("walletReady") : translate("connecting"));
  get("trust-dot").classList.toggle("verified", Boolean(latest));
  const account = latest?.account;
  set("balance", number(account?.balance));
  get("balance").classList.toggle("long-value", Boolean(account?.balance && account.balance.length >= 13));
  set("active-account", account?.id || "—");
  set("account-status", translate(account ? account.active ? "active" : "pending" : "selectAccount"));
  set("height", number(latest?.height));
  set("checkpoint", latest?.tip?.slice(0, 19) || "—");
  get("checkpoint").title = latest?.tip || "";
  set("recovery-status", account?.active ? translate(account.recovery ? "configured" : "unset") : "—");
  set("fee-transfer", number(latest?.fees?.transfer));
  set("fee-registration", number(latest?.fees?.registration));
  get("submit-envelope").disabled = !latest?.gateway;
  for (const select of document.querySelectorAll(".vault-choice")) {
    const held = select.value;
    select.replaceChildren(new Option(translate("chooseVault"), ""));
    for (const name of latest?.vaults || []) select.add(new Option(name, name));
    if ([...select.options].some(option => option.value === held)) select.value = held;
  }
}
async function refresh() {
  latest = await rpc("overview", {account:selected});
  get("account-id").value = selected;
  get("receive-account").value ||= selected;
  updateOverview();
}
function needAccount() {
  if (!latest?.account?.active) throw new Error(translate("accountRequired"));
  return selected;
}
function download(name, data) {
  const blob = new Blob([typeof data === "string" ? data : JSON.stringify(data), "\n"], {type:"application/json"});
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = name;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
async function readFile(file) {
  if (!file || file.size < 1 || file.size > 256 * 1024) throw new Error(translate("validFile"));
  return file.text();
}
function register(id, action) {
  get(id).addEventListener("submit", async event => {
    event.preventDefault();
    const input = new FormData(event.currentTarget);
    const button = event.submitter;
    const form = event.currentTarget;
    if (button) button.disabled = true;
    try {
      notice("");
      await action(input, form);
    } catch (error) {
      notice(error.message || translate("failure"), true);
    } finally {
      for (const password of form.querySelectorAll('input[type="password"]')) password.value = "";
      if (button) button.disabled = false;
    }
  });
}
function action(id, effect) {
  get(id).addEventListener("click", async () => {
    try { await effect(); } catch (error) { notice(error.message || translate("failure"), true); }
  });
}
function reviewFields() {
  const r = draft.review;
  const rows = [["operation",translate(r.operation)],["account",r.actor],["recipient",r.recipient],
    ["amount",r.amount === null ? null : number(r.amount)],["fee",number(r.fee)],
    ["total",r.total === null ? null : number(r.total)],
    ["expiry",number(r.expires)],["anchor",r.tip],["approval",r.approval]];
  const facts = get("review-facts");
  facts.replaceChildren();
  for (const [name, value] of rows) {
    if (value === null) continue;
    const row = document.createElement("div");
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = translate(name);
    dd.textContent = value;
    if (["anchor","approval"].includes(name)) dd.classList.add("mono");
    row.append(dt, dd);
    facts.append(row);
  }
}
function openReview(request, review) {
  draft = {request,review};
  signed = null;
  localFragments.clear();
  get("approved-result").hidden = true;
  get("fragment-file").value = "";
  get("export-fragments").disabled = true;
  get("assemble").disabled = true;
  get("sign-role").value = "authorize";
  get("sign-role").querySelector('[value="proof"]').disabled = !review.proof_required;
  notice("", false, "dialog-notice");
  reviewFields();
  dialog.showModal();
}
async function prepare(operation, input) {
  const result = await rpc("prepare", {operation, actor:needAccount(), input});
  openReview(result.request, result.review);
}
register("account-form", async input => {
  selected = input.get("account");
  localStorage.setItem("sovereign-account", selected);
  get("receive-account").value = selected;
  await refresh();
});
register("send-form", input => prepare("transfer", {to:input.get("to"),amount:input.get("amount")}));
register("sponsor-form", async input => prepare("sponsor_account", {
  card:await readFile(get("new-card").files[0]),amount:input.get("amount")
}));
register("receive-form", async input => {
  const result = await rpc("receive", {account:input.get("account"),vault:input.get("vault")});
  card = result.card;
  get("receive-result").hidden = false;
  set("receive-status", translate(result.active ? "cardActive" : "cardPending"));
  set("receive-id", card.account);
});
action("copy-id", async () => { await navigator.clipboard.writeText(card.account); notice(translate("copied")); });
action("export-card", () => download("sovereign-receive.json", card));
register("verify-form", async input => {
  const result = await rpc("verify", {id:input.get("id")});
  const output = [result.certificate
    ? translate("verified") + " · " + translate("height") + " " + number(result.certificate.height) + " · " + result.certificate.block_id
    : translate("receiptPending")];
  if (result.gateway_report) output.push(translate("gatewayStatus") + " · " + result.gateway_report);
  set("verify-result", output.join("  "));
  get("verify-result").hidden = false;
});
register("create-form", async input => {
  if (input.get("password") !== input.get("repeat")) throw new Error(translate("equalPass"));
  await rpc("create", {name:input.get("name"),password:encoded(input.get("password"))});
  await refresh();
  notice(translate("vaultCreated"));
});
register("restore-form", async input => {
  await rpc("restore", {name:input.get("name"),backup:await readFile(get("backup-file").files[0]),
                       password:encoded(input.get("password"))});
  await refresh();
  notice(translate("vaultRestored"));
});
register("backup-form", async input => download("sovereign-encrypted-backup.json", await rpc("backup", {name:input.get("vault")})));
register("migration-form", input => prepare(input.get("operation"),
  input.get("operation") === "clear_recovery" ? {} : {vault:input.get("vault")}));
register("import-form", async () => {
  const request = await readFile(get("request-file").files[0]);
  openReview(request, await rpc("inspect", {request}));
});
register("sign-form", async input => {
  const purpose = input.get("purpose");
  const data = await rpc("sign", {request:draft.request,approval:draft.review.approval,
    credentials:[{purpose,vault:input.get("vault"),password:encoded(input.get("password"))}]});
  localFragments.set(purpose, data.fragments);
  get("approved-result").hidden = true;
  get("export-fragments").disabled = false;
  get("assemble").disabled = false;
  notice(translate("signedFragments"));
});
get("fragment-file").addEventListener("change", event => {
  get("assemble").disabled = !event.target.files.length && !localFragments.size;
});
action("export-request", () => download("sovereign-unsigned-request.json", draft.request));
action("export-fragments", () => {
  const collected = [...localFragments.values()].flatMap(value => JSON.parse(value));
  download("sovereign-signed-fragments.json", collected);
});
action("assemble", async () => {
  const paths = [...get("fragment-file").files];
  if (paths.length + localFragments.size > 4) throw new Error(translate("validFile"));
  const fragments = [...localFragments.values(), ...await Promise.all(paths.map(readFile))];
  signed = await rpc("assemble", {request:draft.request,approval:draft.review.approval,fragments});
  set("approved-id", signed.id);
  get("approved-result").hidden = false;
  notice(translate(latest?.gateway ? "assembled" : "offline"));
});
action("export-envelope", () => download("sovereign-signed-transaction.json", signed.envelope));
action("submit-envelope", async () => {
  await rpc("submit", {envelope:signed.envelope});
  get("transaction-id").value = signed.id;
  dialog.close();
  location.hash = "activity";
  await new Promise(resolve => setTimeout(resolve, 0));
  notice(translate("queued"), false, "notice");
});
action("close-review", () => dialog.close());
dialog.addEventListener("close", () => {
  draft = null;
  signed = null;
  localFragments.clear();
  get("sign-password").value = "";
});
get("language").addEventListener("click", () => {
  language = language === "en" ? "fr" : "en";
  localStorage.setItem("sovereign-language", language);
  applyLocale();
});
window.addEventListener("hashchange", route);
applyLocale();
route();
refresh().catch(error => {notice(error.message || translate("historyFailed"), true);});
