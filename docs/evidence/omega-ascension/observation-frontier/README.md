# Calibrated observations for SOVEREIGN engineering review

The freeze at `c32a70af001a1e6ceaaa7e66bc1ad581bcb9a6d1` pins five public engineering records, the receipt format, both planners and all four reply-byte caps. A separate selector chose seven initial h123 requirements and seven distinct successor requirements about the deadline differential and qualification scopes after that freeze. Final answers were checked against its separately committed expectations.

At the fixed 8,192-byte reply cap, calibrated observations supported seven correct decisions in each phase. Whole-source transfer supported one initial decision and three successor decisions. All four factorial combinations made zero false acceptances. The exact conventional and compiled planners selected identical portfolios at every cap under the same transport rights. At 1,024 bytes the successor obtained no decisions in either arm. The qualification applies to cold, constrained evidence transfer on this corpus.

The independently checked calibration covers 3,316 typed observations from 147,396 exact source bytes. Its 619-byte receipt binds the source digests, inventory and authenticated index root. Source changes or substitutions invalidate that receipt. One scoped proof can combine observations from several documents. Absence checks reveal their neighboring rows and carry no confidentiality claim.

The study records calibration, compression, acquisition, verification, CPU, memory and wall time. The wire caps exclude the receipt bootstrap, requests and setup. Conventional warm reuse can retain the 20,694-byte compressed source catalogue once and answer later questions without further source transfer. Human and agent labor, electricity, external administration and production adoption are unpriced. This supports a reusable acquisition capability within the frozen experiment. Complete-cost superiority, detached trust commissioning, paid job execution and live activation are outside the measured scope.

## Reproduce

Run from the reviewed project tree and keep the pinned source files unchanged. Use `adjudication.json` for the strict shared-cap, held-out verdict and fidelity cross-check. A new confirmation requires new post-freeze requirements.

```bash
scope=docs/evidence/omega-ascension/observation-frontier
run=$(mktemp -d)
python3 -m unittest tests.test_successor_observations
python3 -m qualification.successor_observation_study run \
  --sources "$scope/sources.json" --freeze "$scope/freeze.json" \
  --cases "$scope/requirements.json" \
  --cases-sha256 1faefa49c4b0c5cf8ec56f436955a932f578254f45200df4ffbab389fe61d575 \
  --output "$run/results.json"
```

## Français

Au plafond préenregistré de 8 192 octets par réponse, l’instrument étalonné a permis sept décisions exactes dans chacune des deux phases. Le transfert des sources entières en a permis une dans la phase initiale et trois dans la phase suivante. Les deux stratégies de planification ont produit des choix identiques à droits égaux, sans fausse acceptation. Le résultat concerne les transferts à froid dans le périmètre mesuré. Il conserve le contrôle de réutilisation à chaud, les coûts d’étalonnage et les coûts non chiffrés. Aucun droit de mise en service ou de dépense n’est conféré.
