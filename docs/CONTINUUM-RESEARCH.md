# Evidence selection for defensive continuity research

The instrument finds which missing observation can resolve a continuity decision under a declared evidence budget. It accepts several requirements such as preserved ownership, legitimate access and independent history. Each requirement must have at least one verified route. A route specifies the observations it needs, including explicitly false observations when required.

An incomplete task leaves assignments that support and refute the decision. The adaptive method ranks affordable checks by how many opposing pairs they separate per evidence unit. It stops when every remaining assignment agrees, or when it runs out of affordable checks. The judgment retains the observations, task digest and consumed units.

The verifier rechecks the observations through a caller-supplied evidence provider, then enumerates the remaining assignments using a separate Boolean interpreter. An affirmative judgment depends on the truth of those observations and the completeness of the declared requirements. The instrument grants no signing, governance or deployment authority.

## Compare methods

All five methods receive the same tasks, read-only observations and budgets. The fixed-priority arms use the task's check order. Decided cases take precedence over consumed evidence units. A case that cannot be decided safely remains open.

| Method | Construction |
| --- | --- |
| Direct engineering | Rank checks by their literal frequency divided by cost and stop when the decision is determined. This is an executable frontier-authored heuristic. |
| Conventional specialist | Compute the exact finite decision tree under budget, maximizing the number of assignments that can reach a decision, then minimizing total units across all possible assignments. An optimum over possible observations can abstain on a particular observed outcome. |
| Unchanged selector | Run the pinned HARNESS EvidenceIndex and fixed-priority Successor selector with the existing budgeted selection rule. |
| Adaptive selector | Keep the pinned components and rerank after each observation by the remaining disagreement. |
| Ablation | Keep certified stopping and use the unchanged fixed priorities. |

The development suite retains the executable method with its source digest, applicability conditions and validation receipt through the pinned Flywheel. A separate process reloads the unchanged method, verifies the upstream snapshot, rejects reused labeled workloads and emits a Graph with its lineage. The successor stage measures reuse of the research procedure rather than reuse of its prior observations. Changing the method's scope invalidates the retained record.

Evidence units are specified by the fixture. The report also records actual execution, verification and persistence time. Model and human design costs remain unmetered, and the direct comparator is an authored program. The exercise therefore supports bounded method comparison. Autonomous construction by FRONTIER Ω, superior field performance and improvement of the improvement procedure remain unverified.

## Observed results

A separate reviewer selected six synthetic continuity investigations after the instrument and evaluator bytes were frozen at `90f7a947e849c272b4c6e2792b45f39ddfdde6b6`. The sealed task and fixture data retained their requirements, costs, order and observations. The task IDs were lowercased to meet the frozen parser. The original suite SHA-256 was `1fb39969f0985ac590e1a837d2ab95fc6a2d54e307a4a7e912d9373cbba66ee0`. [Normalized reviewer suite](../qualification/continuum_research_reviewed.json)

| Method | Reviewer cases resolved | Consumed evidence units | All 40 assignments of the development cases resolved | Consumed evidence units |
| --- | ---: | ---: | ---: | ---: |
| Direct engineering | 1/6 | 53 | 26/40 | 96 |
| Conventional specialist | 2/6 | 51 | 30/40 | 80 |
| Unchanged selector | 0/6 | 65 | 20/40 | 128 |
| Adaptive selector | 3/6 | 52 | 26/40 | 80 |
| Ablation | 0/6 | 65 | 20/40 | 112 |

All 30 judgments on the reviewer suite replayed under the independent enumeration. The adaptive selector supported the declared host separation and round restoration conditions and refuted evidence revision. Checkpoint renewal, controller loss and vetted replacement remained unresolved. The conventional specialist consumed one fewer unit on the reviewer suite and resolved four more assignments at the same cost in the exhaustive development sweep. These results support retention of the adaptive method as a research instrument and continued comparison with the conventional specialist. [Observed reviewer judgments](../evidence/continuum-research-heldout.json)

## Reproduce

Obtain the five pinned upstream sources and use a fresh research state directory. The first command selects the candidate from its frozen source and produces the retention receipt. The second accepts an independently selected successor suite.

```sh
python -m qualification.frontier_checkout /tmp/continuum-frontier
python -m qualification.continuum_research --phase develop \
  --suite qualification/continuum_research_development.json \
  --state /tmp/continuum-research-state --frontier-source /tmp/continuum-frontier
python -m qualification.continuum_research --phase evaluate \
  --suite qualification/continuum_research_reviewed.json \
  --expected-suite-sha256 b01a32018c05bd93217cc4c7d51a1dd8648a7bec6fe2e10333ee294bdb4799af \
  --method-receipt DEVELOPMENT_METHOD_RECEIPT \
  --state /tmp/continuum-research-state --frontier-source /tmp/continuum-frontier
```

The suite contains a `cases` list with `task` and `facts` objects. The task specifies a versioned list of checks, their units, the budget and all requirements. The separate facts map contains the complete fixture values. An arm accesses each value only through the assigned read-only callback. The tests exercise partial judgment enumeration, a checked refusal, improper support claims and changed scope.

For the exhaustive control, run `compare` from `qualification.continuum_research` once for each of the 40 Boolean assignments of the three development tasks. Use their exact task definitions and budgets. Sum the per-arm resolved counts and consumed units across the assignments.

To inspect a single task without running a suite, pass the task object to `python -m cryptogenesis.continuity_research TASK.json --observations OBSERVATIONS.json`. Omit `--observations` to start from an empty record. An operator chooses the available evidence sources and verifies the observations independently.

## Français

L’instrument choisit la prochaine observation susceptible de trancher une question de continuité dans un budget donné. Chaque exigence, par exemple la continuité de la propriété ou l’accès légitime des détenteurs, doit avoir au moins une voie confirmée. Une voie précise les observations vraies ou fausses qu’elle exige.

La méthode adaptative classe les vérifications abordables selon leur capacité à séparer les conclusions encore compatibles avec les observations. Un interpréteur distinct vérifie le jugement et le coût déclaré. Toute conclusion demeure conditionnelle à la fiabilité des observations et à l’exhaustivité des voies décrites.

Les cinq méthodes reçoivent les mêmes faits, règles et budgets. Le Flywheel conserve la méthode et ses conditions d’applicabilité. Une nouvelle exécution récupère son identité et le Graph conserve sa filiation. L’outil ne peut ni signer ni modifier une politique. L’autonomie de l’invention et l’amélioration de la procédure d’amélioration restent à démontrer.

Sur les six cas synthétiques choisis après le gel du code, la méthode adaptative a tranché trois cas avec 52 unités. Le spécialiste conventionnel en a tranché deux avec 51 unités. Sur les 40 affectations exhaustives des trois cas de développement, le spécialiste a tranché 30 cas et la méthode adaptative 26, chacun avec 80 unités.
