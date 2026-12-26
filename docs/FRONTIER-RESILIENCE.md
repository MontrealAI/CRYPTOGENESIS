# FRONTIER Ω · Choosing which work survives maintenance

[Français](#français) · [Frozen protocol](../qualification/frontier_resilience/protocol.json) · [Retained measurements](../evidence/frontier-resilience/) · [Original dispatch](FRONTIER-DISPATCH.md)

A batch planner has one machine, an ordered queue and a power limit. Two short low-priority jobs can displace a single important delivery. A fixed maintenance window can also strand valuable work. This TEST extension calculates the maximum priority that can still be completed, including when the planner must choose one maintenance time across several scenarios.

## Try a real calculation

Run from the source checkout on Linux with Python 3.12 or later. No credentials, model download, network service or installation is needed.

```sh
python3 -m qualification.frontier_resilience plan --compact
python3 -m qualification.frontier_resilience compare
python3 -m qualification.frontier_resilience discover
python3 -m qualification.frontier_resilience verify
```

In the [example](../qualification/frontier_resilience/example.json), maintenance from midnight until 02:00 leaves room for `deliver` at 02:00 and `batch` at 03:20. Together they score 16. Counting jobs instead admits `preview`, `archive` and `batch` for 13 points before maintenance. Assigning priorities is a human decision. Maximizing them can mean serving fewer jobs.

To answer your own question, copy the example, edit the jobs and run `python3 -m qualification.frontier_resilience plan request.json`. Keep each job's points in the corresponding list position. Omit `--compact` for the full curve indexed by the minute maintenance starts. The planner returns schedules, declined jobs, worst loss and total loss. Use `compare request.json` for six durations with the same scenarios.

| Input | Meaning |
|---|---|
| Scenarios | One to three distinct historical dates, `6/1/2010`, `10/7/2010`, `20/11/2010` |
| Jobs | 1–64 in fixed order per scenario. Any job may be declined. Accepted jobs run uninterrupted with no overlap. |
| Ready, deadline | Local civil minutes 0–1440, start inclusive and end exclusive. A job must fit completely. |
| Load | The difference between import limit and job watts must exist in the pinned index. Try 1600, 2600 or 4200 W with loads of 250, 500 or 900 W. Missing readings cannot supply capacity. |
| Priority | A whole number from 1 to 100. Points have no monetary unit. |
| Maintenance | One outage lasting 1–1440 minutes. The batch comparison uses 15, 30, 45, 60, 90 and 120 minutes. |

Every scenario can replan after learning the maintenance interval. The common choice minimizes the worst loss in points, then the total loss, then the start minute. This is a retrospective exercise using complete information. Do not use these results to switch equipment or infer future demand.

## Why this experiment

[Research on time-varying scheduling](https://research.google/blog/scheduling-in-a-changing-world-maximizing-throughput-with-time-varying-capacity/) motivates treating capacity as variable. [AI-assisted algorithm design with automated evaluation](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) motivated testing distinct implementations against exact answers. Neither external system ran here. The input is the existing FRONTIER opportunity `construction:economy-flexible-compute`, its authenticated minute bitmap and [three public UCI household days](../qualification/frontier_capture_inputs/ATTRIBUTION.md). The readings are real. Job queues, priorities and outages are synthetic.

The discovery command ranks the [five recorded hypotheses](../qualification/frontier_resilience/protocol.json) by equally weighted usefulness, feasibility, scalability, efficiency and value for further work. Scores are engineering judgments, with the offline feasibility check taking precedence.

| Candidate | Score / 25 | Decision |
|---|---:|---|
| Priority and maintenance scheduling | 24 | Build against the existing index and verify from raw rows |
| Meter gap audit | 21 | Existing rules already exclude missing readings |
| Algorithm search | 19 | Use independent AI-assisted design for controls |
| Load forecasting | 18 | Insufficient time coverage |
| Physical load control | 15 | Outside the TEST mandate |

## What changed and how it was tested

1. **Priority scheduling.** At each job retain only increases in achievable points as the completion deadline grows. At a given score, finishing earlier leaves all later options open. The original count-first planner remains unchanged.
2. **Single outage.** A feasible schedule separates at some cut in the ordered queue. Join the best prefix finishing by the outage with the best suffix starting after it. Reflecting time lets the same priority transition compute both. Each pair gives a score valid over an interval of starts. The implementation fills intervals in descending score order. The study also masks and resolves every start separately with the priority planner.
3. **Recurring decision.** Load the retained curves for each group of three scenarios and choose a common start. Reconstruct the actual schedules and check their order, windows, raw watts, outage exclusion and points.
4. **Six durations.** The single-outage method missed a timing threshold. A follow-up retains forward and reverse rows once and projects shared intervals to six lengths. When a cut leaves the prefix score unchanged, its predecessor has at least as many suffix choices. The implementation discards that redundant work. Both batch controls also reuse their forward and reverse passes.

The conventional comparator uses dense dynamic programming with feasible start runs. A separate AI coding agent implemented a second comparator using byte-aligned integer lanes for many time boundaries at once. No model inference occurs in the measured calls. The separate raw-row verifier uses a recursive search with lower and upper bounds over ranges of outage starts. Small exhaustive cases check those bounds. A second agent independently parsed the pinned CSV data with decimal arithmetic in a clean archive, checked all objective vectors and verified local schedule witnesses. This shares the same host, operator and frozen oracle. It does not establish organizational independence.

## Evidence and limits

The [first protocol](https://github.com/MontrealAI/CRYPTOGENESIS/commit/69228310d3cacac960aa6334fa64df532ca473c7) predates the [first code freeze](https://github.com/MontrealAI/CRYPTOGENESIS/commit/9cc873516b6a9ac55675aa6bf2827fab14700ef1). The [second protocol](https://github.com/MontrealAI/CRYPTOGENESIS/commit/4d6fe7ae7de686a8de20f50b1a0fd6bee5c205b4) predates the [batch freeze](https://github.com/MontrealAI/CRYPTOGENESIS/commit/75e3d75fd881e5941587ee52c0f2ccafe37e51a0). Each freeze supplies two seeds via its first and second eight hexadecimal digits. Each cohort has six workload strata across the three days. The 72 queues were fresh to the frozen implementations. The dates and generator design were public. There was no blind custodian.

| First study | Cohort A | Cohort B |
|---|---:|---:|
| Count-first points | 12,155 | 11,692 |
| Priority points | 12,974 | 12,905 |
| Strict priority improvements | 9/18 | 15/18 |
| Lower worst loss than fixed noon | 4/6 | 4/6 |
| Outage starts checked | 24,858 | 24,858 |

For the two-hour group in cohort B, fixed noon lost up to 302 points. A common start of 21:35 reduced the worst loss to one point. The four tied groups already lost zero at noon. Count-first and noon are descriptive policy comparisons. **All exact alternatives tied on quality.** Summing artificial points illustrates this particular weighting only. No output is an estimate of revenue, electricity savings or productivity at a customer site.

The second study checked 298,296 additional start scores and 72 common decisions on 36 fresh queues. It also retested the earlier queues at all six durations. The second agent checked 72 schedule witnesses in the first study and 216 in the second.

### Matched kernel costs

Values below are **milliseconds of elapsed time / process CPU**, summed medians for the 18 tasks in each cohort. All routes receive the same validated in-memory profiles, queues and priorities. Each timed call includes the route's setup and materialization of the required scores. The threshold was 10% lower in both dimensions against every alternative on both cohorts. Measurements rotate order for nine calls per solver in study one and eight in study two. Memory tracing runs separately.

| Experiment | Retained or shared | Dense | AI-assisted packed | Repeated single-duration |
|---|---:|---:|---:|---:|
| Priority A | 2.45 / 2.45 | 7.28 / 7.21 | 7.79 / 7.52 | — |
| Priority B | 2.76 / 2.60 | 7.31 / 7.08 | 9.48 / 8.57 | — |
| One duration A | 26.90 / 23.70 | 185.71 / 126.53 | 28.16 / 26.76 | — |
| One duration B | 17.63 / 16.21 | 183.57 / 95.72 | 22.75 / 18.74 | — |
| Six durations A | 138.33 / 81.99 | 261.02 / 155.57 | 159.90 / 97.53 | 676.82 / 390.15 |
| Six durations B | 43.15 / 25.16 | 88.48 / 50.57 | 76.44 / 48.17 | 155.91 / 101.07 |
| Six durations A, repeat | 81.45 / 47.12 | 176.79 / 93.66 | 127.06 / 71.97 | 564.94 / 251.32 |
| Six durations B, repeat | 121.64 / 39.63 | 178.48 / 75.33 | 125.70 / 58.21 | 542.72 / 180.66 |

**Decision.** Keep priority planning for local TEST. Single-duration optimization is exact but missed its wall-time threshold on A. The six-duration successor cleared both initial cohorts. An independent process overlapped part of that run. The additional repeat used the same tasks with no deliberate concurrent benchmark during the timed phase. It missed the wall-time gate against packed arithmetic on B (3.2% lower). Keep the original solver preferred. The shared route remains available in the explicit `compare` experiment. It beat repeated single calls on aggregate in every recorded batch, with lower traced peak allocations. This comparison supports reuse for this task and host. It does not establish a general performance advantage. Per-queue losses are in each cost file.

The first study used 64.73 s elapsed, 28.80 s CPU and 26,943,488 bytes peak process RSS, including raw checks, 49,716 separate priority solves, all timings and retention. The first batch study used 114.56 s elapsed, 59.51 s CPU and 31,014,912 bytes peak RSS including the two regression cohorts. See [original costs](../evidence/frontier-resilience/report.json), [batch costs](../evidence/frontier-resilience/transfer/report.json) and [repeat costs](../evidence/frontier-resilience/transfer/repeat/report.json). These totals exclude interpreter startup, imports and final report serialization. Repository retrieval, development, independent replay and CI are separate. The two independent checker reports include their own resource use. Peak per-call traced Python allocations for the original maintenance method reached 370,640 bytes versus 183,986 for packed. In the six-duration comparison they reached 232,964 bytes shared versus 386,570 packed. Traced allocations and process RSS are different measurements. Host contention is uncontrolled. No population confidence interval follows from two seeds on the same dates.

All observations are [retained in Git](../evidence/frontier-resilience). Each `ns` pair gives wall and process CPU nanoseconds. Batch summaries store twice the sum of medians to preserve half nanoseconds. The initial [measurement source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/1a0cedc5018ac0e79d15ad6066cfd7f7bb8c5230) precedes stricter parent-plan checks. The frozen algorithms and decisions are unchanged. The [batch driver](https://github.com/MontrealAI/CRYPTOGENESIS/commit/7e74537789fe941bf892802d6c0aca2645ca6555) records its own digest. No paid resources were requested. Energy, equipment, engineering labor, model development and opportunity costs were not independently metered. Total economic cost is unknown.

### Scope and constitutional review

This release is a local research candidate under the v8.8.8 designation in [#350](https://github.com/MontrealAI/CRYPTOGENESIS/pull/350). The [unsigned reference, articles 15 and 16](https://github.com/MontrealAI/CRYPTOGENESIS/blob/6d88912193eb95ca9deca0f038273f8e8ad5cf74/docs/constitution/v3.3.3/01-Constitution.md#L358-L396) and the [proposed productivity evidence requirements](https://github.com/MontrealAI/CRYPTOGENESIS/blob/bb5e372db9996524fb28423decd7a88ed1c4745d/qualification/v888_evidence/README.md) guide the scope. Both proposals remain distinct from adopted network authority.

The experiment writes requests, output curves, candidate descriptions and receipts using the existing content-addressed research store. The Ω Asset encoder commits to implementation bytes and scoped TEST terms. Parent links are local evidence references. Only preinstalled calculations run. The review checks the exact description, terms, prior evidence and regenerated parent plans. No callback comes from a request. A mismatch aborts without a successful study receipt. The protocol and results remain public for challenge. The original planner and historical results remain available if a successor fails.

| Proposed evidence | Disposition |
|---|---|
| Baseline | Local preregistration and exact reproduction only |
| Outcome | Local score agreement. Independent beneficiary acceptance remains open. |
| Cost | Observed compute, allocation, storage and failures. Full cost remains open. |
| Rights | Offline TEST scope only. No legal title, operating licence or reinvestment authority. |
| Replication | Separate software and agent on one host. Independent operator still required. |

The candidate neither deploys a native contract nor creates a certified Job. No Genesis, wallet, validator, network permission, protected release, SOV or TEST balance changes. No economic award is due. Realized net savings or revenue, full costs, review by separate parties, valid rights and separate approvals would be required before any capture or reinvestment decision.

## Reproduce from the repository root

```sh
python3 -m unittest -v tests.test_frontier_dispatch tests.test_frontier_oracle \
  tests.test_frontier_alternatives tests.test_frontier_resilience \
  tests.test_frontier_benchmark tests.test_frontier_durations \
  tests.test_frontier_batch_controls tests.test_frontier_resilience_lifecycle
out=$(mktemp -d)
python3 -m qualification.frontier_resilience study "$out/priority" --timed
python3 -m qualification.frontier_resilience transfer "$out/batch" --timed
python3 -m qualification.frontier_resilience.reproduce
python3 -m qualification.frontier_resilience.reproduce_batch
```

Each output directory must be new. Omitting `--timed` skips repeated measurements and the slow per-start ablation. The two study commands compare newly computed manifests against the committed ones. A changed result is an error. Host timings should vary. The two independent commands print result hashes and the checked outcomes. Compare them with the corresponding `reproduction.json`. The `verify` command checks file integrity and recomputes reported timing gates without rerunning the experiments. The Git revision is the trust anchor for this inventory. Checksums provide neither an external timestamp nor a signature.

## Français

Ce planificateur TEST évalue les tâches réalisables sous une limite de puissance et choisit une plage de maintenance commune à un, deux ou trois scénarios. Il peut réorganiser les heures de début dans chaque scénario en conservant l’ordre des tâches. Les tâches retenues doivent être terminées sans interruption. L’objectif est de minimiser la perte maximale de points, puis la perte totale, puis l’heure de début.

Depuis la racine du dépôt, lancez `python3 -m qualification.frontier_resilience plan --compact`. Dans l’[exemple](../qualification/frontier_resilience/example.json), les tâches prioritaires conservent 16 points malgré deux heures de maintenance. La méthode qui maximise le nombre de tâches en obtient 13 avant maintenance. Pour comparer six durées, utilisez `python3 -m qualification.frontier_resilience compare`. Vous pouvez fournir une copie du fichier JSON en dernier argument. Les heures sont exprimées en minutes après minuit. Chaque priorité est un entier de 1 à 100.

Sur 36 files simulées, la pondération a amélioré 24 résultats et a égalé les 12 autres. Le choix d’une plage commune a réduit la pire perte dans 8 groupes sur 12 par rapport à midi. Les méthodes exactes ont toutes trouvé le même optimum. Une seconde expérience a vérifié 298 296 résultats sur 36 nouvelles files et six durées. Les dates historiques d’un seul ménage étaient connues. Les deux reproductions ont eu lieu sur le même hôte.

Ces points dépendent des priorités choisies. Ils ne démontrent ni économie réelle ni revenu. Le calcul est rétrospectif. Il ne commande aucun appareil, ne crée aucun actif financier et ne confère aucun droit d’exploitation. La validation par un opérateur indépendant, le coût complet et les autorisations de mise en service restent à établir.
