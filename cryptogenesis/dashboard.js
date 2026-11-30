"use strict";
let language = "en";
let lastState = null;
let lastReport = null;
const $ = id => document.getElementById(id);
const words = (en, fr) => language === "en" ? en : fr;
const schemes = [
  ["Ed25519", "Elliptic curves", "Courbes elliptiques", "elliptic-curve"],
  ["ML-DSA-65", "Module lattices", "Réseaux modulaires", "lattice"],
  ["SLH-DSA-SHA2-128f", "Hash-based signatures", "Signatures fondées sur le hachage", "hash-based"]
];
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function render() {
  document.documentElement.lang = language;
  document.querySelectorAll("[data-en]").forEach(node => {
    const pieces = node.dataset[language].split("<br>");
    node.replaceChildren();
    pieces.forEach((piece, i) => { if (i) node.append(document.createElement("br")); node.append(document.createTextNode(piece)); });
  });
  $("language").textContent = language === "en" ? "FR" : "EN";
  if (!lastState) return;
  const state = lastState.state;
  const retired = new Set(state.retired_families);
  $("height").textContent = lastState.height;
  $("families").textContent = 3 - retired.size;
  $("chain-id").textContent = lastState.chain_id;
  $("tip").textContent = lastState.tip;
  $("connection").textContent = words("Verified local state", "État local vérifié") + " · " + lastState.validator;
  $("connection").parentElement.classList.add("ready");
  $("anchor-status").textContent = lastState.trust
    ? (lastState.trust.history_anchor_checked
      ? words("The supplied history checkpoint matched. Its independent trust and freshness remain operator responsibilities.", "Le point de contrôle fourni correspond à l'historique. Sa provenance indépendante et sa fraîcheur restent à vérifier par l'opérateur.")
      : words("Archive replayed. No history checkpoint beyond genesis was supplied; this view does not establish independent historical trust.", "Archive rejouée. Aucun point de contrôle au-delà de la genèse n'a été fourni ; cette vue n'établit pas une confiance historique indépendante."))
    : words("Live validator state derives from its pinned genesis and retained local store.", "L'état du validateur repose sur sa genèse de confiance et son stockage local conservé.");
  $("defenses").replaceChildren();
  schemes.forEach(([name, en, fr, family]) => {
    const row = element("div", undefined, "defense");
    const text = element("div"); text.append(element("strong", name), element("small", words(en, fr)));
    row.append(text, element("span", retired.has(family) ? words("RETIRED", "RETIRÉE") : words("ACTIVE", "ACTIVE"), "tag" + (retired.has(family) ? " retired" : "")));
    $("defenses").append(row);
  });
  $("accounts").replaceChildren();
  Object.entries(state.accounts).forEach(([name, account]) => {
    const row = element("tr");
    row.append(element("td", name), element("td", account.balance.toLocaleString(language)), element("td", "v" + account.policy.version + " · " + account.policy.threshold + "/" + Object.keys(account.policy.keys).filter(key => !retired.has(schemes.find(s => s[0].toLowerCase() === key)?.[3])).length));
    $("accounts").append(row);
  });
  const cases = [...(lastReport?.checks || []), ...(lastReport?.forgery_lab?.cases || [])];
  $("checks").textContent = cases.length ? cases.filter(test => test.passed).length + " / " + cases.length : "—";
  $("check-description").textContent = cases.length ? words("Recorded acceptance checks", "Vérifications enregistrées") : words("No experiment report loaded", "Aucun rapport chargé");
  $("evidence-list").replaceChildren();
  if (!cases.length) $("evidence-list").append(element("p", words("Run the delivery experiment to produce evidence.", "Exécuter l'expérience pour produire les résultats."), "note"));
  cases.forEach(test => {
    const row = element("div", undefined, "case" + (test.passed ? "" : " fail"));
    row.append(element("span", test.passed ? "✓" : "×", "case-marker"));
    const text = element("div", test.name.replaceAll("_", " "));
    if (test.expected) text.append(element("small", words("Expected / observed: ", "Attendu / observé : ") + test.expected + " / " + test.observed));
    row.append(text); $("evidence-list").append(row);
  });
}
async function refresh() {
  $("refresh").disabled = true;
  try {
    const [stateResponse, reportResponse] = await Promise.all([fetch("/state"), fetch("/report")]);
    if (!stateResponse.ok || !reportResponse.ok) throw new Error("Local service unavailable");
    lastState = await stateResponse.json(); lastReport = await reportResponse.json(); render();
  } catch {
    $("connection").textContent = words("Local service unavailable. Displayed evidence may be stale.", "Service local indisponible. Les données affichées peuvent être anciennes.");
    $("connection").parentElement.classList.remove("ready");
  } finally { $("refresh").disabled = false; }
}
$("language").addEventListener("click", () => { language = language === "en" ? "fr" : "en"; render(); });
$("refresh").addEventListener("click", refresh);
refresh();
