# FRONTIER Ω · Dispatching an ordered queue

[Français](#ordonnancement-dune-file-de-travaux)

A facility planner can submit a bounded queue of proposed loads and inspect which complete jobs fit, in order, within each job’s operating window. The program uses the retained eligibility index from the historical FRONTIER energy-screening experiment. It returns start and end minutes, the declined requests and a deterministic digest covering the queue, source hashes and complete decisions. The nine-request reference queue and its acceptance criteria were registered before hosted evaluation. [Frozen workload](../qualification/frontier_capture_inputs/dispatch-policy.json) · [Source experiment and earlier adverse result](FRONTIER-CAPTURE-EXPERIMENT.md)

## Reproduce or supply a queue

Use Python 3.12 or later on Linux. From the source root, run either command against a fresh destination or the published study index as indicated.

```sh
python -m qualification.frontier_dispatch /tmp/transfer-index.json --rebuild-index
python -m qualification.frontier_dispatch /path/to/study/transfer-index.json
python -m unittest tests.test_frontier_dispatch -v
```

The first command reconstructs the index from the three pinned public meter extracts. Both commands authenticate its exact released SHA-256, `874d896f6d7dd8322b74fa5169f1b25721dc9b4c422de61a97f6490fe26f3be5`. They verify every assigned minute against the original rows and check the maximum admission count and earliest final finish with a separate time-indexed optimizer. Matched conventional run-length memoization, using binary searches over feasible spans, must also produce the exact dispatch. Each request spans one civil day with up to 64 ordered jobs sharing one machine. The admission decision for one queue covers only that queue. Distinct requests can be evaluated repeatedly.

For a custom request, save the following as `queue.json` and run the command below. Each start is inclusive and each finish or deadline is exclusive. Ready times and deadlines are local minutes after midnight. The retained thresholds are limited to the original experiment’s declared load headrooms. A missing reading excludes that minute.

```json
{"import_limit_watts":2600,"jobs":[{"id":"batch-a","ready":330,"deadline":510,"duration":52,"load_watts":900}]}
```

```sh
python -m qualification.frontier_dispatch /tmp/transfer-index.json --queue queue.json --date 6/1/2010
```

## Observed outcomes

| Historical date | Admitted of nine | Declined | Modeled operating minutes | Earliest optimal final minute |
| --- | ---: | ---: | ---: | ---: |
| January 6, 2010 | 4 | 5 | 207 | 1,010 |
| July 10, 2010 | 5 | 4 | 338 | 1,200 |
| November 20, 2010 | 3 | 6 | 132 | 1,010 |

A separate raw-row search found another valid January schedule admitting four jobs by minute 1,010 and carrying 292 workload minutes. The 207 minutes describe the emitted schedule under its deterministic tie rule. Multiple workloads can share the prospective optimum. The experiment optimized admission count and final finish. Maximizing energy or total operating time would require its own agreement and evaluation.

The retained index supported a new mix of workloads, deadlines and competing requests. A local rehearsal produced the same decisions using the conventional index on all three days. Across 11 interleaved queries per date, median warm wall times for the retained route were 13.07, 15.82 and 9.69 µs in date order. The conventional route took 12.88, 15.75 and 9.54 µs. Total elapsed time inside the measured call was 21.26 ms, including 1.13 ms reading and authenticating the retained index, 8.14 ms reading and parsing raw rows and 9.23 ms verifying feasibility and optimality. The process reported about 20.0 MiB peak resident memory. Timestamp resolution, hardware and system load affect short timings. A fresh run reports both process CPU and wall time for each route, initialization, verification and optional index reconstruction. The earlier campaign accounts for original index production. Interpreter startup, software development, third-party review and field deployment are outside these measurements.

The three dates and meter values are public. One operator authored the reference workload and managed the rehearsal. The 677 modeled minutes quantify historical scheduling feasibility. External customers, operational electrical capacity, physical energy delivery, reduced operating costs and commercial receipts remain unverified. This qualification issues no awards or economic commitments.

## Ordonnancement d’une file de travaux

Un exploitant peut examiner quelles tâches complètes, proposées dans un ordre déterminé, auraient respecté les échéances et la puissance disponible d’un site historique. Les commandes ci-dessus reconstruisent ou utilisent l’index publié, contrôlent son empreinte et vérifient chaque affectation à partir des relevés originaux. La file JSON contient au plus 64 tâches par demande. Les heures sont exprimées en minutes locales après minuit. La fin est exclue et une mesure absente interdit l’affectation de la minute.

Sur les trois journées, les deux méthodes ont admis respectivement 4, 5 et 3 des neuf tâches proposées, soit 677 minutes de fonctionnement modélisées. Un calcul distinct sur les données brutes confirme le nombre maximal et la première fin possible. En janvier, une autre affectation optimale admet aussi quatre tâches avant la minute 1 010 et représente 292 minutes de travail. Le total mesuré dépend donc de l’affectation choisie entre solutions équivalentes. La méthode conventionnelle a reproduit les décisions et obtenu des temps médians à chaud légèrement plus courts dans cet essai local. Les mesures séparent l’initialisation, le calcul, le contrôle et la reconstruction éventuelle de l’index. La demande commerciale, la livraison physique, la rentabilité et l’acceptation par un organisme indépendant demeurent à établir. [Critères et paramètres de l’expérience](../qualification/frontier_capture_inputs/dispatch-policy.json)
