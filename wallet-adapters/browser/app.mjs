import { en, fr, phrase } from "./copy.mjs";
import { deriveKeys, clearKeys, makeWords } from "./keys.mjs";
import { verifyBundledNetwork, verifyProfile, verifyCheckpoint } from "./checkpoint.mjs";
import { address, amountFromText, authorizeRegistration, authorizeTransfer, findAccount, formatAmount,
  receivingCard, reviewRegistration, reviewTransfer } from "./wallet.mjs";
import { verifyRelease } from "./release.mjs";
import { verifySettlement } from "./settlement.mjs";
import { canonical, check, fields, parseWire, wireLimit } from "./wire.mjs";

const get = (id) => document.getElementById(id);
const now = () => BigInt(Math.floor(Date.now() / 1000));
let locale = navigator.language.toLowerCase().startsWith("fr") ? "fr" : "en";
let copy = locale === "fr" ? fr : en;
let network, account, packet, pendingReview, registration, words, keys, lastCheckpoint, software;
let releaseOperation = 0;
let walletOperation = 0;
const receipts = new Map();
const statuses = new Map();

function show(id, visible = true) {
  get(id).hidden = !visible;
}

function status(id, key, error = false) {
  statuses.set(id, key);
  get(id).textContent = phrase(copy, key, network);
  get(id).classList.toggle("error", error);
}

function report(id, error) {
  const key = "error_" + error.message;
  status(id, Object.hasOwn(copy, key) ? key : "error_format", true);
}

function refresh() {
  copy = locale === "fr" ? fr : en;
  document.documentElement.lang = locale;
  document.title = copy.title;
  document.querySelectorAll("[data-t]").forEach((element) => {
    element.textContent = phrase(copy, element.dataset.t, network);
  });
  for (const [id, key] of statuses) get(id).textContent = phrase(copy, key, network);
  show("settlement", Boolean(network));
  renderAccount();
}

function bind(id, handler) {
  const element = get(id);
  const form = element.tagName === "FORM";
  element.addEventListener(form ? "submit" : "click", async (event) => {
    event.preventDefault();
    try {
      await handler();
    } catch (error) {
      report(id === "release-form" ? "release-status" : "wallet-status", error);
    }
  });
}

async function readFile(id) {
  const file = get(id).files[0];
  check(file && file.size <= wireLimit);
  return parseWire(new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await file.arrayBuffer()));
}

