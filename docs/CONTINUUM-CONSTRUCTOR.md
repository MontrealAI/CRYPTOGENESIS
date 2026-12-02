# Compile defensive continuity checks

The constructor turns stated evidence requirements into a portable decision graph. The input is a goal, a set of acceptable routes, and the costs of inspecting evidence. The constructor receives no observations and no desired program. It builds and tests alternatives before retaining a selected instrument.

A program can request a named Boolean observation or conclude that the goal is supported, refuted or requires more evidence. An independent interpreter enumerates every potential observation assignment. It verifies that each positive or negative conclusion follows from the observations on its path. Every path respects the budget and uses each check at most once. The launcher rechecks the entire artifact against its exact task digest before reading an observation. Judgments are advisory and depend on the truth and completeness of the declared evidence.

## Construction and evaluation

| Arm | Method |
| --- | --- |
| Direct engineering | Compile the earlier frontier-authored frequency-per-cost order. |
| Conventional specialist | Use the unrestricted exact dynamic program over all affordable first checks. |
| Unchanged method | Compile the previous adaptive ranking with one choice per state. |
| Initial constructor | Independently qualify all three one-choice orderings and retain the best. |
| Expanded constructor | Search three possible widths for each ordering and qualify every candidate. |
| Retained search | Synthesize the smallest search subset preserving the best program on every development task. Freeze it and apply it to fresh tasks. |
| Ablation | Allocate the same search slots in predefined catalog order without the retained subset. |

The pinned HARNESS EvidenceIndex records bounded construction attempts. Successor dispatches the selected checks, Graph traces qualification and inheritance, and Flywheel binds the retained search policy to the exact source and development receipt. A fresh task requires fresh program qualification. The optimization target is the number of safely decided assignments, followed by lower aggregate evidence units across the full truth table.

The hypotheses stay bounded to typed Boolean requirements. A source author designed the available search operations. A runtime selects method parameters and constructs new programs within that space. Native signing, infrastructure changes, field evidence collection and arbitrary generated code are outside the launcher.

## Observed qualification

A separate reviewer selected five tasks after the executable freeze at `60bb0991f8421cdd69ab5e99437891fc46cd3d53` and the retention of the search policy. The supplied tasks cover reserve authority, peer catch-up, restoration of an anti-rollback floor, executable research review and mathematical proof intake. The synthetic preconditions describe all possible assignments. They supply neither deployment observations nor desired programs. [Exact reviewer tasks](../qualification/continuity_synthesis_holdout.json)

| Arm | Resolved / 1,024 | Evidence units | Constructor states | Assignment checks during qualification |
| --- | ---: | ---: | ---: | ---: |
| Direct engineering | 968 | 4,952 | 99 | 1,024 |
| Exact conventional specialist | 980 | 3,992 | 5,886 | 1,024 |
| Unchanged method | 976 | 4,496 | 97 | 1,024 |
| Initial constructor | 976 | 4,496 | 283 | 3,072 |
| Expanded constructor | 980 | 4,024 | 6,142 | 9,216 |
| Retained search | 980 | 4,072 | 1,400 | 1,024 |
| Ablation | 844 | 7,184 | 87 | 1,024 |

Expanded search safely resolved four more assignments and reduced total declared evidence expense relative to the initial constructor. It required 6,144 additional validation assignment checks. The retained search matched expanded coverage, added 48 evidence units, and reduced qualification to 1,384 assignment checks and 1,855 construction states including development. The exact conventional specialist achieved the same coverage with 80 fewer evidence units than retained search and 1,024 qualification checks. The original adaptive selector also lost the earlier exhaustive specialist comparison. [Previous method and adverse result](CONTINUUM-RESEARCH.md)

The 85 candidate programs compiled across the seven reviewer arms passed 17,408 independent assignment checks. A separate process replayed the 35 selected programs. The retained anti-rollback floor program returned supported at 14 units and refuted the fixture with rollback at five units. The result records phase time and arm-specific planning, checking and retention time. Evidence units are fixture costs, and model and human design effort have no complete measurement. [Observed costs and portable program](../evidence/continuum-constructor.json)

The finite constructor automatically generated useful portable artifacts and the retained search policy was reused. The campaign provides bounded evidence of method search and a trade-off at the next generation. It leaves superiority over the conventional specialist, autonomous extension of the underlying search space, and recursive improvement of cryptographic invention unverified.

## Reproduce

```sh
python -m qualification.frontier_checkout /tmp/frontier-for-constructor
jq '[.cases[].task]' qualification/continuum_research_development.json > /tmp/continuity-constructor-train.json
python -m qualification.continuity_synthesis train \
  --suite /tmp/continuity-constructor-train.json --state /tmp/continuity-constructor \
  --frontier-source /tmp/frontier-for-constructor
python -m qualification.continuity_synthesis evaluate \
  --suite qualification/continuity_synthesis_holdout.json \
  --expected-suite-sha256 3d793b4734cfd8ed5f14928998b904681148b1fb3142e822da34946a0dc80038 \
  --state /tmp/continuity-constructor --frontier-source /tmp/frontier-for-constructor \
  --method-receipt METHOD_RECEIPT
```

Training emits `method_receipt`. Save it independently and supply it to the second invocation. Inputs are a JSON list of `cryptogenesis.continuity-question.v1` tasks. Each check has an ID and integer cost in evidence units. Each requirement states alternative routes, with every literal in a route required and a leading `!` marking a false observation. The evaluator records detailed counts, timings and an immutable receipt with each selected program's digest.

```sh
python -m qualification.continuity_synthesis run \
  --state /tmp/continuity-constructor --task TASK.json \
  --program-receipt PROGRAM_RECEIPT --observations OBSERVATIONS.json
```

Use the selected case's task object and exact `program_receipt`. Pass only observations obtained under the applicable verification policy. The graph requests the subset its path needs. Outputs include the terminal decision, observations actually used and consumed units.

## Français

Le constructeur transforme des exigences explicites et un budget en graphe de décision exécutable. Il reçoit les voies possibles et le coût des observations. Les observations effectives arrivent uniquement à l’exécution de l’instrument retenu.

Un interpréteur distinct vérifie toutes les affectations possibles. Chaque conclusion doit découler des observations de sa branche. Chaque voie respecte le budget et évite les vérifications répétées. Les reçus de méthode et de programme lient les résultats à leur portée et à leur source exactes. Le résultat a une portée consultative.

Sur 1 024 affectations, la recherche élargie a tranché 980 cas avec 4 024 unités. La méthode retenue a tranché les mêmes 980 cas avec 4 072 unités et moins d’exécutions de qualification. Le spécialiste conventionnel a atteint la même couverture avec 3 992 unités. L’avantage opérationnel et l’amélioration récursive restent à établir.
