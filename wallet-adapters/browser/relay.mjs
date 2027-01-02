import { DispatchGuard, dispatchRecord, replacementProof } from "./dispatch.mjs";
import { en, fr, phrase } from "./copy.mjs";
import { verifyBundledNetwork, verifyProfile, verifyCheckpoint } from "./checkpoint.mjs";
import { formatAmount } from "./wallet.mjs";
import { transactionPattern, verifySettlement } from "./settlement.mjs";
import { accountPattern, canonical, check, encode, fields, integer, matches, parseWire, shaHex,
  wireLimit } from "./wire.mjs";

const words = {
  en: { ...en, title: "Public relay", gatewayTitle: "Select an HTTPS gateway", gateway: "Gateway address",
    intro: "Enroll a {asset} wallet, download public proofs or submit a signed {asset} payment.",
    accounts: "Account IDs separated by spaces", fetchProof: "Verify and download proofs",
    enrollmentTitle: "Enroll a {asset} wallet", enrollmentGrant: "Signed funding grant (optional on authorized TEST)", openTest: "Get TEST",
    enrollmentProof: "Signed proof from your local wallet", getEnrollment: "Download enrollment offer",
    finishEnrollment: "Submit registration", enrollmentSaved: "Open the offer in your local wallet to authorize registration.",
    enrollmentSending: "Submitting registration. Keep the original card and signed funding grant.",
    error_enrollment_uncertain: "Registration status unknown. Do not submit again. Keep the original card and signed funding grant. Select “Verify and download proofs” for this account, then check the proof in your local wallet. If unavailable, wait for certification.",
    enrollmentReported: "The gateway reported registration. Verify a certified account proof before spending.",
    payment: "Submit a signed {asset} payment", signedFile: "Signed transaction file", submit: "Send to gateway",
    verifiedProfile: "The {asset} network profile matches your commitment.", proofSaved: "Witnessed proofs verified and downloaded.",
    dispatching: "Sending. Keep this transaction ID to verify settlement.",
    existing: "This account nonce already has a recorded attempt. Verify the original ID below. No new payment was sent.",
    error_uncertain: "Submission unconfirmed. Verify this ID before taking further action. Do not send again.",
    error_journal: "Unable to read or save the local TEST submission record. No payment was sent.",
    error_gateway: "Use an HTTPS gateway origin without credentials, a path or a query.",
    error_settlement_pending: "No recent witnessed proof is available. Try again after the payment is certified.",
    error_relay: "The selected gateway did not accept the request.", reported: "The gateway reported acceptance. Check a certified receipt for settlement.",
  },
  fr: { ...fr, title: "Relais public", gatewayTitle: "Choisir une passerelle HTTPS", gateway: "Adresse de la passerelle",
    intro: "Inscrivez un portefeuille {asset}, téléchargez des preuves publiques ou soumettez un paiement {asset} signé.",
    accounts: "Identifiants des comptes séparés par des espaces", fetchProof: "Vérifier et télécharger les preuves",
    enrollmentTitle: "Inscrire un portefeuille {asset}", enrollmentGrant: "Autorisation de financement signée (facultative sur TEST autorisé)", openTest: "Recevoir des TEST",
    enrollmentProof: "Preuve signée par votre portefeuille local", getEnrollment: "Télécharger l’offre d’inscription",
    finishEnrollment: "Soumettre l’inscription", enrollmentSaved: "Ouvrez l’offre dans votre portefeuille local pour autoriser l’inscription.",
    enrollmentSending: "Envoi de l’inscription. Conservez la fiche d’origine et l’autorisation de financement signée.",
    error_enrollment_uncertain: "État de l’inscription inconnu. Ne la soumettez pas de nouveau. Conservez la fiche d’origine et l’autorisation de financement signée. Sélectionnez « Vérifier et télécharger les preuves » pour ce compte, puis vérifiez la preuve dans votre portefeuille local. Si elle est indisponible, attendez la certification.",
    enrollmentReported: "La passerelle signale une inscription. Vérifiez une preuve de compte certifiée avant de dépenser.",
    payment: "Soumettre un paiement {asset} signé", signedFile: "Fichier de transaction signé", submit: "Envoyer à la passerelle",
    verifiedProfile: "Le profil du réseau {asset} correspond à votre empreinte.", proofSaved: "Les preuves attestées ont été vérifiées et téléchargées.",
    dispatching: "Envoi en cours. Conservez cet identifiant pour vérifier le règlement.",
    existing: "Une tentative est déjà enregistrée pour ce numéro de séquence. Vérifiez l’identifiant initial ci-dessous. Aucun nouvel envoi.",
    error_uncertain: "Envoi non confirmé. Vérifiez cet identifiant avant toute autre action. Ne renvoyez pas le paiement.",
    error_journal: "Impossible de lire ou d’enregistrer le suivi TEST local. Aucun paiement envoyé.",
    error_gateway: "Utilisez une origine HTTPS sans identifiants, chemin ni paramètres.",
    error_settlement_pending: "Aucune preuve récente n’est disponible. Réessayez après la certification du paiement.",
    error_relay: "La passerelle choisie a refusé la requête.", reported: "La passerelle signale une acceptation. Vérifiez un reçu certifié pour confirmer le règlement.",
  },
};
const get = (id) => document.getElementById(id);
const now = () => BigInt(Math.floor(Date.now() / 1000));
let locale = navigator.language.toLowerCase().startsWith("fr") ? "fr" : "en";
let copy = words[locale];
let statusKey = "";
let network, previous, checkpoint, reviewed, enrollment, operation = 0, profileOperation = 0;

