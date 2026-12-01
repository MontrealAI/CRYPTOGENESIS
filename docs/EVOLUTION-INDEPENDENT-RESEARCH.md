# Reproducing the EVOLUTION research comparisons

The test evaluates a data-only instrument for discrepancies in public CRYPTOGENESIS receipts. One submitted program cross-checks historical ownership reports. A second procedure asks which additional labeled observations would help discriminate between plausible checks. All decisions concern the scope of an experiment. Verifying the actual ownership state still requires its independently trusted anchors and the certificate verifier.

## What the detached reviewer checked

The scientific acceptance conditions, resource categories and negative-result rules were fixed at `606bdee4852ab070ba2a5a5a28199352e6755c57`. A separate evaluator sealed six cases and 32 literal answers at `909860db28ca4293a124a5a5348197d658afe43c`. The instrument was frozen at `8c183a59351963cb328d8296e0e690589c48d652` before disclosure. These cases project checkpoint policy pairs, repeated investigation outputs, reserve qualification scope and resumed timeout evidence from four original receipts. All 32 query records, decisions and source hashes reproduce from the release. The checkpoint and reserve source files also supplied development evidence. The evaluator separately selected field projections, controls and expected results. A second answer key exhaustively enumerates all admissible hypotheses on the six small cases. [Acceptance contract](../qualification/evolution_independent_contract.json) · [Holdout commitment](../qualification/evolution_receipt_holdout_freeze.json) · [Public projections](../qualification/evolution_receipt_cases.py)

Two original archive-to-checkpoint pairs retained their expected ownership corroboration, and the frozen program identified all 32 development discrepancies. The evaluator rebuilt the join by chain identity and checked both quorum cohorts against the original public reports. A fresh one-unit discrepancy in a single account balance yielded an abstention. A direct field-by-field comparison identified the discrepancy. A second control combined two separately consistent policy pairs into a committee pairing absent from both enrolled policies. All equality checks still held. These controls explain why an independently enrolled policy and typed comparison of the complete balance map remain necessary. [Scoped review receipt](../evidence/evolution-binding-program-review.json)

For the follow-on experiment the evaluator selected six additional receipt problems from six other files in the same release. They cover paired finality-signature counts, pinned vector digests, emulated architecture statements, scope across reports, signature-control coverage, and the arithmetic quorum-intersection bound. The procedure received only unlabeled candidates and training records. Each selected record consumed one oracle question. The evaluator alone saw the fixed confirmation rows and literal source-derived answers. Three conjunctive strategies and a separately coded exact query-by-committee specialist operated under the same two-question maximum per case. The known-schema rule gives an upper bound with access to extra domain knowledge. [Frozen confirmation and scoring conditions](../qualification/evolution_probe_holdout_freeze.json) · [Source projections and oracle](../qualification/evolution_probe_cases.py)

Every submitted solver ran in a fresh namespace with one read-only input, no user home, and loopback-only networking. The evaluator separately checked results, retained abstentions and incorrect definitive answers, and rejected 42 altered result envelopes. CPU is measured inside each sandbox process. Launcher-visible CPU may overlap and is reported separately. Raw records retain per-case time, memory, commitments and outputs. The comparison records no exact model inference expense, human effort or maintenance cost. The cold-process timing for the independently coded solver covers valid pinned task files. The unchanged EMERGENCE mission dispatcher and both prior advisory CLIs each declined this new interface at the original source revision. [Unchanged baseline](../evidence/evolution-binding-baseline-interfaces.json)

## Measured outcomes

The induced, conventional exact, separate specialist and blind frontier-model solvers each matched all 32 frozen grammar decisions on both runs. Removing cross-field equalities left 18 of 32 observations unresolved relative to the literal answer key. The constructed pass used 0.412 and 0.407 seconds of cold payload CPU across six cases. The detached exact specialist used 0.301 and 0.359 seconds, and the blind direct model implementation used 0.286 and 0.304 seconds. Its author recorded 128.774 seconds between the first clock sample and source freeze. Model inference and total human costs were unavailable. [Receipt judgments and process meters](../evidence/evolution-receipt-independent.json) · [Blind direct freeze](../evidence/evolution-direct-freeze.json)

