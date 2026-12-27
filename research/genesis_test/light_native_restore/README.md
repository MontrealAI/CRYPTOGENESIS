# LIGHT TEST · Encrypted recovery of native history

[Hosted trial](../../../.github/workflows/light-native-restore.yml) · [Source](restore.py)

The hosted Linux job authenticates the historical TEST archives and reconstructs the inactive 37-file build from #378. It accepts no external identity or operating history. An isolated child creates a temporary chain, a 25 TEST registration and a 7 TEST transfer. Four ephemeral wrapping keys separate three witness backups from the two databases, the claim and the public history. No sponsor key is backed up.

The producer exits before its temporary source is removed. The observer restores the records and checks exact transactions, balances and commitments. Replacement workers independently verify the history and the journals before signing a fixed renewal. A separate surviving lock directory records the active generation, pinned context and single-use claims. Each worker receives only one wrapping key. The job exports no backup, wallet or credentials.

This is a single Linux trust domain. The supervisor holds all four temporary wrapping keys. The common guard is trusted and must survive. The trial covers process loss, local contention and one renewal inside a valid witness interval. It grants no authority for expired checkpoint recovery, independent custody, whole-host loss, cloud migration, real sponsor use or the original Community request.

## Français · Reprise chiffrée

La procédure reconstruit la version inactive et crée une chaîne temporaire. Le premier processus s’arrête et ses fichiers sources sont supprimés. Un lecteur restaure les deux bases, la preuve de réservation et l’historique. Chaque processus témoin reçoit une seule clé de déchiffrement et contrôle les opérations avant le renouvellement. Aucune clé du commanditaire n’est sauvegardée.

Les processus partagent une machine et un registre de contrôle. Le superviseur détient les clés temporaires. L’essai ne valide ni la perte de la machine entière ni une garde indépendante. Il ne renouvelle aucune attestation expirée et ne règle pas la demande publique initiale.

## Interrupted publication · Publication interrompue

[Procedure](../../../.github/workflows/light-restore-publication.yml) · [Fault injector](interruption.py)

The disposable Linux restoration stages the two journals and the sponsor
claim in a private directory. It checks authenticated inputs, compares each
retained partial file with the corresponding prefix, repeats native replay
and checks the complete directory before one same-filesystem rename.
A retry can read an identical completed result after lost acknowledgement.
A different file, stale generation, ambiguous directory, changed backup,
deadline or STOP prevents further recovery. The stable guard serializes
cooperating workers. The parent directory is synchronized on publication
and on readback. The tests kill actual writers during a file, after one
record and immediately after rename. These are local process failures.
Root compromise, complete disk rollback, power loss and independent custody
remain outside this evidence. Use only fresh temporary fixtures.

La restauration d’essai utilise un répertoire privé pour les deux journaux
et la réservation du commanditaire. Tout fichier partiel doit correspondre
exactement au début de la sauvegarde authentifiée. La relecture native et
le contrôle de l’inventaire précèdent le renommage sur le même système de
fichiers. Si l’accusé de réception se perd, la lecture du résultat identique
reste possible avant le changement de génération. Les essais interrompent
l’écriture, puis lancent trois lecteurs concurrents. Le verrou et la génération
doivent survivre. Ces essais locaux ne prouvent ni la garde indépendante,
ni la résistance à une panne de courant ou à un retour intégral du disque
à un état antérieur.


A held guard now permits waiting readers to observe STOP and the original
deadline. A frozen holder never authorizes takeover. The original source must
already be absent, and a shared witness backup is refused before any claim.

Les lecteurs en attente du verrou vérifient l’arrêt et l’échéance initiale.
Un processus bloqué ne justifie aucune prise de contrôle. La source initiale
doit déjà être absente. Un fichier de sauvegarde de témoin lié à un second
nom est refusé avant toute réservation.
