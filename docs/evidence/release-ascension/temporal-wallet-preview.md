# RC.9 wallet review finding and tested correction

**RC.9 remains NO-GO.** Both enrolled heads were marked ready for independent review. They retain their exact ceremony runs. The automated review on PR #67 identified a failure in Prague v4 wallet simulation. A new regression reproduced the failure on the pinned integration head. Both pinned sources contain the same wallet simulation code.

The simulation executes at the next block height. The correction gives Prague v4 the same scratch-state time handling as V5. It reuses the verified timestamp and slot and sets the simulated height to the next block. The real ledger, certificate rules, settlement clocks and Prague execution profiles retain their existing behavior. The regression exercises real governed v4 and V5 profiles, checks the returned timestamp and block number, calls the wallet’s review path, and verifies the retained clock and state.

| Check | Result |
| --- | --- |
| Original integration head plus the regression | Reproduced `invalid matching certified temporal height` |
| Patched integration checkout | 16 tests passed |
| Patched stacked RC.9 preparation checkout | 36 tests passed |
| Newly built and installed local Linux wheel | Wallet regression passed for both profiles |

[Automated finding](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67#discussion_r4809087064) · [Tested patch](temporal-wallet-preview.patch) · [Before](temporal-wallet-before.log) · [Integration suite](temporal-wallet-after-67.log) · [Stacked suite](temporal-wallet-after-68.log) · [Installed check](temporal-wallet-installed-check.log) · [Exact source, digest and gate record](review-open-readback.json)

Run the following in a separate checkout of either exact base in the gate record. The patch is local review evidence. The pinned ceremonies retain their historical value, and the corrected heads will require their own hosted results and independent approval before canonical integration.

```sh
git apply --check "$PATCH"
git apply "$PATCH"
python -m unittest tests.test_prague_state_governance.PragueStateGovernanceTests.test_temporal_wallet_previews_preserve_certified_clock_and_state -v
```

## Résumé français

La revue automatisée de la PR nº 67 a repéré un échec de la simulation du portefeuille avec Prague v4. Le test de régression a reproduit l’erreur sur la révision épinglée. La correction conserve l’heure et le créneau certifiés dans une copie et y inscrit la hauteur simulée suivante. Les 16 tests de l’intégration corrigée, les 36 tests de la révision de préparation corrigée et le contrôle du paquet Linux fraîchement installé ont réussi. Les révisions corrigées doivent franchir leurs propres cérémonies et obtenir une approbation indépendante avant l’intégration canonique.
