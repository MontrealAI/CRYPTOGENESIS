# LIGHT TEST · Match journals before unlock

[Review workflow](../../../.github/workflows/light-grant-match.yml)

The builder reads the pinned, inactive 37-file candidate. It changes only the copy of community_window.py. The original H5 policy, grant gate and replay checks run before the added comparison. One frozen history supplies both native replay and the exact comparison. The normal callback resumes afterwards.

The comparison opens both databases in read-only mode under the caller's existing exclusive owner lock. It binds every post-floor grant to the certified request, account, sponsor claim, nonce, transaction ID, intent and signed bytes. It checks journaled payments as well. A discrepancy aborts before claiming another window or unlocking. An empty match says nothing about browser delivery. Never infer retry authority from a match or an absence.

Qualification uses independent disposable histories and the pinned admission journal. Test-only code reproduces the reservation and claim file writes for a synthetic scope. No production identity, window or vault is used. Only the coordinator holds disposable sponsor credentials. Subprocesses using a shared local journal compete for the same intent. Forced process exits model interruption at specific boundaries. This does not qualify power loss, two separate copies of a disk, independent cloud custody or live restoration. No claims, databases, signed transactions or keys are uploaded.

## Français · Rapprochement avant déverrouillage

La compilation produit une copie inactive. Elle conserve les contrôles existants. Un seul historique certifié sert à comparer les réservations, les demandes, les identifiants, les montants, les preuves, les écritures et les paiements. Les bases sont lues sous le verrou du propriétaire, sans écriture par ce contrôle. Toute divergence suspend la reprise avant le déverrouillage.

Les processus d’essai partagent un journal local. Les demandes et les identités sont jetables. L’essai ne prouve ni la reprise après perte du disque ni la garde indépendante. Un journal vide ne permet pas de conclure que le navigateur n’a rien transmis. Aucune nouvelle demande n’est autorisée par ce contrôle.

The builder must reproduce inactive inventory digest `9530e75441e0cbb6e02428244c9033fe718458cd8e6efd8bf2b7c2c6cd4e66d3`. Eight identical requests compete for the first fixture grant. After a payment, eight distinct wallets compete for the next nonce. The trial checks that replay recognizes the winning transaction only, that the earlier receipts survive, and that swapping two valid accounts, request hashes or transaction IDs across the grants causes a hold.

Huit processus présentent la même demande. Après un paiement, huit portefeuilles distincts se disputent le numéro suivant. Un seul doit recevoir le versement. Le contrôle doit détecter un échange de deux comptes, empreintes de demande ou identifiants pourtant valides.