function download(name, value) {
  const url = URL.createObjectURL(new Blob([canonical(value)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function units(atoms) {
  const text = formatAmount(atoms, network.decimals);
  return (locale === "fr" ? text.replace(".", ",") : text) + " " + network.symbol;
}

function renderAccount() {
  if (!account) return;
  const current = packet?.accounts[account.active];
  const canEnroll = !current && !account.matchError;
  get("account-id").textContent = account.active ?? account.initial;
  get("match-status").textContent = account.matchError ? copy["error_" + account.matchError] :
    copy[current ? "registered" : packet ? "wrongAccount" : "unregistered"];
  show("receive-card", canEnroll);
  show("registration", canEnroll);
  show("address-line", Boolean(current));
  show("balance-row", Boolean(current));
  show("payment", Boolean(current));
  if (current) {
    get("receive-address").value = address(network.chain, account.active);
    get("balance").textContent = units(current.balance);
  } else {
    get("receive-address").value = "";
    get("balance").textContent = "";
  }
}

function clearReview() {
  pendingReview = undefined;
  show("review", false);
}

function clearRegistration() {
  registration = undefined;
  show("registration-review", false);
}

function clearCheckpoint() {
  packet = undefined;
  account.active = null;
  clearReview();
  clearRegistration();
  renderAccount();
}

function acceptCheckpoint(verified) {
  const sameHeight = verified.statement.height === lastCheckpoint?.height;
  lastCheckpoint = verified.statement;
  packet = undefined;
  account.active = null;
  try {
    // A different selection of account proofs cannot resolve ambiguity already seen at this height.
    check(!(sameHeight && account.matchError === "account_ambiguous"), "account_ambiguous");
    account.active = findAccount(verified, keys);
    check(account.active !== null || !Object.hasOwn(verified.accounts, account.initial), "account");
    account.matchError = null;
    packet = verified;
  } catch (error) {
    account.matchError = error.message;
    throw error;
  } finally {
    renderAccount();
  }
}

function lock() {
  walletOperation++;
  clearKeys(keys);
  account = packet = words = keys = undefined;
  clearReview();
  clearRegistration();
  get("words-display").replaceChildren();
  for (const id of ["create-form", "recover-form", "checkpoint", "registration", "transfer", "settlement"]) get(id).reset();
  for (const id of ["create-form", "recover-form", "identity", "payment"]) show(id, false);
  get("account-id").textContent = "";
  get("receive-address").value = "";
  get("balance").textContent = "";
  get("settlement-record").textContent = "";
  show("entry", Boolean(network));
}

function openWords(phrase, secret, index) {
  const derived = deriveKeys(phrase, secret, network.chain, index);
  const initial = receivingCard(network.chain, derived).account;
  lock();
  keys = derived;
  account = { initial, active: null, matchError: null };
  show("entry", false);
  show("identity");
  renderAccount();
  status("wallet-status", "");
}

function showReview() {
  const payload = pendingReview.body.payload;
  get("review-recipient").textContent = address(network.chain, payload.to);
  get("review-amount").textContent = units(payload.amount);
  get("review-fee").textContent = units(pendingReview.fee);
  get("review-total").textContent = units(payload.amount + pendingReview.fee);
  get("review-height").textContent = packet.statement.height.toString();
  show("review");
}

if (window.top === window.self) {
  get("language").value = locale;
  get("language").addEventListener("change", () => {
    locale = get("language").value;
    refresh();
    if (pendingReview) showReview();
  });
  if (location.protocol === "file:") {
    show("wallet");
    const bundled = get("bundled-network");
    if (bundled) {
      show("network", false);
      try {
        network = verifyBundledNetwork(bundled);
        show("entry");
      } catch (error) {
        report("wallet-status", error);
      }
    }
    bind("network", async () => {
      const pin = get("profile-pin").value.trim();
      lock();
      network = lastCheckpoint = undefined;
      show("entry", false);
      show("settlement", false);
      const operation = walletOperation;
      const profile = await readFile("profile");
      if (operation !== walletOperation) return;
      network = verifyProfile(profile, pin);
      show("entry");
      refresh();
      status("wallet-status", "");
    });
    get("network").addEventListener("input", () => {
      lock();
      network = lastCheckpoint = undefined;
      show("entry", false);
      refresh();
    });
    bind("create", () => {
      words = makeWords();
      const items = words.split(" ").map((word) => {
        const item = document.createElement("li");
        item.textContent = word;
        return item;
      });
      get("words-display").replaceChildren(...items);
      get("create-form").reset();
      show("recover-form", false);
      get("recover-form").reset();
      show("create-form");
    });
    bind("recover", () => {
      words = undefined;
      get("words-display").replaceChildren();
      get("create-form").reset();
      show("create-form", false);
      show("recover-form");
      get("words-input").focus();
    });
    bind("create-form", () => {
      const secret = get("create-secret").value;
      check(secret === get("create-confirm").value, "secret");
      check(get("backed-up").checked && words, "words");
      openWords(words, secret, 0);
    });
    bind("recover-form", () => {
      try {
        openWords(get("words-input").value, get("recover-secret").value, Number(get("key-index").value));
      } finally {
        get("words-input").value = get("recover-secret").value = "";
      }
    });
    bind("lock", () => {
      lock();
      status("wallet-status", "");
    });
    window.addEventListener("pagehide", lock);
    bind("receive-card", () => download("sovereign-receive.json", receivingCard(network.chain, keys)));
    get("checkpoint-file").addEventListener("change", () => {
      walletOperation++;
      clearCheckpoint();
    });
    bind("checkpoint", async () => {
      const operation = ++walletOperation;
      clearCheckpoint();
      const value = await readFile("checkpoint-file");
      if (operation !== walletOperation) return;
      acceptCheckpoint(verifyCheckpoint(network, value, now(), lastCheckpoint));
      status("wallet-status", "");
    });
    get("registration-file").addEventListener("change", () => {
      walletOperation++;
      clearRegistration();
    });
    bind("registration", async () => {
      clearReview();
      clearRegistration();
      const operation = ++walletOperation;
      const value = await readFile("registration-file");
      if (operation !== walletOperation) return;
      let request = value;
      let witnessed = packet;
      if (value.schema === "cryptogenesis.wallet.enrollment-offer.v1") {
        fields(value, ["schema", "request", "checkpoint"]);
        request = value.request;
        witnessed = verifyCheckpoint(network, value.checkpoint, now(), lastCheckpoint);
      }
      check(witnessed, "proof");
      if (witnessed !== packet) acceptCheckpoint(witnessed);
      const review = reviewRegistration(network, witnessed, keys, request, now());
      registration = { request, id: review.id };
      get("registration-sponsor").textContent = review.body.actor;
      get("registration-amount").textContent = units(review.body.payload.amount);
      get("registration-fee").textContent = units(review.body.payload.fee);
      show("registration-review");
    });
    bind("registration-sign", () => {
      const fragments = authorizeRegistration(network, packet, keys, registration.request, registration.id, now());
      download("sovereign-registration-proof.json", fragments);
      clearRegistration();
      status("wallet-status", "registrationSigned");
    });
    get("transfer").addEventListener("input", clearReview);
    bind("transfer", () => {
      clearReview();
      const text = get("amount").value.trim();
      const amount = amountFromText(locale === "fr" ? text.replace(",", ".") : text, network.decimals);
      pendingReview = reviewTransfer(network, packet, keys, get("recipient").value.trim(), amount, now());
      showReview();
    });
    bind("sign", () => {
      const result = authorizeTransfer(network, packet, keys, pendingReview, now());
      get("settlement-id").value = result.id;
      get("settlement-record").textContent = "";
      download("sovereign-signed-" + result.id.slice(0, 12) + ".json", result.envelope);
      clearReview();
      status("wallet-status", "signed");
    });
    get("settlement").addEventListener("input", () => {
      walletOperation++;
      get("settlement-record").textContent = "";
    });
    bind("settlement", async () => {
      check(network, "network");
      const operation = ++walletOperation;
      const id = get("settlement-id").value.trim();
      get("settlement-record").textContent = "";
      const proof = await readFile("settlement-file");
      if (operation !== walletOperation) return;
      const confirmed = verifySettlement(network, proof, id, now(), lastCheckpoint);
      lastCheckpoint = confirmed.statement;
      if (account && packet?.statement.height !== lastCheckpoint.height) clearCheckpoint();
      get("settlement-record").textContent = confirmed.id + " · " +
        phrase(copy, "settlementHeight", network) + " " + confirmed.height.toString();
      status("wallet-status", "settlementVerified");
    });
  } else {
    show("hosted");
  }
  get("release-form").addEventListener("input", () => {
    releaseOperation++;
    software = undefined;
    status("release-status", "");
    show("release-details", false);
    show("release-receipt", false);
  });
  bind("release-form", async () => {
    const operation = ++releaseOperation;
    const pin = get("release-pin").value.trim();
    const target = get("release-target").value;
    const file = get("release-package").files[0];
    check(file);
    const key = pin + ":" + target;
    const retained = receipts.get(key);
    software = undefined;
    show("release-details", false);
    show("release-receipt", false);
    status("release-status", "checkRelease");
    const [policy, approval, previous] = await Promise.all([
      readFile("release-policy"), readFile("release-approval"),
      get("release-previous").files.length ? readFile("release-previous") : null,
    ]);
    if (operation !== releaseOperation) return;
    try {
      const result = await verifyRelease(policy, pin, approval, file, target, now(), previous);
      if (retained) {
        const { receipt } = result;
        check(receipt.sequence >= retained.sequence && receipt.verified_at >= retained.verified_at &&
          (receipt.sequence !== retained.sequence || receipt.manifest === retained.manifest), "rollback");
      }
      if (operation !== releaseOperation) return;
      software = result;
      receipts.set(key, result.receipt);
      get("release-details").textContent = file.name + " · " + result.release + " · SHA-256 " + result.sha256;
      show("release-details");
      show("release-receipt");
      status("release-status", "verified");
    } catch (error) {
      if (operation === releaseOperation) throw error;
    }
  });
  bind("release-receipt", () => download("sovereign-release-receipt.json", software.receipt));
  refresh();
}
