# V5 public node state review

A funded, governed Prague V5 fixture reproduced the node status review finding at the real serialization boundary. Canonical JSON rejected an authenticated slot tree with `unsupported JSON value type`. The same test passed on the legacy Prague v4 fixture. [Review finding](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67#discussion_r4809322048) · [Reproduction log](v5-node-state-before.log)

The staged correction projects V5 contract storage to its verified root and slot count in the public status response. The legacy storage view retains its slot map. Both `/health` and `/state` use this status response. The regression verifies preserved authoritative state, typed storage identity and certified clock. Both historical readers retain their enrolled closures and admit the exact corrected node source.

**18 source tests passed.** A fresh local wheel also passed the installed STELLAR small workflow, including the fixed historical state and domain readbacks and cold verification of 21, 35 and 63 funded-account waves. The patch applies to both current RC.9 heads. [Tested patch](v5-node-state.patch) · [Passing tests](v5-node-state-after.log) · [Source and proof record](v5-node-state-review.json)

The original PR ceremonies are independently replayable. Both historical runs completed all 18 jobs. Each verified pair of archives authenticated 17 signed validator and witness receipts. Each current head has its own fresh ceremony. [Original #67](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47449689504) · [Original #68](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47458711673)

## Vérification en français

Le test a reproduit l’échec de sérialisation de l’état public avec un contrat Prague V5 certifié. Le correctif expose la racine authentifiée et le nombre de cases de stockage. L’état certifié et les données du profil v4 sont préservés. Les 18 tests ciblés et la qualification locale du paquet installé ont réussi. Le correctif est préparé pour les deux révisions RC.9. Son intégration et la qualification des révisions résultantes restent à faire.
