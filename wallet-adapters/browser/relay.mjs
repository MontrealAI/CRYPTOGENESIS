import { en, fr } from "./copy.mjs";
import { verifyBundledNetwork, verifyProfile, verifyCheckpoint } from "./checkpoint.mjs";
import { formatAmount } from "./wallet.mjs";
import { accountPattern, canonical, check, encode, fields, integer, matches, parseWire, shaHex,
  wireLimit } from "./wire.mjs";

const words = {
  en: { ...en, title: "Public relay", gatewayTitle: "Select an HTTPS gateway", gateway: "Gateway address",
    intro: "Download public proofs or submit a signed TEST payment to a gateway you choose.",
    accounts: "Account IDs separated by spaces", fetchProof: "Verify and download proofs",
    payment: "Submit a signed TEST payment", signedFile: "Signed transaction file", submit: "Send to gateway",
    verifiedProfile: "The TEST network profile matches your commitment.", proofSaved: "Witnessed proofs verified and downloaded.",
    error_gateway: "Use an HTTPS gateway origin without credentials, a path or a query.",
    error_relay: "The selected gateway did not accept the request.", reported: "The gateway reported acceptance. Check a certified receipt for settlement.",
  },
  fr: { ...fr, title: "Relais public", gatewayTitle: "Choisir une passerelle HTTPS", gateway: "Adresse de la passerelle",
    intro: "Téléchargez les preuves publiques ou soumettez un paiement TEST signé à la passerelle de votre choix.",
    accounts: "Identifiants des comptes séparés par des espaces", fetchProof: "Vérifier et télécharger les preuves",
    payment: "Soumettre un paiement TEST signé", signedFile: "Fichier de transaction signé", submit: "Envoyer à la passerelle",
    verifiedProfile: "Le profil du réseau TEST correspond à votre empreinte.", proofSaved: "Les preuves attestées ont été vérifiées et téléchargées.",
    error_gateway: "Utilisez une origine HTTPS sans identifiants, chemin ni paramètres.",
    error_relay: "La passerelle choisie a refusé la requête.", reported: "La passerelle signale une acceptation. Vérifiez un reçu certifié pour confirmer le règlement.",
  },
};
const get = (id) => document.getElementById(id);
const now = () => BigInt(Math.floor(Date.now() / 1000));
let locale = navigator.language.toLowerCase().startsWith("fr") ? "fr" : "en";
let copy = words[locale];
let statusKey = "";
let network, previous, reviewed, operation = 0, profileOperation = 0;

function showStatus(key, error = false) {
  statusKey = key;
  get("status").textContent = copy[key] ?? "";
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

async function request(url, body) {
  const response = await fetch(url, {
    credentials: "omit", redirect: "error", referrerPolicy: "no-referrer", cache: "no-store",
    signal: AbortSignal.timeout(15000),
    ...(body ? { method: "POST", headers: { "Content-Type": "application/json" }, body } : {}),
  });
  check(response.ok && response.body, "relay");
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

function render() {
  document.documentElement.lang = locale;
  document.title = copy.title;
  document.querySelectorAll("[data-t]").forEach((element) => { element.textContent = copy[element.dataset.t]; });
  get("status").textContent = copy[statusKey] ?? "";
  if (!reviewed) return;
  const payload = reviewed.item.body.payload;
  const unit = (amount) => {
    const text = formatAmount(amount, network.decimals);
    return (locale === "fr" ? text.replace(".", ",") : text) + " TEST";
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

if (window.top === window.self) {
  get("language").value = locale;
  get("language").addEventListener("change", () => {
    locale = get("language").value;
    copy = words[locale];
    render();
  });
  get("gateway").addEventListener("input", clearReview);
  get("envelope").addEventListener("change", clearReview);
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
    clearReview();
  });
  bind("network", async () => {
    const selected = ++profileOperation;
    const pin = get("pin").value.trim();
    const value = await inputFile("profile");
    if (selected !== profileOperation) return;
    network = verifyProfile(value, pin);
    get("actions").hidden = false;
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
    const url = URL.createObjectURL(new Blob([canonical(packet)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "sovereign-browser-checkpoint.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showStatus("proofSaved");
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
    get("review").hidden = true;
    reviewed = undefined;
    showStatus("reported");
  });
  get("language").value = locale;
  render();
}
