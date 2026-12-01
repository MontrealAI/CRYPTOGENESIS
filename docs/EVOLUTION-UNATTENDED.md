# Unattended finality observation

A read-only operator can follow the valueless native chain, stop, and resume from verified history. It needs public ledger inputs, an enrolled TLS observer leaf and the pinned reserve-verifier build inputs. The service has no validator, wallet, governance or checkpoint signing keys. Its TLS authentication uses the classical deployment CA.

## Run an observer

1. Obtain the exact release and build inputs using the [reserve-verifier instructions](EMERGENCE-RESERVE.md). Independently confirm the chain ID, topology digest and trusted history checkpoint. The external checkpoint device or custodian must retain that floor independently of the observer's local disk.
2. Put the public genesis, possession proofs, pinned topology, CA and enrolled observer leaf under `/etc/cryptogenesis-observer`. Provision the observer's own TLS key as mode 0600, owned by the dedicated `cryptogenesis-observer` user. Keep the two pinned source archives in `/var/lib/cryptogenesis-native-inputs`. Install the verified source under `/opt/cryptogenesis-native`. Use the same Linux sandbox, OpenSSL, compiler and CMake prerequisites as the public reserve verifier.
3. Set `CHAIN_ID`, `TOPOLOGY_SHA256`, `CHECKPOINT_HEIGHT` and `CHECKPOINT_TIP` in `/etc/cryptogenesis-observer/observer.conf`. An empty journal begins at height zero and the independently trusted genesis tip. When restoring a known chain, use the last independently retained floor. To commission an empty observer from a public release, add `--bootstrap PUBLIC_DIRECTORY` with an independently trusted positive checkpoint. For disaster recovery, supply the complete observer export. If the export records a quarantine, bootstrap verifies the prefix through its last uncontested parent, checks the external floor and verifies every conflicting successor before committing the entire transaction. A floor at genesis is sufficient when the observer export contains a completed receipt. An incomplete conflict set or a backup below the external floor stops restoration. A failed bootstrap leaves the empty journal usable for a corrected retry. On a journal that already holds proofs, startup replays the journal and checks the supplied external floor.
4. Install [the service](../deploy/cryptogenesis-finality-observer.service) as `/etc/systemd/system/cryptogenesis-finality-observer.service` on the authorized observer host. Run `systemctl daemon-reload` and `systemctl enable --now cryptogenesis-finality-observer.service`. Inspect the observations with `journalctl -fu cryptogenesis-finality-observer`. Use a workstation path to CMake with the CLI option `--cmake-root` if needed.

Each poll compares all configured peers at the next height. The observer verifies the native block and round certificate using the certified parent and separately built public-only reserve binaries. It atomically saves the proof for each distinct valid tip and derives its cursor from these proofs. One correctly certified successor advances the observer. Silence and rejected proofs leave it at the parent. Two distinct certified successors observed in the same poll produce durable quarantine and exit status 2. Notify the independent operators, preserve the journal and export the evidence. The service suppresses automatic restart on quarantine.

Monitoring detects conflicting proofs delivered during the same successor poll. It cannot detect a withheld certificate, an alternative delivered only after the cursor has passed that height, or complete restoration of local state to a point above the last independent floor. Configure log retention, independent disk-capacity alerts, checkpoint distribution and periodic restore tests before unattended field use. Startup replays the complete retained journal.

## Export and verify

Stop the service before export. The observer exclusively locks its journal. Use the exact observer binary and trusted inputs to export a new public directory. The multi-file export is complete when `observer-receipt.json` exists. A quarantined export includes the conflicting signed proofs alongside the verified prefix. Keep an independently authenticated copy of the export receipt with the backup. A height and tip alone identify the uncontested prefix and cannot reveal that a later fork was recorded. The existing ledger archive format admits at most 10,000 blocks and 64 MiB per export.

```sh
python -m qualification.finality_observer --export runs/observer-public \
  --journal "$JOURNAL" --genesis "$GENESIS" --genesis-possession "$POSSESSION" \
  --chain-id "$CHAIN_ID" --checkpoint-height "$CHECKPOINT_HEIGHT" --checkpoint-tip "$CHECKPOINT_TIP" \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" --cmake-root "$CMAKE_ROOT"
```

## Reproduce the unattended payment trial