| Question-selection method | Correct | False consistent | False inconsistent | Abstained | Questions asked | Payload CPU on two runs |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| No extra question | 12 | 0 | 1 | 15 | 0 | 0.393 s / 0.331 s |
| First unresolved question | 22 | 2 | 1 | 3 | 11 | 1.138 s / 1.111 s |
| One-step construction | 22 | 2 | 1 | 3 | 11 | 1.145 s / 1.143 s |
| Two-step construction | 22 | 2 | 1 | 3 | 11 | 1.092 s / 1.120 s |
| Exact conventional query by committee | 22 | 2 | 1 | 3 | 11 | 1.053 s / 1.068 s |
| Blind frontier-model selector | 19 | 2 | 1 | 6 | 11 | 1.073 s / 0.936 s |

The two false consistencies were unsupported portability claims. One legitimate arithmetic quorum intersection was rejected. The query selectors can trade abstention for error when the actual source rule falls outside the conjunctive grammar. The selector authors saw neither the confirmation queries nor the oracle labels before source freeze. Two fully metered runs reproduced every query choice and decision. The acquisition benchmark evaluates selector quality using the same frozen downstream classifier for each arm. [Acquisition evidence and checksummed trials](../evidence/evolution-acquisition-independent.json)

| Claim | Scoped verdict |
| --- | --- |
| INVENT | VERIFIED for bounded synthesis of a passive history-corroboration program inside the supplied grammar and independently scoped review. The admissible operators and candidate problems were supplied. |
| COMPOUND | PARTIALLY VERIFIED. Retained construction transferred to distinct receipt tasks. All complete conventional decisions were also attainable without the retained mechanism. |
| SELF-IMPROVE | NOT VERIFIED. A compiled selector asked new discrimination questions. The conventional exact and first-eligible procedures matched its decision quality. The analysis found additional false consistencies. |
| RECURSE | NOT VERIFIED. The contingent further-generation experiment is reproducible. An autonomous improvement of the procedure that discovers method changes remains unestablished. |

## Independent reproduction

Use Linux with Python 3.12 or later, Bubblewrap, unprivileged user/network namespaces and `prlimit`. From the exact release checkout, run the comparisons below. The frozen test files and specialist code are part of the repository. Runtime costs will vary between machines. The original input hashes, literal judgments and deterministic solver choices are the reproducibility targets.

```sh
python -m unittest discover -s tests -p test_evolution_independent_review.py
python -m qualification.evolution_receipt_review --candidate-root . \
    --direct-solver qualification/evolution_direct_decisions.py > receipt-review.json
python -m qualification.evolution_probe_review --candidate-root . \
    --direct-selector qualification/evolution_direct_questions.py > query-review.json
```

To observe the previous release on the same new task, use a clean `bd17c8c` checkout and supply the pinned FRONTIER source using the project's existing staging command.

```sh
git worktree add --detach ../emergence-baseline bd17c8cc1ae60bee29af686e71feec09ddf78d02
python -m qualification.frontier_checkout /tmp/frontier-evolution
python -m qualification.evolution_baseline_probe \
    --baseline-root ../emergence-baseline --frontier-source /tmp/frontier-evolution
```

## Reproduction en français

La campagne compare un instrument consultatif, un spécialiste conventionnel exact et un agent distinct sur des extraits de vraies pièces de qualification. Les cas, les réponses, les sources et le budget ont été figés avant la divulgation. L’évaluateur dispose d’un oracle indépendant. Les programmes reçoivent une seule entrée en lecture seule à la fois. Les commandes ci-dessus reproduisent les décisions et les contrôles sur Linux.

La cohérence des champs ne certifie jamais la propriété des actifs. Une variation d’une unité du solde illustre la limite de l’instrument appris. Le contrôle exhaustif du solde et la politique de comité approuvée séparément restent nécessaires. Les coûts de calcul et les abstentions sont mesurés. L’inférence du modèle et l’effort humain restent sans mesure exhaustive. Cette évaluation interne permet de reproduire les résultats expérimentaux. L’autorisation de production et l’évaluation externe relèvent d’instances distinctes.

Les quatre méthodes complètes ont produit les 32 réponses attendues à deux reprises. Sur les 28 nouvelles confirmations, le choix de deux questions au maximum a donné 22 réponses exactes, 3 fausses et 3 abstentions pour le spécialiste conventionnel, le premier choix admissible et les deux méthodes construites. Le modèle direct a obtenu 19 réponses exactes, 3 fausses et 6 abstentions. Chaque méthode active a utilisé 11 questions sur l’ensemble des six cas. Deux conclusions de portabilité ont été acceptées à tort. L’essai confirme la construction et le transfert bornés. Il laisse ouverte la supériorité de l’inventeur et de son procédé d’amélioration.