const dispatch = new DispatchGuard();
const currentProof = () => replacementProof(network, checkpoint, previous, now());

function showStatus(key, error = false) {
  statusKey = key;
  get("status").textContent = phrase(copy, key, network);
  get("status").classList.toggle("error", error);
}

function bind(id, action) {
  const element = get(id);
  element.addEventListener(element.tagName === "FORM" ? "submit" : "click", async (event) => {
    event.preventDefault();
    if (dispatch.pending) return;
    const selected = ++operation;
    try {
      await action(selected);
    } catch (error) {
      if (selected !== operation) return;
      const key = "error_" + error.message;
      showStatus(Object.hasOwn(copy, key) ? key : "error_relay", true);
    }
  });
}

async function inputFile(id, maximum = wireLimit) {
  const file = get(id).files[0];
  check(file && file.size <= maximum);
  return parseWire(new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()));
}

function gateway() {
  const text = get("gateway").value.trim();
  const url = URL.canParse(text) ? new URL(text) : null;
  check(url?.protocol === "https:" && !url.username && !url.password &&
    url.pathname === "/" && !url.search && !url.hash, "gateway");
  return url.origin;
}

async function request(url, body, unavailable = "relay") {
  const response = await fetch(url, {
    credentials: "omit", redirect: "error", referrerPolicy: "no-referrer", cache: "no-store",
    signal: AbortSignal.timeout(15000),
    ...(body ? { method: "POST", headers: { "Content-Type": "application/json" }, body } : {}),
  });
  check(response.ok && response.body, unavailable);
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let length = 0;
  let text = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      length += value.length;
      check(length <= wireLimit, "relay");
      text += decoder.decode(value, { stream: true });
    }
    return parseWire(text + decoder.decode());
  } finally {
    await reader.cancel();
  }
}

