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
    enrollmentTitle: "Enroll a {asset} wallet", enrollmentGrant: "Signed funding grant",
    enrollmentProof: "Signed proof from your local wallet", getEnrollment: "Download enrollment offer",
    finishEnrollment: "Submit registration", enrollmentSaved: "Open the offer in your local wallet to authorize registration.",
    enrollmentReported: "The gateway reported registration. Verify a certified account proof before spending.",
    payment: "Submit a signed {asset} payment", signedFile: "Signed transaction file", submit: "Send to gateway",
    verifiedProfile: "The {asset} network profile matches your commitment.", proofSaved: "Witnessed proofs verified and downloaded.",
    error_gateway: "Use an HTTPS gateway origin without credentials, a path or a query.",
    error_settlement_pending: "No recent witnessed proof is available. If the payment is pending, try again after " +
      "certification. For an older payment, verify its transaction ID in an authenticated native archive.",
    error_relay: "The selected gateway did not accept the request.", reported: "The gateway reported acceptance. Check a certified receipt for settlement.",
  },
  fr: { ...fr, title: "Relais public", gatewayTitle: "Choisir une passerelle HTTPS", gateway: "Adresse de la passerelle",
    intro: "Inscrivez un portefeuille {asset}, téléchargez des preuves publiques ou soumettez un paiement {asset} signé.",
    accounts: "Identifiants des comptes séparés par des espaces", fetchProof: "Vérifier et télécharger les preuves",
    enrollmentTitle: "Inscrire un portefeuille {asset}", enrollmentGrant: "Autorisation de financement signée",
    enrollmentProof: "Preuve signée par votre portefeuille local", getEnrollment: "Télécharger l’offre d’inscription",
    finishEnrollment: "Soumettre l’inscription", enrollmentSaved: "Ouvrez l’offre dans votre portefeuille local pour autoriser l’inscription.",
    enrollmentReported: "La passerelle signale une inscription. Vérifiez une preuve de compte certifiée avant de dépenser.",
    payment: "Soumettre un paiement {asset} signé", signedFile: "Fichier de transaction signé", submit: "Envoyer à la passerelle",
    verifiedProfile: "Le profil du réseau {asset} correspond à votre empreinte.", proofSaved: "Les preuves attestées ont été vérifiées et téléchargées.",
    error_gateway: "Utilisez une origine HTTPS sans identifiants, chemin ni paramètres.",
    error_settlement_pending: "Aucune preuve récente attestée n’est disponible. Si le paiement est en attente, " +
      "réessayez après sa certification. Pour un paiement plus ancien, vérifiez son identifiant dans une archive native authentifiée.",
    error_relay: "La passerelle choisie a refusé la requête.", reported: "La passerelle signale une acceptation. Vérifiez un reçu certifié pour confirmer le règlement.",
  },
};
const get = (id) => document.getElementById(id);
const now = () => BigInt(Math.floor(Date.now() / 1000));
let locale = navigator.language.toLowerCase().startsWith("fr") ? "fr" : "en";
let copy = words[locale];
let statusKey = "";
let network, previous, reviewed, enrollment, operation = 0, profileOperation = 0;

function showStatus(key, error = false) {
  statusKey = key;
  get("status").textContent = phrase(copy, key, network);
  get("status").classList.toggle("error", error);
}

function bind(id, action) {
  const element = get(id);
  element.addEventListener(element.tagName === "FORM" ? "submit" : "click", async (event) => {
    event.preventDefault();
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
  operation++;
  reviewed = undefined;
  get("review").hidden = true;
  get("receipt-id").hidden = true;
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
    clearReview();
    clearEnrollment();
  });
  get("envelope").addEventListener("change", clearReview);
  get("enrollment-offer").addEventListener("change", () => {
    operation++;
    clearEnrollment();
    get("receipt-id").hidden = true;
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
    profileOperation++;
    network = previous = undefined;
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
    download("sovereign-browser-checkpoint.json", packet);
    showStatus("proofSaved");
  });
  bind("enrollment-offer", async (selected) => {
    clearEnrollment();
    get("receipt-id").hidden = true;
    const host = gateway();
    const card = await inputFile("enrollment-card", 128 * 1024);
    const grant = await inputFile("enrollment-grant", 128 * 1024);
    if (selected !== operation) return;
    check(card.schema === "cryptogenesis.wallet.receive.v1" && card.chain_id === network.chain, "network");
    const offered = await request(host + "/v1/enrollment/offer", canonical({ card, grant }));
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
    const result = await request(host + "/v1/enrollment/complete", canonical({ card, grant, request: quote, proofs }));
    if (selected !== operation) return;
    showEnrollmentReceipt(result);
    clearEnrollment();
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
    reviewed = { host, item };
    get("review").hidden = false;
    render();
  });
  bind("submit", async (selected) => {
    check(reviewed && gateway() === reviewed.host, "gateway");
    const transaction = canonical(reviewed.item);
    const id = shaHex(encode(transaction));
    const result = await request(reviewed.host + "/v1/transactions", transaction);
    if (selected !== operation) return;
    check(result.id === id && ["queued", "certified"].includes(result.state), "relay");
    get("receipt-id").hidden = false;
    get("receipt-id").textContent = id;
    setSettlementTarget(result);
    get("review").hidden = true;
    reviewed = undefined;
    showStatus("reported");
  });
  get("settlement").addEventListener("input", () => { operation++; });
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
