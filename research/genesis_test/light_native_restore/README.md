# LIGHT TEST · Encrypted recovery of native history

[Hosted trial](../../../.github/workflows/light-native-restore.yml) · [Source](restore.py)

The hosted Linux job authenticates the historical TEST archives and reconstructs the inactive 37-file build from #378. It accepts no external identity or operating history. An isolated child creates a temporary chain, a 25 TEST registration and a 7 TEST transfer. Four ephemeral wrapping keys separate three witness backups from the two databases, the claim and the public history. No sponsor key is backed up.

The producer exits before its temporary source is removed. The observer restores the records and checks exact transactions, balances and commitments. Replacement workers independently verify the history and the journals before signing a fixed renewal. A separate surviving lock directory records the active generation, pinned context and single-use claims. Each worker receives only one wrapping key. The job exports no backup, wallet or credentials.

This is a single Linux trust domain. The supervisor holds all four temporary wrapping keys. The common guard is trusted and must survive. The trial covers process loss, local contention and one renewal inside a valid witness interval. It grants no authority for expired checkpoint recovery, independent custody, whole-host loss, cloud migration, real sponsor use or the original Community request.

## Français · Reprise chiffrée

La procédure reconstruit la version inactive et crée une chaîne temporaire. Le premier processus s’arrête et ses fichiers sources sont supprimés. Un lecteur restaure les deux bases, la preuve de réservation et l’historique. Chaque processus témoin reçoit une seule clé de déchiffrement et contrôle les opérations avant le renouvellement. Aucune clé du commanditaire n’est sauvegardée.

Les processus partagent une machine et un registre de contrôle. Le superviseur détient les clés temporaires. L’essai ne valide ni la perte de la machine entière ni une garde indépendante. Il ne renouvelle aucune attestation expirée et ne règle pas la demande publique initiale.
