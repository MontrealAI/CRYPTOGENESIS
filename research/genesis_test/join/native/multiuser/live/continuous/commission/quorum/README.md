# Publishing certified TEST proofs · Publication des preuves TEST certifiées

**Private review only.** No live signer, write gateway, network listener or new authority. The published Debian service, its proposed exchange repair, browser and mirror2 ZIP are unchanged. This new process can consume a stream of completed native proofs from an isolated public exporter. It cannot create a vote, cause a timeout, renew a witness checkpoint or certify a payment.

**Examen privé.** Ce processus reçoit des preuves natives complètes d’un exportateur isolé. Il ne crée aucun vote, ne déclenche aucun changement de tour, ne renouvelle aucune attestation et ne certifie aucun paiement. Le service Debian publié, la correction proposée, le navigateur et l’archive mirror2 restent inchangés.

## How it works

- Authenticate the independent chain pins. For a restart, supply an independently retained target at or below the durable head. Startup replays the retained history and checks that target. A local disk alone cannot establish the latest head.
- Feed one canonical JSON line per height from a trusted local public-proof exporter. Each object contains only `seals`, `checkpoints` and `receipts` for that height. The separate profile contains `chain`, `genesis`, `pin` and `policy`. Never feed a controller snapshot, signing journal, wallet or admission request.
- The installed stream2 reader validates the pre-block authority, rounds, signatures, witness chain, native execution and every settlement. A roster change takes effect for subsequent blocks. Diagnostics never choose the voting set. Unknown rules fail in native verification.
- Write one linked chunk and the three public proof objects after verification. The first block also writes the profile and original first manifest. Commit the durable head last. Only the local verified event goes to Beacon's export index. Never expose the staging directory. After a failed append terminate, verify the durable head, recover under exclusive lock and resume from the first missing row. A retained legacy receipt link can be reconstructed on demand.
- Scope is historical validity at issuance. No current balance or payment availability is inferred. The proof quota covers public object bytes. Reserve separate OS and network limits. Startup still replays the retained prefix. An uninterrupted process executes one new block per row.

Le lecteur vérifie le registre en vigueur **avant** chaque bloc, les tours, les signatures, les attestations, l’exécution et les règlements. Chaque changement du registre s’applique aux blocs suivants. Le processus écrit le nouveau sommet en dernier. En cas d’arrêt, vérifier le dernier sommet durable avec une référence externe puis reprendre au premier bloc manquant. Ne jamais exposer le répertoire de travail. Un reçu historique ne donne aucun solde actuel.

## Private local interface

Run only in an independently checked source tree with [mirror2 prerequisites](../archive_trial/README.md). Use a fresh private absolute STORE directory with mode 0700, a profile, independently authenticated PINS and a private pipe of **public, completed** rows. Use a separate host quota. On restart add `--floor "$TARGET" "$TARGET_SHA256"`. No read from a network address. The output is for private review only.

~~~sh
python -I -B forward.py "$APP" "$STORE" "$PINS" "$PROFILE" "$PINS_SHA256" --quota "$BYTES" < "$PUBLIC_ROWS"
~~~

## Reproduction

From this directory use the registry19 archive under `../../../../inherit/evidence`, the installed mirror2 app, the original mirror2 ZIP and the private closed h516 proof-only ZIP. Keep all inputs immutable. PROOFS is a fresh disposable directory. Never send that ZIP to a witness.

~~~sh
set -eu
umask 077
python -I -B ../../mesh/passage/mirror/prepare_fixture.py "$H516_ZIP" "$PROOFS"
python -I -B ../archive_trial/check_release.py "$ZIP" "$PROOFS"
node ../archive_trial/check_routes.mjs
python -I -B check.py "$APP" "$REGISTRY" --long "$PROOFS"
python -I -B check_pipe.py "$APP" "$REGISTRY"
~~~

The archive tests use no network, credentials, signing journals or new validators. The signature test signs the string `not a release` with an ephemeral test key. The installation test uses disposable copies. Only the separate setup command verifies an actual distribution signature.

## Alternate signing sets in the downloaded CI histories

The [native qualification run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49924625703) on `67aa7cbc560296a2cec2f493cd76817d92bcaa7d` also produced two **separate** public artifacts. Download [four validators](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49924625703/artifacts/17059310364) and [seven validators](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49924625703/artifacts/17058062886) while retained. Set FOUR and SEVEN to the original ZIPs. Their SHA-256 digests and IDs are pinned in the checker. It verifies all 39 listed entries per download, source, genesis consents, the sustained v2 seals, unchanged roster, archive, balances, fees and nonces. No signer is started.

~~~sh
python -I -B check_native.py "$APP" "$FOUR" "$SEVEN"
~~~

| Native TEST history | Height 1 voters | Heights 2 through 14 | Replacement proposer heights |
| --- | --- | --- | --- |
| 3 of 4 | 1, 2, 3 | 1, 3, 4 | 2, 6, 10, 14 |
| 5 of 7 | 1, 2, 3, 4, 5 | 1, 3, 4, 5, 6 | 2, 9 |

The installed reader verifies these native certificates. It refuses missing timeout evidence and insufficient precommit or application votes. The CI processes shared a host. No browser witness packets or complete settlement proofs are present. The publisher refuses the bare seal. These certificates cannot be transplanted into the 516-block archive or the live system.

Les deux historiques de qualification distincts confirment chacun deux ensembles de votes valides sous un même registre. Les processus partageaient un hôte. L’absence de justificatifs de règlement et d’attestations du navigateur empêche la publication de ces seuls certificats. Aucun siège communautaire attribué.

## What remains open

The archived 516 blocks had four different proposers, each proposing 129 blocks at round zero. All 516 prevote, precommit and application certificates used A/B/C. The separate 19-block registry changed the active roster twice. It contains A/B/C and A/B/E certificates under different rosters. Neither history demonstrates alternative quorums for one unchanged roster. Four hosts with one equal seat each can lose one and retain three votes only if the applicable rules, proposal and timeout path, continuous custody and witness services permit progress. The old controller still expects three named journals. Its signer lifecycle is untouched.

[Operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7788740760) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

| Dependency | Current evidence | Outstanding physical check |
| --- | --- | --- |
| Voting and proposing | Historical voter sets only | Authority-approved roster and journal ownership, alternate valid sets, proposer absence and timeout, witness renewal |
| Admission | Two fronts with a shared allocator | Preserve one consistent queue and deduplication state through loss of its host. Reconcile certified grants, fees, nonces and retries |
| Proofs | Verified native history and signer-free retention | Two independently operated complete copies. Reboot with original source off. Check primary disk, backups, quotas and repairs |
| Entry and routing | Pinned code and discovery rules | Identify DNS, certificate renewal, bootstrap origins, relay and direct transport dependencies. Prove browser and native access |
| Shared services | No accepted placements | For each path record every host, operator, storage, power and network dependency privately. Physically remove each host in turn, including B. Restore wallet, verify old CID and finalize a new payment on the same history. Repeat next day |

**Aucune qualification publique.** Les deux historiques sont clos et distincts. Sur 516 blocs, les quatre proposeurs ont présenté 129 blocs chacun. Les votes sont toujours ceux de A/B/C. Sur 19 blocs, A/B/E intervient après une modification autorisée du registre. La survie à la perte de chaque hôte, le changement de proposeur, le service d’admission partagé, les accès indépendants et le paiement du lendemain restent à vérifier en exploitation.
