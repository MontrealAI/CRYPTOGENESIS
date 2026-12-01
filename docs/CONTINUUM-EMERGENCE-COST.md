# Further-generation cost-coverage auditor

EMERGENCE found that an ancestor process meter could omit the isolated workload’s CPU. Adding two overlapping counters can also overstate total cost. The cost-coverage auditor checks what a performance experiment can conclude from independently justified meter coverage. It operates on the declared accounting model and cannot discover the scope of a real counter by itself.

Define each required work phase as an exclusive nonnegative integer component. A meter constrains the sum over its named components. An unmetered component can have an unknown upper bound. The auditor computes the exact endpoints compatible with all supplied constraints. A strict inequality between the appropriate endpoints is sufficient to compare the two arms. Contradictory evidence or overlapping totals returns `insufficient`. A provably equal fixed total returns `tied`. These are advisory judgments.

The compiled method intersects duplicate constraints, then adds the independent child intervals of each containing scope. Intersecting that sum with the scope’s own constraint preserves the exact feasible interval because the child scopes are disjoint and each child’s integer interval is contiguous. The method defers crossing scopes to an exact branching solver. The conventional comparator applies interval propagation and exact dichotomous branching to all cases. A separate review invocation recomputes both endpoint judgments by the conventional method without importing the compiler.

The pilot translates the earlier observation into a schematic model. Looking only at the two visible launcher units would credit the candidate. The stated meters cover additional exclusive work, giving it a lower bound of seven, above the reference upper bound of six. The synthetic unit values illustrate the accounting issue. They do not reprice the preceding experiment.

The pilot records its alternatives through the pinned HARNESS and SUCCESSOR implementations. Graph identifies the adverse evidence and checked result. Flywheel stores the source-scoped audit operator only after the independent replay. A retained method receives the new case and the separately retained input hash. No production network, credentials, signing state or deployment operation is available.

## Held-out qualification

An independent evaluator sealed six synthetic receipts before inspecting the constructor. The constructor and evaluator-side contract were frozen at `338cdf9584075d741c1b0d6f5429b1a90f263fd8` before their release. The evaluator matched all 12 output files across two runs against independently authored literal and branch-and-bound methods. It rejected 12 negative controls involving contradictions, unsupported comparisons, numerical types, and malformed or altered results. The builder also refused an incorrect input hash with empty stdout.

| Receipt | Candidate total | Reference total | Verdict |
| --- | --- | --- | --- |
| Crossed meter scopes | 33–36 | 45–49 | Candidate cheaper |
| Unmetered overhead | At least 16 | 16 | Insufficient |
| Strict separation with unknown maximum | At least 27 | 22–26 | Reference cheaper |
| Crossed contradictory integer constraints | Inconsistent | 2–5 | Insufficient |
| Exact tie | 8 | 8 | Tied |
| Touching endpoints | 190–192 | 192 | Insufficient |

The compiled auditor visited 120 exact-search boxes across the six cases, compared with 219 for the matched conventional method. It used the exact fallback for four of the twelve arm-accounting problems. The complete paired execution including pilot, namespace checks, independent review, and retention reported conservative CPU of 1.608 and 1.578 seconds. The exact arm took 1.678 and 1.860 seconds. Measured elapsed phases were 2.461 and 2.528 seconds for the compiled arm and 2.581 and 3.016 seconds for the exact arm.

Solver-only CPU on the holdout was higher for the compiler in both runs, at 5.22 and 5.99 ms versus 3.54 and 1.71 ms. The separate conventional control measured a narrower, cold execution envelope. Those scopes and unmetered authoring prevent a whole-cost speed claim from the experiment. The result establishes a usable portable verifier and a bounded alternative for qualifying cost claims. Recursive inventive improvement remains unverified.

[Reproducible measurements](../evidence/emergence-cost-method.json) · [Independent acceptance](../evidence/emergence-cost-independent.json) · [Independent conventional control](../evidence/emergence-cost-control.json)

## Reproduce

```sh
python -m qualification.cost_method \
  --input qualification/emergence_cost_pilot.json \
  --expected-sha256 1bfe05f4f7e871db521729aca6ae50847d41eb6c87979fd49d8d73e991b987a7 > cost-audit.json
python -m cryptogenesis.cost_coverage \
  --input qualification/emergence_cost_pilot.json \
  --expected-sha256 1bfe05f4f7e871db521729aca6ae50847d41eb6c87979fd49d8d73e991b987a7 \
  --proposed cost-audit.json
```

To run the isolated experiment, supply the local source-pinned FRONTIER checkout to `qualification.cost_gate` as `--frontier-source`. Pass each independently pinned case as `--case PATH=SHA256`. The gate records detached review, prefix isolation and retention costs, cold process CPU, and peak RSS. The standalone cost method defaults to the conventional exact solver because its solver-only measurements were lower. Use `--arm compiled` to select the retained experiment. [Withheld fixture hashes](../qualification/emergence_cost_holdout/freeze.json)

[Prior undercount and corrected resource evidence](../evidence/emergence-readiness.json) · [Frozen protocol](../qualification/emergence_cost_freeze.json)

## Français

Le vérificateur compare les bornes exactes de deux coûts à partir des phases exclusives et des compteurs déclarés. Les mesures peuvent se chevaucher. Une phase sans borne supérieure peut rendre la comparaison indéterminée. Les verdicts sont consultatifs et les limites réelles des compteurs exigent une vérification distincte.

Les deux exécutions ont produit les douze résultats attendus sur six cas cachés. Le nouvel outil a réduit le nombre d’états examinés. Le calcul isolé du résultat a toutefois pris davantage de temps processeur sur les deux séries. L’essai établit une capacité de vérification bornée. Il ne démontre pas d’amélioration inventive récursive.
