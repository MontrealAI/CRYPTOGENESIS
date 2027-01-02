# FRONTIER Ω · Keeping the same jobs with more power headroom

[Français](#français) · [Field planner](FRONTIER-RESILIENCE.md) · [Evidence](../evidence/frontier-resilience/margin/) · [Prospective protocol](../qualification/frontier_resilience/margin.json)

The [reviewed field planner](https://github.com/MontrealAI/CRYPTOGENESIS/pull/363) maximizes priority. It can return a schedule with little room for additional background demand. This separate TEST experiment keeps the exact maintenance interval, job identities, order, durations, deadlines and priority score. It asks how much spare capacity is possible **during those jobs** by changing their start times.

## A decision with a measurable tradeoff

```sh
python3 -BS -m qualification.frontier_resilience.margin --example
python3 -BS -m qualification.frontier_resilience.margin --example --json
```

Use [the field templates](FRONTIER-RESILIENCE.md#try-a-maintenance-decision-on-local-data) and replace `--example` with `readings.csv request.json` for a local retrospective. Keep private inputs outside Git.

| October 2 example | Original | With more headroom |
|---|---:|---:|
| Maintenance | 12:55–13:55 | 12:55–13:55 |
| Jobs / points | 5 / 82 | 5 / 82 |
| Prepare | 08:19–09:04 | 08:21–09:06 |
| Index | 09:04–10:14 | 09:06–10:16 |
| Preview | 11:00–11:45 | 11:00–11:45 |
| Delivery | 11:45–12:55 | 11:45–12:55 |
| Archive | 15:18–16:03 | 16:36–17:21 |
| Largest combined demand during jobs | 3,084 W | 2,722 W |
| Minimum margin under the illustrative 3,100 W limit | 16 W | 378 W |

The archive finishes 78 minutes later. If 16:03 matters, change its deadline before planning. Backup remains declined. The [stored example](../evidence/frontier-resilience/margin/example.json) uses [public UCI data](../qualification/frontier_capture_inputs/ATTRIBUTION.md) and simulated jobs. The baseline demand alone exceeded the modeled cap in 105 minutes. The experiment makes no claim about a daily peak reduction, energy cost, site safety or live feasibility.

### Why 378 W is the limit here

There are 41,400 ordered schedules for those five jobs with at most 2,722 W during the jobs. At 2,721 W there are none. Even the best of the 31 placements of the 45-minute preview needs 2,722 W. A 378 W uniform increase in background readings during work would exhaust the margin. A further watt makes the same set infeasible in this model.

## Transfer to fresh queues

[Preregistered](https://github.com/MontrealAI/CRYPTOGENESIS/commit/d3c40f8d8c0905a35693960213c9e0d238b701b2) before the [freeze](https://github.com/MontrealAI/CRYPTOGENESIS/commit/999b48fb3e0953c3ad0e7e308337c64847cf38f5). The two seed values come directly from the freeze. Neither method saw these 36 queues during development. All are disjoint from the previous 108 queues. Dates and workload families are familiar. The example above was excluded.

| Seed | Improved | Tied | Worse | Empty |
|---|---:|---:|---:|---:|
| 2577090811 | 11 | 7 | 0 | 0 |
| 1040798659 | 11 | 7 | 0 | 0 |

All 439 selected jobs and 24,399 priority points were preserved. The median paired increase over all 36 queues was 13 W, the largest 626 W. In every improved case at least one job moved later, by up to 63 minutes. The time cost of delay has no price here. The chains of evidence establish an additional scheduling option. Only local TEST analysis is in scope. No native registration, external authority, commercial use, rights or financial return follows.

## How it works

For every completion time, keep the smallest attainable peak for the jobs so far. Extending a prefix replaces its peak by the larger of that value and the next job's peak. This preserves order between competing prefixes, so only improvements are needed. A moving maximum gives the demand within each possible placement. Unknown readings and maintenance break all runs. The [dynamic program](../qualification/frontier_resilience/margin.py) advances through the windows without generating all schedules.

An [independently designed search](../qualification/frontier_resilience/margin_ref.py) bisects the power limit and places jobs at the earliest possible time using raw readings. The two exact methods must agree. The retained fixed-limit scheduler reconstructs a witness and a separate raw oracle must fail to recover the full job set at one watt less. A [same-host replay](../qualification/frontier_resilience/reproduce_margin.py) independently parses the data and counts placements at both limits. It shares the field planner and checks every selection and score for the fixed outage. There is no external operator attestation.

### Costs and negative result

The AI-designed bisection was faster on aggregate in both cohorts. The two methods remain cross-checks. Nine alternating pairs per nonempty queue, initial order reversed on the second cohort. Times below are sums of per-queue medians in milliseconds, elapsed / process CPU. This experiment prespecified an outcome comparison. It makes no speed claim and does not alter the three earlier performance gates.

| Seed | Dynamic program | Search |
|---|---:|---:|
| 2577090811 | 13.51 / 13.51 | 11.92 / 11.93 |
| 1040798659 | 10.40 / 10.32 | 9.95 / 9.95 |

With parent planning, evidence checks, independent comparisons and measurement the run used 16.09 s elapsed, 13.06 s CPU and 29,428 KiB peak RSS on Linux. Replay used 10.03 s elapsed, 5.59 s CPU and 29,744 KiB peak RSS. Totals exclude interpreter startup, imports and final summary writes. Incremental expenditure was C$0. Equipment, energy and labor costs were not metered.

## Reproduce

```sh
python3 -BS -m unittest -v tests.test_frontier_margin
python3 -BS -m qualification.frontier_resilience.reproduce_margin evidence/frontier-resilience/margin
out=$(mktemp -d)
python3 -BS -m qualification.frontier_resilience.margin_study "$out/study" 999b48fb3e0953c3ad0e7e308337c64847cf38f5
cmp "$out/study/manifest.json" evidence/frontier-resilience/margin/manifest.json
```

The deterministic manifest must match. New timing samples will differ. Source and evidence live in the same Git trust boundary.

## Français

Cette expérience TEST conserve les tâches retenues, leur ordre, les échéances, les points et l’heure d’entretien. Elle augmente la plus petite marge de puissance pendant les tâches en modifiant leurs heures de début. Lancez `python3 -BS -m qualification.frontier_resilience.margin --example` ou remplacez `--example` par vos deux fichiers locaux.

Dans l’exemple, la marge passe de 16 à 378 W et l’archivage se termine 78 minutes plus tard. La livraison finit toujours à 12 h 55. Les cinq tâches exigent au moins 2 722 W pendant leur exécution. La consommation de fond dépassait déjà le plafond de 3 100 W durant 105 minutes. Ce calcul ne garantit ni une baisse de la pointe quotidienne ni une économie financière.

Sur 36 nouvelles files, 22 marges se sont améliorées et 14 sont restées identiques. Les 439 tâches et les 24 399 points ont été préservés. Le gain médian par file a été de 13 W. La recherche par dichotomie a été plus rapide dans les deux groupes. Le calcul reste rétrospectif et ne commande aucun équipement.
