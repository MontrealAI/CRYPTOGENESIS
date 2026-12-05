# Wallet preview at certified clock activation

On the two governed Prague profiles, the prior wallet could preview at the next height once the certified clock reached a positive slot. At slot zero the same ordinary contract creation preview failed at the enrolled EVM slot check. The reproduction uses a separate governed valueless fixture for Prague v4 and V5. [Review finding](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67#discussion_r4809501037) · [Before](wallet-activation-preview-before.log)

The fix projects the scratch clock to the first admissible EVM slot only when the certified head is at the anchor. The review displays the earliest UTC preview time. For positive slots the preview uses the retained certified timestamp and slot. Both profiles keep their exact enrolled broker and worker specifications.

The regression observes both time and height in the actual constructor result and checks the certified clock and ledger commitment after previewing a creation with value. It also exercises the enrolled block rule at slot zero and at slot one. **21 targeted source tests passed** across Prague time, Prague governance, the historical state-reader source closure and release identity. The two proposed RC.9 source objects are `ecf8be531443c00cf091953695e32a4a5b3835ce` and `60aa6ff1ac8005ecbcca39502bd5581cb4861ddb`. Each requires fresh hosted qualification and independent approval. [Patch for the shared files](wallet-activation-preview.patch) · [Focused verification](wallet-activation-preview-after.log)

Earlier RC.9 evidence remains bound to each run and source. The verifier independently matched 649 files and both historical replay receipts for the hosted state-expansion artifacts on each preceding head. [PR #67 artifact](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47488154713/artifacts/15918863470) · [PR #68 artifact](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47488181551/artifacts/15919521984)

## Français

L’aperçu de la première création de contrat échouait au créneau zéro sous Prague v4 et V5. Le portefeuille projette maintenant l’aperçu au premier créneau EVM admissible et en affiche l’horodatage UTC. Les essais confirment la hauteur et l’heure observées par le constructeur et préservent l’horloge certifiée, l’engagement du registre et les profils d’exécution inscrits. Les 21 tests ciblés ont réussi. Les deux révisions proposées exigent leur propre qualification hébergée et une approbation indépendante.
