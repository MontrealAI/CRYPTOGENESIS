# SOVEREIGN Ω competitive measurement / Mesures comparatives

Use the paired report for a preregistered comparison with the same offered workload in both arms. The report covers execution, complete Layer 1 service, complete Layer 2 service and productive service as separate experiments. Run equal-resource and equal-cost experiments separately. Keep the complete service, security assumptions, artifacts, resource budgets, price basis, oracle, primary cases, held-out cases, trial order and measurement windows fixed before collecting results.

## Reproduce a report

Run from the repository root with Python 3.12 or later. Keep one directory per experiment. Obtain the hashes of the plan, observations and optional review from their retained records before accepting the supplied files.

```sh
python -m qualification.superiority.paired /evidence/plan.json /evidence/observations.json \
  --plan-sha256 "$PLAN_SHA256" --observations-sha256 "$OBSERVATIONS_SHA256" \
  --review /evidence/comparability-review.json --review-sha256 "$REVIEW_SHA256" \
  > paired-report.json
python -m unittest discover -s tests -p test_paired_qualification.py
```

The program checks the retained bytes and calculates the comparison. Reviewers must independently verify the evidence and the identity, eligibility and signature of the acceptance record. Omit both review arguments when that record is unavailable. The report will still show measured observations, with comparative verdicts blocked.

| Input | Required contents |
| --- | --- |
| `sovereign.paired-measurement-plan.v1` | `lane` is `execution`, `l1-service`, `l2-service` or `productive-service`. `comparison_budget` is `equal-resources` or `equal-cost`. The plan binds `service_sha256`, `budget_sha256`, `oracle_sha256`, `prices_sha256`, `cost_unit`, exact `candidate` and `reference` implementations, and `cases`. Each implementation has `name`, `version`, `config_sha256` and `artifact_sha256`. |
| Case | Include `id`, `split`, `workload_sha256`, `schedule_sha256`, `offer_count`, `window_start_ns`, `window_end_ns`, `drain_end_ns` and `trials`. A case has one common schedule and distinct seeds. Each trial fixes `id`, `seed` and which arm runs `first`. Register at least one `primary` and one separate `held-out` workload. |
| `sovereign.paired-observations.v1` | Bind `plan_sha256`. The `cases` use the registered IDs, with each observed trial containing its enrolled `id`, `seed`, `first` and `arms`. Each arm binds the actual artifact, configuration, raw evidence, trace and trace hash. It records `finality_kind`, `invariants`, coverage counts, resource counters and costs. Field names and controlled values are in the module and executable fixture. |
| `sovereign.paired-comparability-review.v1` | Bind `plan_sha256`, `observations_sha256` and `review_evidence_sha256`. The `conditions` cover prospective registration, equivalent service, matched budget and independent reproduction. Each must be `PASS` to make a comparative claim. |

Each observer writes a JSONL trace beside `observations.json`. For each offered operation, record `id`, `offer_ns`, `expect`, `admitted_ns`, `result_ns`, `outcome`, `proof_sha256` and `oracle`. Offer times are monotonic offsets from the registered time origin. The schedule hash is SHA-256 over each `cryptogenesis.codec.canonical([id, offer_ns, expect])` followed by LF, in offer order. Use one record for each enrolled offer. Use the same economic identity across retries and retain attempt detail in the referenced raw evidence. Record missing timestamps as `null`. Retain refusals, failures, timeouts and preliminary inclusions. A finalized outcome requires observed admission and a pinned application proof. In Layer 1 that proof must include consensus finality. Layer 2 and productive-service comparisons require verification at the registered settlement boundary.

The report counts correctly finalized outcomes in the measurement window, including enrolled warm-up work that finishes inside it. Latency starts at the original offer and includes admission delay. The report shows nearest-rank P50, P95, P99 and worst observed latency. A valid in-window offer without verified finality by the drain deadline blocks the P95 verdict. Complete cost includes the warm-up, measurement and drain periods and uses the total correct finalized outcomes across those periods as the denominator. Record integer costs in the common registered unit. Price compute, energy, storage, networking, verification and recovery, labor, security capital and external services once each. Use `null` for missing cost or telemetry. Use zero only for measured or reviewed zero. Retain CPU, peak resident memory, persistent state and writes, network traffic, energy and operator time. Valueless fee denominations cannot supply an exchange rate.

Ratios are candidate divided by reference within each pair. The report uses the tightest distribution-free order-statistic interval with at least 95% coverage for the median of independent paired ratios. At least six independent pairs are needed. Every case is reported separately. The interval must clear the registered 2× throughput, 0.5× P95 latency or 0.7× complete cost threshold to pass that metric. An interval that crosses the threshold yields `ABSTAIN`. An essential integrity or conformance failure blocks a favorable performance verdict. Retain all cases, including adverse and incomplete runs, when reporting a campaign.

## Français

Préenregistrer les ressources, le service, le seuil de finalité, la méthode de réconciliation et les scénarios principal et réservé. Employer les mêmes offres sur les deux systèmes. Exécuter séparément les comparaisons à ressources égales et à coût égal, et distinguer l’exécution, la couche 1, la couche 2 et le service productif. Conserver les artefacts, les configurations, les prix, les graines et l’ordre des essais. Faire authentifier la preuve de comparabilité et sa signature par un examinateur admissible.

La commande ci-dessus calcule le débit utile finalisé, les quantiles P50, P95 et P99, le pire délai observé et le coût complet par résultat correct. Le délai part de l’offre initiale et comprend l’admission. Une offre valide sans finalité vérifiée à la fin du délai de vidange bloque le verdict P95. Le dénominateur du coût comprend les résultats valides finalisés pendant le préchauffage, la mesure et la vidange. Un coût manquant reste non renseigné (`null`). Zéro désigne une valeur effectivement établie. Le rapport conserve les refus, les échecs, les inclusions préliminaires et les expirations.

Les ratios sont calculés par paire et accompagnés d’un intervalle d’au moins 95 % pour la médiane. Le débit doit atteindre 2× celui du comparateur. Le P95 et le coût complet doivent atteindre au plus 0,5× et 0,7× leurs références respectives. Un résultat incertain donne `ABSTAIN`. Une revue absente ou une atteinte à l’intégrité bloque le verdict comparatif. Les essais du module vérifient les calculs et les refus avec des données synthétiques. L’acceptation opérationnelle relève du registre officiel et des preuves réelles conservées.
