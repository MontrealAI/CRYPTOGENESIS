# EMERGENCE correlated-outage readiness instrument

ASCENSION authenticates individual evidence and stages valueless peers. Its deployment preflight counts the role losses caused by each declared single failure domain. A deployment can pass every singleton and still lose finality, witness quorum, or checkpoint publication after two linked losses. This instrument finds those finite-model boundaries and ranks only the repair options an operator already declared admissible.

Each declared role has alternative routes. A route is usable only when every dependency on it survives. A role contributes at most one seat to each quorum even when multiple routes remain. Every requirement must hold. The verifier treats equal domain IDs as the same loss and checks every permitted union of failed domains. It identifies the first inclusion-minimal outages and replays every affordable combination of eligible route additions. The least-cost repair breaks ties by fewer options and then by ordered option IDs. A null repair is a verified absence under the declared options, budget, and failure model.

The constructor compiles maximum-size outages into reusable constraints over role-deduplicated option groups. Surviving all maximum-size outages implies survival of their subsets because adding a failed dependency cannot restore any route. The exact conventional comparator uses the same monotonicity assumption, precomputes role availability, and searches in cost order. The separate verifier uses direct sets and verifies every admitted outage rather than shortening it to the maximum-size boundary.

The constructor runs in a loopback-only namespace with the exact input read-only. It has no production, operational, or deployment authority. The detached verifier receives the independently pinned case and passive result bytes and imports no candidate solver. An independently reviewed pilot exercises a real pinned HARNESS EvidenceIndex, SUCCESSOR, Graph, and Flywheel. The retained record binds the constructor, reviewer, experimental contract, FRONTIER source, and independent replay receipt.

## Pilot

The dependency shape uses the same role minimums as the valueless four-validator preflight. Specific sites, dependencies, standby routes, and their costs are a synthetic planning case. When only one domain can fail, the model reports no blocker. When two can fail, it reports six distinct minimal outages over 22 admitted scenarios. An exact replay accepts a least-cost six-option repair costing 22 declared units. Adding one new route has no authority to create a new validator, witness, or custodial role.

A repair in this program means the declared model survives the permitted losses after adding the named routes. Evidence of operator control, provider independence, live failover, key availability, signing integrity, and transport isolation must be established outside this model. This instrument never probes hosts or mutates a network. Costs are preference weights inside the case and are separate from CPU measurements.

The source and experiment were frozen before the withheld cases were disclosed. The contract names the accepted input, output, resource budgets, negative outcomes, and matched controls. [Frozen contract](../qualification/emergence_readiness_freeze.json) · [Synthetic pilot](../qualification/emergence_readiness_pilot.json)

## Withheld qualification

An independent evaluator prepared and sealed eight input files for restoring archive, catalog, publication, and retrieval services. The constructor, reviewer, repair objective, and resource limits were frozen at `df3c9bd47d9d3796a45fac15b196205cfae5e877`. The evaluator released the inputs after that freeze and kept the reference private until both result sets were recorded.

The constructor matched every result in both runs. Four fixtures had a nonempty feasible repair, including a reordered instance of the most demanding fixture. Two instances admitted no repair within the approved options and budget. Two were already robust under their declared constraints. An independent direct set replay accepted all 16 submitted outputs. It rejected 12 malformed or incorrect proposals, including omitted outages, invalid remedies, and erroneous tie choices. The independent bitset specialist and the blind model solver also matched all eight cases.

| Comparison | First run | Repeat |
| --- | ---: | ---: |
| Compiled isolated arm including pilot, review, and retention, summed conservative CPU | 3.189 s | 3.227 s |
| Matched cost-first exact arm including pilot and review, summed conservative CPU | 3.446 s | 3.054 s |
| Compiled isolated arm, elapsed phases | 4.063 s | 4.253 s |
| Matched cost-first exact arm, elapsed phases | 4.332 s | 3.913 s |
| Independent bitset specialist, held-out cold process CPU | 0.347 s | 0.340 s |
| Blind frontier-model solver, held-out cold process CPU | 0.340 s | 0.469 s |

The last two rows measure cold solver executions. The earlier rows also charge namespace checks and independent replay and include the development pilot. Held-out predicate checks dropped from 6,335 to 849 against the matched cost-first baseline. The new whole arm traded places with that baseline on the repeat. Model inference and human authoring are unmetered. The conservative CPU total adds inner process CPU, launcher-observed CPU, and retention, with possible overlap between process meters. Every measured sandbox payload stayed below 29,413 KiB peak memory.

The outer wait inherited from the initial qualification runner omitted sandbox payload CPU. Its early figures remain identified by their report hashes. The runner now measures each inner process via `wait4` and reruns the same frozen algorithms and inputs. Corrected runs reproduce the original outputs byte-for-byte. Use the conventional exact arm where it suffices. Evidence establishes broader modeled outage coverage, portable independent replay, and transfer to held-out contexts. No reproducible cost advantage or recursive improvement is established.

[Measured qualification](../evidence/emergence-readiness.json) · [Independent passive replay](../evidence/emergence-readiness-independent.json) · [Independent matched controls](../evidence/emergence-readiness-controls.json) · [Blind solver process measurements](../evidence/emergence-readiness-direct-cost.json)

## Reproduce the pilot

Stage the read-only pinned FRONTIER source separately. Pass an independently obtained input hash to both processes. The command defaults to the exact specialist after the matched comparison. Select `--arm constructed` to run the retained experiment.

```sh
python -m qualification.frontier_checkout /tmp/frontier-emergence
python -m qualification.correlated_readiness \
  --input qualification/emergence_readiness_pilot.json \
  --expected-sha256 21053339a950dbfcef0468c0d7e2d94a047809e7f018f33ba69de5dabea1b706 \
  --frontier-source /tmp/frontier-emergence > readiness-proposal.json
python -m cryptogenesis.readiness_review \
  --input qualification/emergence_readiness_pilot.json \
  --expected-sha256 21053339a950dbfcef0468c0d7e2d94a047809e7f018f33ba69de5dabea1b706 \
  --result readiness-proposal.json
```

Run `python -m qualification.readiness_gate` with the same pilot path and pin, the local FRONTIER source, and a `--heldout PATH=SHA256` argument for each released case. The independently retained fixture hashes are in [the holdout freeze](../qualification/emergence_readiness_holdout/freeze.json). For the reviewed direct solver, pass the case path and its pinned hash to `qualification/emergence_direct_solver.py` in an isolated process and send its result to `cryptogenesis.readiness_review`.

## Français

L’instrument vérifie des pertes corrélées dans un modèle borné de dépendances déclarées. Un rôle peut avoir plusieurs chemins disponibles, mais compte une seule fois dans un quorum. L’expérience témoin révèle six pannes minimales à deux domaines qui échappent au contrôle individuel. Une vérification indépendante confirme le choix de six mesures au coût modélisé de 22 unités. L’outil ne contacte aucun hôte et ne modifie aucun réseau.

Les huit fichiers d’évaluation ont été fournis après le gel du code. La vérification indépendante a accepté tous les résultats des deux exécutions, y compris les cas sans solution dans le budget et ceux qui n’exigent aucune modification. Le spécialiste exact et le modèle testé à l’aveugle ont produit les mêmes résultats. Les mesures ne démontrent aucun gain de coût reproductible ni d’amélioration récursive.
