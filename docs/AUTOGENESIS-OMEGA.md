# AUTOGENESIS Ω · Discovery, lock correspondence and native migration

A bounded Astra Ultra discovery run selected a gap between the signed consensus vectors and the formal fresh-vote rule. The resulting passive instrument reproduced the rule for all decoded order and equality classes in its scope. A separate Astra trial derived the same result directly. The direct proof is the preferred method for establishing this particular implication. The certificate is retained for executable replay and drift detection.

The qualified base is `5cddafe463a7094c4269144d7cd82db2e951b8df`. The EVOLUTION originals, the five-theorem and 385-statement qualification, the earlier numerical results and the signed historical archives remain in their recorded editions. [Previous offline evidence](AUTOGENESIS.md) · [Model observations and limits](../evidence/autogenesis-omega/model-trials.json)

## Check the decoded lock rule

The selected freshness subdecision sits after durable-position and same-slot checks in `_Signer.vote` and before signing. Its inputs are the requested round, legal phase and proposal, the latest precommit summary if present, and the optional proof summary. A supplied proof checked by this branch is assumed authenticated. The checked source and theorem commitments are in the certificate.

- A precommit requires a prevote proof for the requested value. The executable inclusive lower and upper bounds both equal the vote round, so the proof round must equal it.
- A prevote with no lock or the same value reaches the signing boundary without checking a proof.
- A differing locked value requires an authenticated prevote for the new value. The helper checks `lock_round <= proof_round <= vote_round - 1`. On integers the right bound is exactly `proof_round < vote_round`, including vote round zero. Translating Python subtraction into truncated `Nat` subtraction would introduce an incorrect round-zero class.

These are all branches in the reviewed fragment. Its decision depends only on optional presence, phase, value equality and the weak order of the three round inputs. Ranking the distinct round inputs preserves each comparison. The generator matches the pinned Python syntax before issuing a certificate. The reviewer uses a different enumeration, checks 1,224 actual pre-sign evaluations with no signing backend, and projects 160 fresh cases from the original committed Lean vectors, including 68 permissions. It confirms all 246 classes. A stricter odd-round rule outside the grammar, an omitted class, an altered decision and an incorrect pin are rejected. The direct proof of the source normalization is part of the assurance argument. There is no new kernel-level proof of Python or SQLite semantics.

```sh
python3 -m qualification.autogenesis_omega.lock_certificate /tmp/decoded-lock.json
python3 -m qualification.autogenesis_omega.lock_review /tmp/decoded-lock.json
python3 -m qualification.frontier_checkout /tmp/autogenesis-omega-frontier
python3 -m qualification.autogenesis_omega.study \
  --frontier-source /tmp/autogenesis-omega-frontier --output /tmp/autogenesis-omega-study
```

The HARNESS evidence index and SUCCESSOR verify the passive submission. Graph records source, experiment and acceptance relationships. Flywheel stores and recovers the scoped procedure. A separate observer verification applies the retained source check to status and exact digest comparisons. The original source-monitor path receives seven offline observations with disposable payloads derived from the publicly qualified libsodium 1.0.18 and 1.0.22 version records. Both approaches retain the last successful digest through outages and emit exactly one review after the actual version change in the fixture. The complete direct run gives the same result. The separate process-CPU observations include both routes, retention and the pinned runner load. One paired execution establishes neither a repeatable difference nor a full-cost advantage. [Complete study and receipts](../evidence/autogenesis-omega/)

The scripts validate decoded decisions for pinned fragments. Proof authentication, earlier position checks, SQLite history extraction, the runtime's durable state, real rolling policy changes and external review remain separate obligations. Source drift outside the declared fragment stops the check.

## Verify the new valueless histories

| Cohort | Retirements | Signed blocks | Live checks | Wall time with verifier replay |
| --- | --- | ---: | ---: | ---: |
| 4 validators | Lattice then hash-based | 19 | 29/29 | 370.259 s |
| 7 validators | Hash-based then isogeny research | 22 | 32/32 | 463.392 s |

