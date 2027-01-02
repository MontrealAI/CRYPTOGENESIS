# Local NODE and WALLET rehearsal · Essai local du nœud et du portefeuille

**Local process trial passed. Full qualification is on hold.** Isolated TEST, without value, under a single supervising account. No external account, network listener, cloud participation, protected keys or expenditure. This trial does not change either monetary origin.

**Essai local réussi. Qualification complète en suspens.** Un seul compte supervise les processus. L’essai se limite à des unités TEST sans valeur. Aucun accès au nuage, à des clés réelles ou à des comptes externes. Aucune dépense ni modification d’une origine existante.

## Reproduce / Reproduire

Run from the successor root under Linux x86-64, CPython 3.12, OpenSSL 3.5 and libsodium, with SQLite and anonymous sealed memory files available. Keep the original directory layout. Use a new extraction. These programs need neither network services nor externally supplied keys.

```sh
python3 -IB field/verify.py --fresh
```

With the retained archive, omit `--fresh` for readback alone. The source-only review edition generates both specimens if the retained directory is absent. Signatures, opening identifiers, roots and tips must change on fresh generation. The numerical results and refusal messages must match [results.json](results.json). Read [SOURCE.sha256](SOURCE.sha256) against the outer manifest first. The retained archives, if supplied, have their own fingerprints. These fingerprints alone are insufficient as independent trust anchors.

À la racine du projet, utiliser la commande ci-dessus avec Linux x86-64, CPython 3.12, OpenSSL 3.5, libsodium, SQLite et des fichiers de mémoire anonyme scellés. Omettre `--fresh` pour relire uniquement les pièces conservées. En leur absence, le programme produit les deux historiques localement. Lors d’une nouvelle exécution, les identités, les signatures et les empreintes changent. Les soldes et les motifs de refus doivent rester les mêmes.

## Scope of execution / Portée de l’essai

The previous proposed first origin under base/protocol is the four-block control labelled historical-study. The frozen R3.18 billion-unit opening remains a separate historical comparator. The new successor uses native/ and the ten-block path below. They have different identities and origins. The first four blocks have the same numerical effects on both. There is no migration between these histories.

Le témoin de quatre blocs, nommé historical-study, reprend la première proposition de base/protocol. Il se distingue de l’ouverture intégrale d’un milliard d’unités prévue dans la R3.18. Le nouveau parcours compte dix blocs. Les quatre premiers reproduisent les mêmes effets quantitatifs avec des identités distinctes. Aucune migration entre les deux historiques.

| H | Event / Événement | Cumulative new atoms / Création cumulée | In escrow / Sous séquestre |
|---|---|---:|---:|
| 0 | Personal opening · Attribution personnelle de 52 200 000 TEST | 0 | 0 |
| 1 | Reserve for security · Réserver pour la sécurité | 0 | 0 |
| 2 | Performance accepted, validator dies after commit · Prestation acceptée, arrêt après inscription | 0 | 0 |
| 3 | Direct security settlement · Règlement direct de sécurité | 4,000 | 0 |
| 4 | Supplier pays Buyer 2,300 atoms · Virement de 2 300 unités atomiques | 4,000 | 0 |
| 5 | Matched-risk order, Buyer deposits 1,000 · Commande à risque commun, dépôt de 1 000 | 4,000 | 1,000 |
| 6 | Proof accepted · Preuve acceptée | 4,000 | 1,000 |
| 7 | Supplier receives 1,000,000 new and 1,000 existing atoms · Paiement de 1 000 000 d’unités nouvelles et remise des 1 000 existantes | 1,004,000 | 0 |
| 8 | Supplier pays Saver 179 after voter restart · Versement de 179 à l’épargnant après redémarrage | 1,004,000 | 0 |
| 9 | Buyer pays Saver 300 · Versement de 300 à l’épargnant | 1,004,000 | 0 |
| 10 | Buyer returns 100 to Supplier · Remboursement de 100 au fournisseur | 1,004,000 | 0 |

Every transfer moves one existing fee atom to Carrier. Final balances in atoms are Owner 52,200,000,000,000,000, Supplier 1,002,619, Buyer 898, Saver 479, Carrier 4. No reservation or escrow remains. The external resources supporting the second order are simulated utility points. They are never denominated or posted as TEST.

Chaque virement transfère une unité atomique existante à Carrier. L’attribution personnelle reste intacte. En plus de celle-ci, les soldes finaux sont de 1 002 619 unités atomiques pour Supplier, 898 pour Buyer, 479 pour Saver et 4 pour Carrier. Tous les engagements et séquestres ont été réglés. La couverture externe de la seconde commande est simulée. Aucun de ses points n’est compté en TEST.

## How the result is established