The workload generates fresh valueless keys, starts ordinary native operator processes using the normal mTLS listener and private intake, submits owner-authorized payments, and checks each certificate with the persistent public observer. At one quarter of the workload it terminates the scheduled proposer. The remaining quorum must certify in a later round. The returned proposer must read the missed certificate from peers. At halfway the trial takes every other seat offline, submits one authorized payment to the last operator, then kills that final operator after its durable intake receipt. It restarts the whole cohort on the same endpoints and independently checks that the payment finalizes exactly once. The observer reopens and requires its previously observed floor. The rehearsal uses a separate role directory per validator on one host and a single disposable TLS CA.

```sh
python -m qualification.unattended_campaign --validators 4 --heights 64 --output runs/continuous-four \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" --cmake-root "$CMAKE_ROOT"

python -m qualification.unattended_campaign --verify runs/continuous-four \
  --chain-id "$CHAIN_ID" --tip "$TERMINAL_TIP" --sqisign-archive "$SQISIGN_ARCHIVE" \
  --faest-archive "$FAEST_ARCHIVE" --cmake-root "$CMAKE_ROOT"
```

Add `--external-observer` to also run the actual observer command in a separate process. It follows peers without receiving workload notifications. The trial kills this observer after its last pre-outage record becomes durable, restarts it with an explicit height and tip, waits for terminal catch-up, then calls the offline export command and checks its receipt. The resulting `observer-export` directory can be replayed separately.

The seven-validator trial uses `--validators 7 --heights 48`. Each output contains genesis possession proofs, one signed public seal per height, the ledger archive, and observations of the controlled disruptions. Obtain the genesis and terminal pins from another trusted channel. Replay verifies the certificates, authorized payments and terminal ownership. Process disruptions, observations and durations are measurements by the rehearsal controller. Physical machine loss, independent historical custody, multi-provider operation and permanent deployment require separately administered infrastructure.

## Exploitation en français

Un observateur autorisé peut suivre la chaîne sans valeur, conserver les certificats vérifiés et reprendre après un arrêt. Son seul secret est sa clé TLS d’observateur. La chaîne de confiance du registre repose sur la genèse approuvée, la vérification des certificats et le point de contrôle conservé séparément.

1. Installez le code de la révision approuvée et les sources épinglées de SQIsign et FAEST. Confirmez indépendamment la genèse, la topologie et le point de contrôle. Placez les fichiers publics et le certificat TLS dans `/etc/cryptogenesis-observer`. La clé TLS doit appartenir au compte `cryptogenesis-observer` et avoir le mode 0600.
2. Configurez les quatre variables indiquées ci-dessus. Au premier démarrage, utilisez la hauteur zéro et l’empreinte approuvée de la genèse. Pour une restauration, utilisez le dernier point de contrôle indépendant. Le journal restauré doit permettre de le vérifier. Pour initialiser un journal vide à partir d’une archive publique, ajoutez `--bootstrap RÉPERTOIRE_PUBLIC` avec la hauteur et l’empreinte obtenues indépendamment. Si l’export complet signale une quarantaine, la restauration vérifie chaque certificat divergent au dernier parent commun, puis enregistre le préfixe et les preuves en une transaction. Conservez une copie du reçu d’export authentifiée séparément. Le point de contrôle seul identifie le préfixe commun.
3. Installez l’unité systemd fournie. Consultez les observations avec `journalctl -fu cryptogenesis-finality-observer`. Une absence de réponse ne fait pas avancer la chaîne. Si deux blocs distincts et valablement certifiés sont observés au même tour de sondage, le service conserve les deux preuves, reste au parent et s’arrête avec le code 2. Préservez le journal et prévenez les opérateurs.
4. Arrêtez le service pour exécuter l’export hors ligne ci-dessus. Le fichier `observer-receipt.json` indique que l’export a abouti. Utilisez ensuite les empreintes indépendantes et la commande de rejeu pour vérifier les paiements. Surveillez l’espace disque et conservez séparément vos points de contrôle. Le service ne peut détecter un certificat divergent qui lui est caché.

La démonstration exécute des paiements autorisés sur quatre ou sept processus locaux. Elle interrompt le proposeur, puis tout le groupe après la réception durable d’un paiement. À la reprise, le paiement doit être finalisé une seule fois et chaque nœud doit retrouver le même solde. Ces essais mesurent une interruption de processus sur un seul hôte. L’exploitation permanente auprès de fournisseurs indépendants reste à qualifier.
