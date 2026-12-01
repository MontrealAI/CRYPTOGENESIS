# AUTOGENESIS Ω · Matched inventor research

Research only. This directory contains no signing or deployment path. Its candidate outputs are numbers in a closed grammar, never executable code. It does not modify a protocol, network, proof checker, or release gate.

The source for the inventor proposals is the [model-trial record at qualified revision 67d05f3](https://github.com/MontrealAI/CRYPTOGENESIS/blob/67d05f33406399a1096b592b95e51928c5aec21f/evidence/autogenesis-omega/model-trials.json). The earlier reflective proposals were not evidence of RSI by themselves.

## Executable proposal checks

Run from repository root:

```sh
python3 qualification/autogenesis_rsi/temporal_probe/availability.py /tmp/availability-verdict.json
python3 -m unittest discover -s tests -p 'test_autogenesis_titan_transfer.py' -v
```

The study operationalizes the two proposals on 96 synthetic mathematical evidence-acquisition cases. G₀ tries the direct incumbent first. G₁ first compares eligible one-step alternatives under the simulated time and cost budget. G₂ searches an availability graph, excludes evaluator-only inputs, and chooses the least-cost timely plan. An independent exhaustive enumerator is the strong conventional alternative. G₀ and G₁ are explicit operationalizations, not exact replays of the original language model. Case families are synthetic and share a generator; labels were authored by the same experiment team.

| Case family | G₀ verified | G₁ verified | G₂ verified | Complete conventional |
|---|---:|---:|---:|---:|
| Proof archive | 13 | 19 | 20 | 20 |
| Calibration record | 10 | 17 | 20 | 20 |

The complete conventional method agreed **case for case** with G₂ on accepted outcomes and modeled plan costs and times. G₂ correctly declined an evaluator-only label. That is a useful negative result: causally valid input routing matters; it is not an autonomous discovery or recursive improvement result.

## Separate two-TITAN transfer campaign

Matched local-model search gives **both** arms conventional greedy coverage. Models may invent additional mathematical input generators. It first searches quota allocation and then transfers source development evidence to short-route selection. Only one target arm receives the source generator recipes. The model has no access to confirmation outcomes. Exact numerical comparators and two fresh seed/scale schedules are used after both policies are frozen. Confirmations are separate samples, not external case custody. Counts, overhead, disagreements, and rejected proposals must remain visible.

The original capped protocol is in [the evidence directory](../../evidence/autogenesis-rsi/frozen.json). The completed uncapped run found no inherited advantage. See the [result and CPU replay instructions](uncapped-replay/README.md).

The runtime script is intended for two preconfigured authenticated localhost llama.cpp workers sharing only the generated test workload. The environment-specific key file is not part of this release. No provider API or privileged ledger service is required. Do not evaluate model-authored prose as code.

## Français

Les propositions G₁ et G₂ sont exécutables dans une simulation de recherche hors production. G₂ égale la méthode conventionnelle exhaustive sur les 96 cas et écarte tout résultat dont l’étiquette n’est accessible qu’à l’évaluateur. L’expérience distincte sur deux cartes TITAN compare des générateurs de tests mathématiques avec et sans héritage, à limites égales. Ni l’amélioration récursive, ni la sécurité en production, ni le déploiement souverain ne sont établis par ces essais.