function download(name, value) {
  const url = URL.createObjectURL(new Blob([canonical(value)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function clearEnrollment() {
  enrollment = undefined;
  get("enrollment-complete").reset();
  get("enrollment-complete").hidden = true;
}

function showEnrollmentReceipt(result) {
  fields(result, ["schema", "receipt"]);
  check(result.schema === "cryptogenesis.wallet.enrollment-receipt.v1" &&
    typeof result.receipt?.id === "string" && /^[0-9a-f]{64}$/.test(result.receipt.id) &&
    ["queued", "certified"].includes(result.receipt.state), "relay");
  get("receipt-id").hidden = false;
  get("receipt-id").textContent = result.receipt.id;
  setSettlementTarget(result.receipt);
  showStatus("enrollmentReported");
}

function render() {
  document.documentElement.lang = locale;
  document.title = copy.title;
  document.querySelectorAll("[data-t]").forEach((element) => {
    element.textContent = phrase(copy, element.dataset.t, network);
  });
  get("status").textContent = phrase(copy, statusKey, network);
  const auto = network?.symbol === "TEST" && !get("enrollment-grant").files.length;
  get("enrollment-grant").required = network?.symbol !== "TEST";
  get("get-enrollment").textContent = phrase(copy, auto ? "openTest" : "getEnrollment", network);
  if (!reviewed) return;
  const payload = reviewed.item.body.payload;
  const unit = (amount) => {
    const text = formatAmount(amount, network.decimals);
    return (locale === "fr" ? text.replace(".", ",") : text) + " " + network.symbol;
  };
  get("review-host").textContent = reviewed.host;
  get("review-recipient").textContent = payload.to;
  get("review-amount").textContent = unit(payload.amount);
  get("review-fee").textContent = unit(payload.fee ?? 0n);
}

function clearReview() {
  if (dispatch.pending) return;
  operation++;
  reviewed = undefined;
  get("review").hidden = true;
  get("receipt-id").hidden = true;
}

function track(id, key) {
  get("receipt-id").hidden = false;
  get("receipt-id").textContent = id;
  setSettlementTarget({ id });
  showStatus(key);
}

function setSettlementTarget(receipt) {
  get("settlement-id").value = receipt.id;
}

if (window.top === window.self) {
  get("language").value = locale;
  get("language").addEventListener("change", () => {
    locale = get("language").value;
    copy = words[locale];
    render();
  });
  get("gateway").addEventListener("input", () => {
    if (dispatch.pending) return;
    clearReview();
    clearEnrollment();
  });
  get("envelope").addEventListener("change", clearReview);
  get("enrollment-offer").addEventListener("change", () => {
    if (dispatch.pending) return;
    operation++;
    clearEnrollment();
    get("receipt-id").hidden = true;
    render();
  });
  const bundled = get("bundled-network");
  if (bundled) {
    get("network").hidden = true;
    try {
      network = verifyBundledNetwork(bundled);
      get("actions").hidden = false;
      showStatus("verifiedProfile");
    } catch (error) {
      const key = "error_" + error.message;
      showStatus(Object.hasOwn(copy, key) ? key : "error_format", true);
    }
  }
  get("network").addEventListener("input", () => {
    if (dispatch.pending) return;
    profileOperation++;
    network = previous = checkpoint = undefined;
    get("actions").hidden = true;
    get("settlement").reset();
    clearReview();
    clearEnrollment();
  });
  bind("network", async () => {
    const selected = ++profileOperation;
    const pin = get("pin").value.trim();
    const value = await inputFile("profile");
    if (selected !== profileOperation) return;
    network = verifyProfile(value, pin);
    get("actions").hidden = false;
    render();
    showStatus("verifiedProfile");
  });
  bind("proof", async (selected) => {
    const accounts = get("accounts").value.trim().split(/\s+/);
    check(accounts.length <= 12 && accounts.every((name) => matches(name, accountPattern)), "proof");
    const query = new URLSearchParams();
    accounts.forEach((name) => query.append("account", name));
    const packet = await request(gateway() + "/v1/browser-checkpoint?" + query);
    if (selected !== operation) return;
    const checked = verifyCheckpoint(network, packet, now(), previous);
    check(Object.keys(checked.accounts).length === accounts.length &&
      accounts.every((name) => Object.hasOwn(checked.accounts, name)), "proof");
    previous = checked.statement;
    checkpoint = checked;
    download("sovereign-browser-checkpoint.json", packet);
    showStatus("proofSaved");
  });
  bind("enrollment-offer", async (selected) => {
    clearEnrollment();
    get("receipt-id").hidden = true;
    const host = gateway();
    const card = await inputFile("enrollment-card", 128 * 1024);
    const supplied = get("enrollment-grant").files.length > 0;
    let grant, offered;
    if (selected !== operation) return;
    check(card.schema === "cryptogenesis.wallet.receive.v1" && card.chain_id === network.chain, "network");
    if (supplied) {
      grant = await inputFile("enrollment-grant", 128 * 1024);
      if (selected !== operation) return;
      offered = await request(host + "/v1/enrollment/offer", canonical({ card, grant }));
    } else {
      check(network.symbol === "TEST", "network");
      const opened = await request(host + "/v1/enrollment/open-offer", canonical({ card }));
      fields(opened, ["schema", "grant", "offer"]);
      check(opened.schema === "cryptogenesis.wallet.open-test-enrollment.v1", "relay");
      grant = opened.grant;
      offered = opened.offer;
    }
    if (selected !== operation) return;
    if (offered.schema === "cryptogenesis.wallet.enrollment-receipt.v1") {
      showEnrollmentReceipt(offered);
      return;
    }
    fields(offered, ["schema", "request", "checkpoint"]);
    check(offered.schema === "cryptogenesis.wallet.enrollment-offer.v1", "relay");
    const witnessed = verifyCheckpoint(network, offered.checkpoint, now(), previous);
    const body = offered.request.transaction;
    check(body.chain_id === network.chain && body.kind === "sponsor_account" &&
      body.payload.account === card.account && Object.hasOwn(witnessed.accounts, body.actor), "network");
    previous = witnessed.statement;
    enrollment = { host, card, grant, request: offered.request };
    download("sovereign-enrollment-offer.json", offered);
    get("enrollment-complete").hidden = false;
    showStatus("enrollmentSaved");
  });
  bind("enrollment-complete", async (selected) => {
    check(enrollment && gateway() === enrollment.host, "gateway");
    const proofs = await inputFile("enrollment-proof", 128 * 1024);
    if (selected !== operation) return;
    const { host, card, grant, request: quote } = enrollment;
    const body = canonical({ card, grant, request: quote, proofs });
    const test = network.symbol === "TEST";
    // A lost response can follow a durable sponsor reservation. The offer
    // endpoint can resubmit it, so direct the user to the read-only proof GET.
    if (test) {
      clearEnrollment();
      showStatus("enrollmentSending");
    }
    try {
      const result = await request(host + "/v1/enrollment/complete", body);
      if (selected !== operation) return;
      showEnrollmentReceipt(result);
      if (!test) clearEnrollment();
    } catch (error) {
      if (!test) throw error;
      if (selected === operation && matches(card.account, accountPattern)) get("accounts").value = card.account;
      throw new Error("enrollment_uncertain");
    }
  });
  bind("payment", async (selected) => {
    const host = gateway();
    const item = await inputFile("envelope", 128 * 1024);
    if (selected !== operation) return;
    fields(item, ["body", "signatures", "proof", "approvals"]);
    fields(item.body, ["protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"]);
    const body = item.body;
    check(body.protocol === 1n && body.chain_id === network.chain && body.kind === "transfer", "network");
    fields(body.payload, network.genesis.native_fees ? ["to", "amount", "fee"] : ["to", "amount"]);
    check(matches(body.payload.to, accountPattern) &&
      (body.payload.fee ?? 0n) === (network.genesis.native_fees?.transfer ?? 0n));
    integer(body.payload.amount, 1n);
    if (network.symbol === "TEST") {
      check(matches(body.actor, accountPattern));
      integer(body.nonce);
      integer(body.valid_until, 1n);
      const prior = await dispatchRecord(body, currentProof);
      if (selected !== operation) return;
      if (prior) {
        reviewed = undefined;
        get("review").hidden = true;
        return track(prior, "existing");
      }
    }
    reviewed = { host, item };
    get("review").hidden = false;
    render();
  });
  bind("submit", async (selected) => {
    check(reviewed && gateway() === reviewed.host, "gateway");
    const { host, item } = reviewed;
    const transaction = canonical(item);
    const id = shaHex(encode(transaction));
    if (network.symbol !== "TEST") {
      const result = await request(host + "/v1/transactions", transaction);
      if (selected !== operation) return;
      check(result.id === id && ["queued", "certified"].includes(result.state), "relay");
      get("receipt-id").hidden = false;
      get("receipt-id").textContent = id;
      setSettlementTarget(result);
      get("review").hidden = true;
      reviewed = undefined;
      return showStatus("reported");
    }
    get("review").hidden = true;
    reviewed = undefined;
    const prior = await dispatch.reserve(document.querySelectorAll("main input, main button"),
      () => dispatchRecord(item.body, currentProof, id));
    // A successful new reservation belongs to this confirmed host and item.
    // Start its POST before yielding again. Later UI actions affect display only.
    if (prior) return track(prior, "existing");
    track(id, "dispatching");
    try {
      const result = await request(host + "/v1/transactions", transaction);
      if (selected !== operation) return;
      check(result.id === id && ["queued", "certified"].includes(result.state), "relay");
    } catch {
      throw new Error("uncertain");
    }
    showStatus("reported");
  });
  get("settlement").addEventListener("input", () => { if (!dispatch.pending) operation++; });
  bind("settlement", async (selected) => {
    const id = get("settlement-id").value.trim();
    check(matches(id, transactionPattern), "proof");
    const proof = await request(gateway() + "/v1/browser-settlement/" + id, undefined, "settlement_pending");
    if (selected !== operation) return;
    const confirmed = verifySettlement(network, proof, id, now(), previous);
    previous = confirmed.statement;
    download("sovereign-settlement-" + id.slice(0, 12) + ".json", proof);
    showStatus("settlementVerified");
  });
  get("language").value = locale;
  render();
}
