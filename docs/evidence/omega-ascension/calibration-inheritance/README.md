# Reusable calibration across engineering evidence revisions

The published freeze at `a8ddcb2e73d6e1bfc4dcd6f615d36f811bc27bcd` preceded selection of six h107 and six h123 requirements. The successor checks use typed comparisons between separate published records. An independently written evaluator reconstructs the snapshots and observations from the pinned originals and compares the verdicts with the separately committed expectations.

The successor reused four audited source capabilities and recalibrated the changed checkpoint and reconciliation files. Full recalibration yielded the same successor snapshot byte for byte. A fresh process restored the retained files and produced the same snapshot after reading only the two changed original sources. The five frozen tests cover changed inputs, corrupted retained rows, stale replies, retired source requests and typed cross-source equality.

| Measured quantity | Whole-source or full recalibration | Retained calibration and scoped delivery |
| --- | ---: | ---: |
| Source bytes recalibrated at h123 | 162,251 | 24,207 |
| Cold h123 reply bytes | 12,753 | 3,828 |
| Cold h107 reply bytes | 12,431 | 3,609 |
| Successor CPU for recalibration and any restoration | 64.32 ms | 37.10 ms |

The ordinary warm raw-source comparator fetched the same 24,207 changed bytes. Its retained inputs occupied 159,254 bytes, and its source-authentication CPU was 2.33 ms. The portable index occupied 336,353 bytes. The cold reply comparison includes the new snapshot receipt and assumes a separately authenticated catalogue. The timings are from one executor. Personnel, electrical costs and external assurance remain unpriced. No planner or complete-cost superiority is inferred.

The [adjudication](adjudication.json) and [controls](controls.json) record separate evaluation steps. Catalogue and receipt authority still require independent authentication in production. The evidence concerns published historical observations and grants no settlement, commissioning or spending authority.

## Reproduce

Run from the frozen method tree with the published evidence files present. Execute the R18 fidelity tests before reviewing the trial. The programme regenerates the two snapshots from the pinned original bytes. Timing fields can vary.

```sh
evidence=docs/evidence/omega-ascension/calibration-inheritance
run=$(mktemp -d)
python3 -m unittest tests.test_calibration_inheritance tests.test_successor_observations
python3 -m qualification.calibration_inheritance_study run \
  --sources "$evidence/sources.json" --contract qualification/calibration_inheritance_contract.json \
  --freeze "$evidence/freeze.json" \
  --freeze-sha256 a38fa006827ef8ac0e4c1d168988874fa05fb560ca9bdb55f846b3623f8a75c7 \
  --cases "$evidence/requirements.json" \
  --cases-sha256 3f3d876fffbb3aa8a659683a9ffc728653a7ac8910912eb7c4c6e1e460776eca \
  --output "$run/results.json"
```

## Résumé français

Au passage de h107 à h123, quatre étalonnages sont réutilisés et deux sources modifiées sont relues. La révision intégrale et la reprise produisent la même empreinte. Un nouveau processus retrouve cette empreinte à partir des preuves conservées et des deux sources modifiées. Le volume relu passe de 162 251 à 24 207 octets. La réponse à froid à h123 passe de 12 753 à 3 828 octets. La réutilisation conventionnelle à chaud relit aussi 24 207 octets et conserve moins de données. L’essai ne confère aucun droit de mise en service ou de dépense.