- [runtime.py](runtime.py) uses the actual pinned native node.Store, wallet signing and validation, SQLite WAL with synchronous FULL, and archive verification. The adapter stores the paired validator and witness certificates in one flat frame. It restores the nested forms on ledger commit. A discarded fork checks the validator certificate before witness endorsement. A separate lock table persists the endorsement. Final application still requires both quorums.
- [experiment.py](experiment.py) starts 28 separate identity processes per origin. The conductor sends local messages over anonymous pipes. Sixteen participating identities keep separately locked SQLite stores. Four validators and three witnesses are enrolled. Before H8 the selected quorums are V1–V3 and W1–W2. V1 and W1 stop signing at H7. After every worker closes, the continuing workers reopen their stores and verify their histories. V2–V4 and W2–W3 certify the remainder. A separate observer restores the terminal archive and cannot vote.
- The validator exits after durable commit at H2. Reopening its store and re-presenting the frame gives an existing receipt. At H8 another validator exits immediately after persisting its vote. Reopening reproduces the same vote and refuses a second valid proposal at that height. The ordinary transfer in that competing proposal completes at H9 under the new head. The witness lock also survives restart.
- The Supplier wallet persists a signed intent before H4. The wallet process stops before finalization. Reading a shorter archive does not falsely confirm payment. An archived receipt at H4 is recovered by matching the exact signed instruction after the wallet’s pinned H3. The same receipt remains discoverable at H7 and H10. The wallet refuses to sign the same intent again. The ledger independently rejects replay of the already used nonce.
- [readback.py](readback.py) verifies both native archives and checks four cross-origin refusals. [detached.py](detached.py) separately reconstructs all 16 roots and verifies 348 signature components without importing the ledger, node, wallet or generation harness. It checks the exact trace and its known prices. It shares the underlying signature provider. Independent economic analysis belongs to the native and economics studies.
- The first local attempt stopped before opening because this Python build omitted symbolic constants for Linux file seals. The adapter uses the documented Linux values and verifies the write seal before use. The separate arithmetic reader initially expected the H9 transfer to be signed immediately before execution. It was actually signed together with the H8 transfer, at H7. Both authorized payments have the same expiry. The reader checks that specific order.

## Comment vérifier les constats

- Le programme utilise les fonctions natives de stockage, de vote, de signature et de vérification des archives. L’adaptateur conserve ensemble le certificat des validateurs et celui des témoins. Les deux quorums restent nécessaires. Chaque identité dispose d’un processus distinct. Seize magasins SQLite séparés sont actifs par origine.
- Après l’arrêt survenu à H2, le reçu existe déjà. À H8, un autre validateur s’arrête après l’inscription durable de son vote. Il retrouve son vote et refuse une proposition différente pour la même hauteur. Le transfert concurrent, déjà signé à H7, aboutit à H9. Après le retrait de V1 et W1, les validateurs V2 à V4 et les témoins W2 et W3 certifient la suite.
- Le portefeuille du fournisseur perd la réponse à H4. L’archive arrêtée à H3 ne confirme aucun paiement. Le reçu exact est retrouvé à H4, puis à H7 et H10. Le portefeuille refuse une seconde signature de la même intention. Le registre refuse de son côté la répétition du paiement.
- Une seconde lecture reconstitue 16 racines et valide 348 composantes de signature. Elle partage le fournisseur cryptographique et porte uniquement sur ces deux parcours. Le premier essai a échoué avant l’ouverture, faute de constantes Python pour les scellés Linux. L’adaptateur emploie les valeurs Linux vérifiées. La relecture tient aussi compte de l’autorisation simultanée à H7 des paiements réalisés à H8 et H9.

## Decisions that remain open / Décisions en suspens

| Criterion | Evidence gained | Evidence still required |
|---|---|---|
| C10 | Real native local processes, two origins, durable votes and wallet readback | Complete selected NODE and WALLET binaries, independently controlled hosts, real transport and release parity |
| G01 | Reproducible coupling of the test ledger to the pinned native Store and wallet components | Audited release builds, full candidate coverage and independent acceptance |
| G06 | Restart, protected STOP, certificate threshold continuity and read-only observer recovery | Independent key holders, genuine host loss, exclusive signing after replacement, witness renewal, funded exit and initial checkpoint custody |
| G07 | Same-origin repeat visit after every active worker exits | Real public participants, day-separated return, accessible devices, live appeal path and authorized resolution of historical LIGHT |

The supervisor retains the anonymous wallet descriptors during restarts. No production key or temporary private material is in the retained archives. Every process shares one host and controlling account. The restart simulates a later visit without waiting a day and provides no trusted elapsed-time evidence. Worker messages use local pipes. No network, adversarial consensus, multi-host outage, production release or commercial service was tested. The new STOP protects this harness’s signing calls. Any real restart requires its own authority. The historical LIGHT payment was untouched.

L’administrateur conserve les descripteurs anonymes des portefeuilles durant la reprise. Tous les processus relèvent du même compte sur un seul hôte. La nouvelle visite simulée ne prouve aucun délai réel. Aucun essai en réseau ni lancement. Il reste à vérifier la version complète du nœud et du portefeuille sur des hôtes indépendants, la relève après perte d’un hôte, l’exclusivité de la signature, le renouvellement des témoins, le financement de la sortie et le retour effectif le lendemain. Le paiement historique LIGHT demeure intact et en suspens.
