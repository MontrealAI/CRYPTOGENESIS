# ASCENSION compound continuity diagnostics

The worker takes an independently pinned portfolio of admissible Boolean observations. A separately pinned public-evidence index provides priority hints. Its status labels are advisory, and its record digests identify evidence without executing or interpreting that evidence as authority. Only the typed portfolio defines the modeled judgment, observation cost, and available actions.

The pilot portfolio had three cases. The worker first examined physical custody readiness. The available observations could not resolve the missing custody evidence within budget. It continued to post-restore witness agreement and selected two checks for the independent markers. Neither check alone resolves any of the 32 previously ambiguous worlds. Their composition resolves all 32 and classifies all 64 worlds. Both sampled judgments executed through the independently reviewed decision program.

The representation groups worlds that share the same observations. A pair of additional checks can split a mixed group even when either check alone leaves every group mixed. Fully partitioning a group by both outputs determines an optimistic coverage bound. A group that remains mixed under both results cannot be resolved by a decision program limited to those checks. A zero bound therefore removes candidates without excluding an attainable judgment. The conventional planner still performs exact search over the remaining programs. Its strong control examines every admitted single or paired set with the same objective and budget.

HARNESS and SUCCESSOR allocate the fixed evaluation calls. Graph records the chosen gap and program identity. Flywheel stores the scoped compound construction method after separate review. The worker has a private network namespace with loopback only. It can write candidate and graph directories. The pinned inputs, evaluator, review receipts, and prior capabilities are read-only in that namespace. The execution API consumes Boolean observations and returns an advisory judgment.

## Independently reviewed transfer

The constructor and evaluator were frozen at `6dfa5b67d46ce0fdadf2176a5d3e90f7c1f6f713`. A separate author then supplied the microscopy archive reopening task. The chronology and exact input pins are recorded in the evidence. The successor has different failure domains, available observations, and acceptance conditions. Both clean runs reproduced the constructed programs, graph identities, and review receipts.

| Arm | Pilot selected gap | Pilot candidate verification calls | Successor resolved worlds | Successor evidence units |
| --- | --- | ---: | ---: | ---: |
| Exact single-probe incumbent | Ledger replay corroboration | 9 | 192 of 256 | 384 |
| Exact specialist, up to two | Post-restore witness agreement | 18 | 224 of 256 | 512 |
| Screened composition, up to two | Post-restore witness agreement | 1 | 224 of 256 | 512 |
| Blinded direct frontier-model program | Successor intake supplied | — | 224 of 256 | 512 |

The exact specialist, retained method, and blinded model selected the geometry certificate and quarantine register checks for the successor. They resolve 96 of 128 originally ambiguous worlds and all 128 already distinguishable worlds. Every definitive result is a refusal to reopen in its modeled state. The remaining 32 worlds yield `needs-evidence`, including every state in which reopening would be supported. The reviewed plan fits the five-unit cap and uses at most four units per path.

| Cost measured over two full cycles | First run | Second run |
| --- | ---: | ---: |
| Screened solver with retention, process CPU | 699 ms | 761 ms |
| Exact specialist, process CPU | 586 ms | 588 ms |
| Screened solver with retention, elapsed phase time | 1,782 ms | 1,517 ms |
| Exact specialist, elapsed phase time | 1,736 ms | 1,612 ms |

The screened solver made 19 candidate verification calls across both cycles. The exact specialist made 39. On the successor alone, screening reduced the count from 21 to 18. The cold screened successor produced the same result and took fewer observed resources than the retained successor including retention. Retention authenticates reuse of the scoped method. It produced no observed marginal advantage over the same cold solver.

The matched process measurements include the namespace check, failed search options, construction, separate review, and two observed witness executions per complete cycle. Retention time is charged to the screened inherited arm. Authoring effort, model execution, and host orchestration CPU remain unmetered. The blinded model submitted a standalone exact solver that reports 7.7 ms of solver CPU. A separate review of that submission measured approximately 8.0 ms of CPU. Those two phases cover different work than the complete isolated cycles.

An initial replay wrapper rejected a valid abstention by expecting a definitive answer for both samples from the ambiguity witness. The gate now records the reviewed program's admissible abstention. The frozen constructor, reviewer, and held-out input retain their original identities. The failed attempt is recorded with its error and unavailable complete phase timing.

**Verdict.** Bounded problem selection, compound diagnostic construction and distinct-task transfer are partially verified. Exact conventional planning remains the measured general comparator and the solver used within each admitted experiment. Recursive inventive improvement remains unverified. The model exercises finite defensive judgments, and deployment claims require separately acquired observations from the modeled sources.

[Raw measurements and pins](../evidence/ascension-composition.json) · [Blinded model output](../evidence/ascension-direct-control.json) · [Blinded model solver measurements](../evidence/ascension-direct-audit.json)

## Reproduce

Use the independently pinned FRONTIER sources and Linux with `unshare` and `bwrap`.

```sh
python -m qualification.frontier_checkout /tmp/frontier-ascension
python -m qualification.composed_gate \
  --pilot qualification/ascension_intake.json \
  --pilot-pin 5b2dbbb0f608b62b279835ac268cb8bdd1adf496f7eed5f5587aaaaca3132b97 \
  --pilot-inventory qualification/ascension_inventory.json \
  --pilot-inventory-pin 933de800f08d4e16643be0ea96d1fe4fb2a296f2570fb225adeb019562e22620 \
  --successor qualification/ascension_successor.json \
  --successor-pin 446e65ae2f25ed56c7f1820c3621cbb4049a10d18763fc6676ac1b21ce17fd58 \
  --successor-inventory qualification/ascension_successor_inventory.json \
  --successor-inventory-pin 2bfde6bb745a5ff7d966c54c538b0903a1657a408ad8c2565a353788a8fa8da2 \
  --frontier-source /tmp/frontier-ascension

python -m qualification.composed_control \
  --intake qualification/ascension_successor.json \
  --intake-pin 446e65ae2f25ed56c7f1820c3621cbb4049a10d18763fc6676ac1b21ce17fd58 \
  --inventory qualification/ascension_successor_inventory.json \
  --inventory-pin 2bfde6bb745a5ff7d966c54c538b0903a1657a408ad8c2565a353788a8fa8da2 \
  --submission evidence/ascension-direct-control.json
```

Use `qualification.composed_discovery ... discover --arm single` to run the exact single-probe comparison on either input. Recompute the independently blind submission using `qualification/ascension_direct_solver.py` and the held-out intake in a fresh, isolated directory. The evaluator can review an output file directly without running the submitted solver.

## Français

Le moteur sélectionne un besoin parmi les cas autorisés et construit un programme de diagnostic. Pour l’essai de restauration, chaque observation prise séparément laisse les 32 états ambigus. Les deux observations combinées permettent de les distinguer. Un évaluateur distinct vérifie le programme.

Le nouvel essai porte sur la réouverture d’une archive de microscopie. Le programme classe 224 des 256 états et s’abstient dans les 32 autres. Un spécialiste à recherche exhaustive et un modèle évalué à l’aveugle obtiennent le même résultat. La conservation du mécanisme augmente le coût total en temps processeur observé. L’amélioration inventive récursive reste à vérifier.