Both rehearsals preserved the expected balances `alice = 963` and `bob = 37`, reproduced a terminal certificate over loopback mTLS and held the certified head after the subsequent modeled signer loss. The standalone replay verified all 41 governed seals using freshly compiled verifier-only providers, against the exact chain and tip commitments recorded by the controller. The verifier runtime rejects key generation and signing. Both cohorts ran on one managed x86-64 host. The requested Ubuntu workstation and GPUs were not attached to the executor.

The [native qualification receipt](../evidence/autogenesis-omega/native-qualification.json) records sources, binaries, separate build identities, chain and tip commitments, checks, input digests, CPU and memory. [Standalone replay](../evidence/autogenesis-omega/native-replay.json). The two complete evidence archives are in the separately delivered `CRYPTOGENESIS-AUTOGENESIS-OMEGA-NATIVE.zip`, SHA-256 `78733ab48851c4180b3e2de440a9abd5a7bb03e24676fae1a63d05dc612af429`. These are fresh test histories with distinct identities from the previous hosted campaign.

Use the pinned toolchain and provider inputs in [EMERGENCE RESERVE](EMERGENCE-RESERVE.md). Authenticate the separate chain and tip commitments. With the public directories from the ZIP, replay both in one invocation.

```sh
python3 -m qualification.autogenesis_omega.native_replay \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --campaign "$FOUR_DIRECTORY" "$FOUR_CHAIN" "$FOUR_TIP" \
  --campaign "$SEVEN_DIRECTORY" "$SEVEN_CHAIN" "$SEVEN_TIP"
```

The bundled original failure logs document two failed initial launches caused by the first measurement driver's missing multiprocessing main guard. The successful retry changed only the measuring driver and used fresh output locations. The native dependencies were obtained from the signed Debian snapshot already pinned by the project and the two existing archive pins. CMake ran inside the existing credential-free, socket-restricted build sandbox. The earlier blocked standalone download was unnecessary.

## Scientific verdict

A model selected a real problem from repository evidence and proposed the approach. External implementation and an independently structured internal reviewer produced a scoped proof instrument and one distinct transfer. Direct proof and direct observer replay remain preferred complete alternatives. One run per model arm gives no estimate of reliability or comparative discovery rate. Hosted UI observations bound elapsed time. The run lacks exact token counters, human time accounting, external acceptance and matched full costs. Independent acceptance means an independently admitted result, beyond the separate checker used here. The inventor proposed requiring two cases with identical visible evidence and opposite independently verified answers. Its follow-up identified an unresolved dependency on labels available only to the evaluator and proposed checking when each input could be produced. Both changes remain unpromoted. Neither recursive improvement nor an expanded attainable outcome over the strongest complete alternatives is established.

The local base regression run collected 414 tests with one SoftHSM fixture class skipped because its module was unavailable. The independently governed production gates do not rely on this research evidence.

## Français

Le modèle a choisi le rapprochement du contrôle de verrouillage en Python avec la règle Lean à partir des résultats publics et des limites du projet. Le générateur et le vérificateur distinct ont couvert 246 classes d’entrées décodées, 1 224 évaluations du code et 160 vecteurs d’origine. Les quatre contrôles défavorables ont été refusés. Une preuve directe plus simple obtient la même conclusion. Elle demeure la méthode de référence. Le certificat est conservé pour le rejeu et la détection d’un changement de code.

HARNESS, SUCCESSOR, Graph et Flywheel vérifient, relient et conservent la procédure. Le transfert au contrôle des observations de libsodium a reproduit les verdicts de l’approche directe. La méthode habituelle reste préférable. Le moteur a proposé des changements à sa méthode de recherche. Les essais ne démontrent ni un gain à coût total comparable, ni l’amélioration récursive du moteur.

Les cohortes de quatre et sept validateurs ont produit 19 et 22 blocs certifiés. Le rejeu sans capacité de signature confirme les deux historiques publics et les soldes attendus. Il s’agit de deux essais locaux sans valeur, sur une seule machine de recherche. Le dossier ZIP contient les journaux publics, les certificats, les engagements de source, les identités binaires et les mesures. Utilisez les commandes ci-dessus avec des engagements authentifiés séparément pour rejouer les résultats.
