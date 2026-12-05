import { dec, evaluateWorkload, WorkloadInputError } from "./model.mjs";
import { modelSha256 } from "./identity.mjs";

const en = {
  title: "Civilization 100T Workbench", intro: "Run an exact workload model using independently bounded economic domains.",
  settings: "Workload settings", assumed: "One slower action per minute. All participants in the modeled population are active.",
  population: "Logical population", machinePct: "Machine-speed participation (%)", rate: "Actions per machine per second",
  capacity: "Assumed local service per second", maxResidents: "Declared residents per domain", crossBP: "Remote intentions (basis points)",
  linkBits: "Link bits per second per domain", roundBytes: "Combined bytes per remote round",
  queueMinutes: "Pending window in service minutes", distance: "One-way distance", units: "Distance unit",
  horizonMinutes: "Simulation duration (1–10,080 minutes)", mode: "Network condition", steady: "Steady",
  stress: "Short burst during a two-hour partition", permanent: "Permanent partition after one hour",
  evaluate: "Evaluate model", download: "Download JSON", result: "Modeled outcomes",
  offered: "Offered intentions", completed: "Completed effects", pending: "Pending remote work", refused: "Refused intentions",
  resources: "Resource envelope and accounting", domains: "Logical domains", admitted: "Admitted intentions",
  remote: "Completed remote effects", offline: "Local effects during partition",
  linkCapacity: "Remote launches per minute per domain", propagation: "Round-trip propagation floor (minutes)",
  checks: "Executed workload checks", complete: "Accounting reconciled. The model completed every offered intention.",
  incomplete: "Accounting reconciled. Some offered work remains pending or was refused.",
  overload: "Sustained remote demand exceeds an outbound link in at least one domain group.",
  invalid: "Enter a valid whole number or a supported option for", failed: "The model could not reconcile the scenario.",
  limits: "Logical cohorts use hypothetical service rates and identical outbound links. Results establish model accounting only. Native throughput, physical capacity and monetary settlement require separate evidence.",
};
const fr = {
  title: "Atelier Civilization 100T", intro: "Exécutez un modèle exact de charge, réparti en domaines économiques aux ressources bornées.",
  settings: "Paramètres de charge", assumed: "Une action lente par minute. Tous les participants de la population modélisée sont actifs.",
  population: "Population logique", machinePct: "Participation à vitesse machine (%)", rate: "Actions par machine par seconde",
  capacity: "Capacité locale supposée par seconde", maxResidents: "Résidents déclarés par domaine", crossBP: "Intentions distantes (points de base)",
  linkBits: "Débit par domaine (bits/s)", roundBytes: "Octets combinés par échange distant",
  queueMinutes: "Fenêtre d’attente en minutes de service", distance: "Distance aller simple", units: "Unité de distance",
  horizonMinutes: "Durée de simulation (1 à 10 080 minutes)", mode: "Condition réseau", steady: "Stable",
  stress: "Pointe brève pendant une partition de deux heures", permanent: "Partition permanente après une heure",
  evaluate: "Évaluer le modèle", download: "Télécharger le JSON", result: "Résultats modélisés",
  offered: "Intentions offertes", completed: "Effets achevés", pending: "Travail distant en attente", refused: "Intentions refusées",
  resources: "Ressources et rapprochement comptable", domains: "Domaines logiques", admitted: "Intentions admises",
  remote: "Effets distants achevés", offline: "Effets locaux pendant la partition",
  linkCapacity: "Envois distants par minute et par domaine", propagation: "Délai minimal aller-retour (minutes)",
  checks: "Vérifications de charge exécutées", complete: "Comptabilité rapprochée. Le modèle a achevé toutes les intentions offertes.",
  incomplete: "Comptabilité rapprochée. Une partie du travail reste en attente ou a été refusée.",
  overload: "Dans au moins un groupe de domaines, la demande distante soutenue dépasse le débit sortant.",
  invalid: "Saisissez un entier valide ou une option prise en charge pour", failed: "Le modèle n’a pas pu rapprocher le scénario.",
  limits: "Les cohortes logiques utilisent des capacités supposées et des liens sortants identiques. Les résultats portent sur le modèle. Le débit natif, les ressources physiques et les règlements exigent des preuves distinctes.",
};

const form = document.getElementById("scenario");
const errorMessage = document.getElementById("error");
const outcome = document.getElementById("outcome");
const save = document.getElementById("save");
const language = document.getElementById("language");
let french = new URLSearchParams(location.search).get("lang") === "fr";
let report;
let error;

function translate() {
  const words = french ? fr : en;
  document.documentElement.lang = french ? "fr" : "en";
  document.title = `SOVEREIGN Ω · ${words.title}`;
  for (const element of document.querySelectorAll("[data-text]")) element.textContent = words[element.dataset.text];
  for (const element of document.querySelectorAll("[data-label]")) element.setAttribute("aria-label", words[element.dataset.label]);
  language.textContent = french ? "English" : "Français";
  language.lang = french ? "en" : "fr";
  display();
}

function display() {
  const words = french ? fr : en;
  errorMessage.hidden = !error;
  if (error) {
    errorMessage.textContent = error instanceof WorkloadInputError
      ? `${words.invalid} « ${words[error.field] ?? words.units} ».` : words.failed;
  }
  outcome.hidden = !report;
  save.disabled = !report;
  if (!report) return;
  const format = new Intl.NumberFormat(french ? "fr-CA" : "en-CA");
  const { modeled } = report;
  const values = {
    offered: report.offered, completed: report.completed, pending: report.pending, refused: report.refused,
    domains: modeled.domains, admitted: report.admitted, remote: modeled.totals.remoteDone,
    offline: modeled.totals.offlineLocal, linkCapacity: report.linkLaunchesPerMinutePerDomain,
    propagation: report.roundTripMinutes, checks: modeled.checks,
  };
  for (const [id, value] of Object.entries(values)) document.getElementById(id).textContent = format.format(value);
  document.getElementById("status").textContent = report.declaredServiceComplete ? words.complete : words.incomplete;
  document.getElementById("overload").hidden = !report.wireOverload;
}

function evaluate() {
  report = undefined;
  error = undefined;
  try {
    report = { ...evaluateWorkload(Object.fromEntries(new FormData(form))), modelSha256 };
  } catch (failure) {
    error = failure;
  }
  display();
}

form.addEventListener("submit", (event) => { event.preventDefault(); evaluate(); });
form.addEventListener("input", () => { report = undefined; error = undefined; display(); });
language.addEventListener("click", () => { french = !french; translate(); });
save.addEventListener("click", () => {
  if (!report) return;
  const url = URL.createObjectURL(new Blob([dec(report)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "civilization-100t-modeled-workload.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
translate();
evaluate();
