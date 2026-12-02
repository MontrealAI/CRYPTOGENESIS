# Exact constructor selection experiment

The previous retained shortlist proposed one inexpensive constructor per task. It matched expanded coverage and consumed more evidence units. This experiment retains a recipe that searches for an exact solution without considering every branch. All programs still pass independent exhaustive qualification before use. [Previous measured comparison](CONTINUUM-CONSTRUCTOR.md)

Within the declared independent Boolean observation space, a check can be omitted if flipping it leaves the requirement formula unchanged for every remaining assignment. If the current candidate resolves all assignments, each alternative root must pay its cost across every assignment and examine every other coordinate whose flip changes the decision on that path. The weighted sum of these necessary checks provides a lower cost bound. The constructor prunes an alternative only when its bound cannot improve the already fully resolved incumbent.

The runtime compared four combinations of ordering and pruning on the five earlier reviewer tasks. All matched the exact conventional score. It retained the lowest-state recipe and froze it before a separate reviewer supplied the next tasks. The benchmark reran the exact specialist, the previous retained shortlist and the selected constructor with pruning removed. [New reviewer tasks](../qualification/continuity_selection_holdout.json)

## Results

| Method | Resolved / 992 | Evidence units | Search states | First / repeat arm wall time | First / repeat arm CPU time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Earlier retained shortlist | 848 | 4,088 | 920 | 18.6 / 20.4 ms | 10.2 / 12.0 ms |
| Exact conventional specialist | 848 | 3,856 | 3,229 | 23.5 / 23.8 ms | 14.5 / 15.2 ms |
| Pruned search | 848 | 3,856 | 3,057 | 28.7 / 34.4 ms | 21.4 / 24.2 ms |
| Pruning removed | 848 | 3,856 | 3,229 | 29.7 / 37.5 ms | 20.4 / 26.4 ms |

The selected program agreed with the exact specialist on the individual judgment or abstention for all 992 assignments. Its evidence cost fell on 16 assignments and rose on 16, with equal aggregate cost. A clean rerun produced all 20 identical selected program receipts.

Pruning reduced expanded states by 172 and took more wall and CPU time than the specialist on both runs. Charging selection brings the pruned method to 30,147 states and 6,112 assignment checks, compared with 3,229 and 992 for the specialist. This campaign retains the specialist. It demonstrates an executable, scope-bound construction variant and transfer of a selected recipe, with no measured end-to-end improvement. [Observed receipts, counters and adverse results](../evidence/continuum-selection.json)

## Reproduce

```sh
python -m qualification.frontier_checkout /tmp/frontier-for-selection
python -m qualification.continuity_selection train \
  --suite qualification/continuity_synthesis_holdout.json \
  --state /tmp/continuity-selection --frontier-source /tmp/frontier-for-selection
python -m qualification.continuity_selection evaluate \
  --suite qualification/continuity_selection_holdout.json \
  --expected-suite-sha256 c59971a49409edc886c6f171c2aa6fa7db3f8936a1ff48f8a5da35f5a5bf46ed \
  --state /tmp/continuity-selection --frontier-source /tmp/frontier-for-selection \
  --freeze-receipt FREEZE_RECEIPT
```

Use the train output's `freeze_receipt`. A new state directory enables independent replay. Scope pins include the constructor, verifier, evaluator, upstream source, earlier shortlist evidence and declared acceptance rules. Arm times include construction, exhaustive qualification and program persistence. Evidence units are declared costs. Model and human design effort remain unmetered.

## Français

L’expérience compare quatre méthodes qui réduisent la recherche tout en conservant le résultat exact. La méthode retenue reproduit les mêmes jugements que le spécialiste sur les 992 affectations. Elle explore 172 états de moins, exige davantage de temps sur les deux exécutions et ajoute le coût de sélection. Le spécialiste conventionnel reste le contrôle retenu.
