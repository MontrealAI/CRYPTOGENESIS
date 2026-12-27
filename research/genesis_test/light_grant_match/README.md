# LIGHT TEST · Match journals before unlock

[Review workflow](../../../.github/workflows/light-grant-match.yml)

The builder reads the pinned, inactive 37-file candidate. It changes only the copy of community_window.py. The original H5 policy, grant gate and replay checks run before the added comparison. One frozen history supplies both native replay and the exact comparison. The normal callback resumes afterwards.

The comparison opens both databases in read-only mode under the caller's existing exclusive owner lock. It binds every post-floor grant to the certified request, account, sponsor claim, nonce, transaction ID, intent and signed bytes. It checks journaled payments as well. A discrepancy aborts before claiming another window or unlocking. An empty match says nothing about browser delivery. Never infer retry authority from a match or an absence.

Qualification uses independent disposable histories and the pinned admission journal. Test-only code reproduces the reservation and claim file writes for a synthetic scope. No production identity, window or vault is used. Only the coordinator holds disposable sponsor credentials. Subprocesses using a shared local journal compete for the same intent. Forced process exits model interruption at specific boundaries. This does not qualify power loss, two separate copies of a disk, independent cloud custody or live restoration. No claims, databases, signed transactions or keys are uploaded.

## Français · Rapprochement avant déverrouillage

La compilation produit une copie inactive. Elle conserve les contrôles existants. Un seul historique certifié sert à comparer les réservations, les demandes, les identifiants, les montants, les preuves, les écritures et les paiements. Les bases sont lues sous le verrou du propriétaire, sans écriture par ce contrôle. Toute divergence suspend la reprise avant le déverrouillage.

Les processus d’essai partagent un journal local. Les demandes et les identités sont jetables. L’essai ne prouve ni la reprise après perte du disque ni la garde indépendante. Un journal vide ne permet pas de conclure que le navigateur n’a rien transmis. Aucune nouvelle demande n’est autorisée par ce contrôle.

The builder must reproduce inactive inventory digest `5692cf2258d175649b248610e083e076b4ce279de32cbb5171a3a36860711607`. Eight identical requests compete for the first fixture grant. After a payment, eight distinct wallets compete for the next nonce. The trial checks that replay recognizes the winning transaction only, that the earlier receipts survive, and that swapping two valid accounts, request hashes or transaction IDs across the grants causes a hold.

Huit processus présentent la même demande. Après un paiement, huit portefeuilles distincts se disputent le numéro suivant. Un seul doit recevoir le versement. Le contrôle doit détecter un échange de deux comptes, empreintes de demande ou identifiants pourtant valides.


## Require quiescent stores before opening SQLite / Vérifier les bases au repos

Run `python -ISB test_readback.py` using only the synthetic fixtures. Under the existing exclusive lock, the inactive candidate inspects both database headers and checks for retained journal files before admission and again during comparison. Even a read-only SQLite connection can create side files in WAL mode. Missing databases after a claim, a WAL-mode header or any retained -journal, -wal or -shm file require a hold. Preserve all files for separate fenced recovery. Never remove, checkpoint or repair the originals using this test. No live input, mutation of a running service, unlock, retry or schedule change.

Sous le verrou exclusif existant, la copie inactive contrôle les deux en-têtes avant toute ouverture SQLite et lors du rapprochement. Le mode WAL peut créer des fichiers même en lecture seule. Toute base absente après une réservation, tout mode WAL ou tout journal résiduel impose un arrêt. Conservez les originaux intacts pour une reprise isolée. Aucun déverrouillage, nouvel envoi ni changement de calendrier.
