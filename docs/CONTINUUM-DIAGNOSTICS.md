# Defensive diagnostic discovery

Different health checks can report the same underlying condition. Before starting a validator with a new key, for example, a reachable peer and a published epoch cannot establish that the signer integrated its new key into durable state. The diagnostic worker represents each admitted read-only probe as a formula over named failure domains. It searches for two worlds with identical installed probe results and opposite continuity judgments. A separate verifier checks the two worlds and every decision in the constructed program.

Within the finite model, the installed probes partition assignments into groups. No sequence of those probes can distinguish two worlds in the same group. For each available probe, the worker subdivides each ambiguous group by the probe's result. A subgroup with a single judgment supplies an upper bound on what the new probe can resolve. A zero bound rules out improvement on the previously indistinguishable worlds even if the budget were unlimited. For probes with a positive bound, the exact conventional planner maximizes resolution of those worlds, then total resolution, then minimizes evidence units. The planner always respects the declared per-path budget.

The worker can choose a case and a probe from the pinned portfolio. The portfolio supplies the admissible meanings and costs of probes. The worker builds a portable, executable decision graph and provides an ambiguity witness. A separate process enforces the intake pin, checks the graph against every modeled world, and rejects unsupported verdicts. It accepts only a diagnostic whose program resolves at least one previously ambiguous world. During qualification the worker runs in a fresh network namespace with read-only intake and review records, absent host home, and write access to its own candidate and graph directories.

The pilot examined a control-plane obstruction first and found that its effective probe exceeded budget. It then selected validator rotation, enrolled the available joint recovery diagnostic in the program, and retained the independently reviewed partition procedure through Flywheel. A reviewer supplied a different held-out task after the procedure was frozen at `692c4b31225410b320d9a0b52970bf6cf1e379dc`. The successor checks restoration of a scientific record from a mirror, under different integrity, custody, and metadata requirements. It constructed a record-equivalence diagnostic without using the earlier candidate or its answers.

| Measure | Validator rotation | Scientific record |
| --- | ---: | ---: |
| Worlds resolved with installed probes alone | 48 of 64 | 60 of 64 |
| Worlds resolved by the independently checked diagnostic | 64 of 64 | 64 of 64 |
| Evidence units for the installed probes / constructed diagnostic | 96 / 128 | 128 / 128 |
| Candidate verification calls with screening / exact all-candidate control | 3 / 5 | 2 / 3 |
| Planner states with screening / exact all-candidate control | 492 / 692 | 563 / 819 |
| Candidate-world checks with screening / exact all-candidate control | 192 / 320 | 128 / 192 |

The exact all-candidate control had the same probe pool, budgets, and optimizer. It matched program quality and operating cost. A second clean run reproduced both candidate and review receipts. Retention alone took 149–466 ms across the two runs, above the search-time savings observed in this campaign. The result establishes scoped diagnostic construction and transfer. End-to-end cost superiority and recursive improvement remain unverified. The report separately measures planner and validation work, worker CPU, and phase wall time. Model and human design and kernel-namespace CPU overhead remain unmetered. The experiment uses modeled failure states, and supplies no assurance about the integrity of a live probe provider. [Evidence](../evidence/unification-diagnostics.json) · [Earlier adverse comparison](CONTINUUM-SELECTION.md)

## Reproduce the qualification

Use the approved FRONTIER checkout and Linux with `unshare` and `bwrap`. The gate runs construction, independent review, method retention, and successor review.

```sh
python -m qualification.frontier_checkout /tmp/frontier-for-diagnostics
python -m qualification.diagnostic_gate \
  --pilot qualification/diagnostic_intake.json \
  --pilot-pin fdf9fc8460fff5ceefc1891cbcdf4c7f95888113ede51a4679ae09e649913f90 \
  --successor qualification/diagnostic_successor.json \
  --successor-pin 112edddead6d6e4b36f483f9d1f81601e786812fc4f0a2cd218e8c4a3de67477 \
  --frontier-source /tmp/frontier-for-diagnostics
```

For a new task already expressed as independent checks, choose the exact conventional constructor with `python -m cryptogenesis.continuum --state … --construct-specialist …`. The independent review policy must name `cryptogenesis.continuum.specialist_generator_digest()` as an approved generator and retain the exact policy SHA-256. Existing reviewed adaptive tasks remain replayable using their original generator and pin. [Review policy and execution](CONTINUUM-CONSTRUCTION.md)

## Français

Le moteur a identifié une ambiguïté que les observations existantes ne pouvaient pas résoudre, puis a construit un programme de diagnostic pour une rotation de clés. Un processus distinct a validé les 64 états modélisés. Après la conservation du mécanisme, un nouvel essai sur la restauration d’un registre scientifique a résolu les 64 états au même coût d’observation que le diagnostic initial, qui en résolvait 60. Le mécanisme réduit le nombre d’expériences à vérifier. Le gain sur le coût total et l’amélioration récursive restent à établir.
