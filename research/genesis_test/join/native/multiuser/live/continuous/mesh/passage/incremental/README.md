# Incremental TEST publication and backup
# Publication et sauvegarde incrémentielles du réseau TEST

**HOLD · Private engineering only / Travaux privés.** [Current distribution scope](../../../commission/distribution/LINKED.md) · [Measurement scope](SCOPE.md) · [Operating record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7783579818) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

The [linked1 inventory](../../../commission/distribution/assembly.json) remains fixed. The published Debian package uses the original exchange. The optional source change and portable backup utility below are outside its signature scope. They open no public service and do not commission or move signers.

L’inventaire linked1 demeure inchangé. L’archive Debian publiée utilise encore la version d’origine. Ces améliorations facultatives exigent leur propre examen avant installation. Elles ne modifient ni la garde des clés ni les conditions de lancement des paiements.

## Publisher / Publication

The private service defaults to the earlier behaviour. In the proposed opt-in mode, --incremental-exchange is allowed only with resume and an established exchange. The controller still checks native execution, settlements, original identity, three seats and uniqueness. It compares the prior in-process prefix, including receipts and checkpoints, before reusing its proven manifest. It creates only the new seal, checkpoint, receipt and legacy manifest. The publisher verifies the previous and new roots, persists those four public objects and atomically replaces the closed certified feed before acknowledging verification. A new live witness is required to admit further writes.

During active operation with this option the private reader.json is the **boot snapshot**. Read the closed certified boundary and public CID files through the [bounded adapter](../bounded/README.md) and authenticate them in a native client. Do not infer a current balance, a clean handoff or permission to sign from a snapshot, a backup or the public projection. The complete private reader is still rebuilt at startup and clean shutdown. An unclean signer stop still requires custody reconciliation. The original feed grows, full native replay and the browser controller transfer remain, and a fresh release and installation test would be needed to select this optimisation.

La nouvelle option reste désactivée. Le service conserve la vérification native complète. Chaque opération ajoute uniquement quatre objets publics et met à jour le registre certifié avant l’accusé de réception. En activité, reader.json représente le dernier démarrage. Utiliser les preuves publiques et le vérificateur natif pour les opérations ultérieures. La reprise après arrêt anormal des signataires demeure soumise au rapprochement de la garde.

## Backup / Sauvegarde

Use the public proof directory of an independently verified, signer-free Beacon follower. Never supply a wallet, operator state or validator directory. Authenticate the exact target and its digest independently. Use absolute paths and two separate, dedicated directories of mode 0700. The script performs no upload, deletion of prior objects or provider login. Each ZIP references its predecessor by SHA-256 and carries a maximum of 32 new heights. Short final segments can be sealed at any checkpoint. This is a transfer unit and has no effect on chain length. A CID is verified for each restored raw object. Only the original native reader can establish settlement.

Le lecteur Beacon vérifié fournit les objets publics. Authentifier séparément la cible, le logiciel et le dernier condensat de sauvegarde. Utiliser des chemins absolus, des répertoires privés distincts et des plafonds de capacité explicites. Les archives sont chaînées et contiennent au plus 32 nouvelles hauteurs chacune. Aucun transfert réseau. Le lecteur natif doit vérifier le résultat.

~~~sh
set -eu
umask 077
mkdir -m 700 "$PACKS"
python -I -B segments.py pack "$PUBLIC" "$PACKS" "$TARGET" "$TARGET_SHA256" \
  --files "$FILE_ALLOWANCE" --bytes "$BYTE_ALLOWANCE"
~~~

Record the returned head digest privately, outside the backup provider. For an extension repeat pack with the next verified target and --head "$PREVIOUS_HEAD" in the same directory. Completed segments are unchanged. These caps bound local completed files only. Budget separately for temporary work, other account usage, network, restores and provider charges. Require a confirmed hard C$0 limit before any external transfer. Keep the separately authenticated native pins, latest certified target and a verified map from segment digests to provider retrieval references outside that provider. Do not place private materials on public IPFS.

Conserver le condensat de tête, la correspondance des références de récupération et les références natives hors du fournisseur. Pour prolonger la sauvegarde, ajouter --head avec le dernier condensat accepté. Les plafonds locaux ne limitent pas la facturation distante. Aucune mise en ligne sans accord et plafond C$0 confirmé.

~~~sh
mkdir -m 700 "$RESTORED"
python -I -B segments.py restore "$PACKS" "$RESTORED" "$TARGET" "$TARGET_SHA256" \
  --head "$BACKUP_SHA256"
~~~

Repeat restore after interruption into the same private output. Only matching public files are reused. A missing or corrupt segment stops recovery. This never creates a verified head marker. Treat all output as unverified until the entire command succeeds and a native verifier checks it against independently authenticated pins and a target. Use [retention](../retention/README.md) for a fresh private store and [native recovery](../recovery/README.md) for independent execution. A provider holding ZIPs alone cannot serve the original raw CID paths.

## Reproduce / Reproduire

From this directory with the established private Debian TEST Python environment, set LIVE to the absolute multiuser/live source directory and REPO to the repository root. NODE is the original private Beacon archive. DEBIAN is the released Private-Linux-amd64.tar.gz. ARCHIVE is the separately retained closed h516 proof ZIP pinned in [bounded inputs](../bounded/inputs.json). No wallet or signer is started.

~~~sh
export PYTHONPATH="$LIVE/restart:$LIVE:$LIVE/..:$LIVE/../../web:$REPO:$LIVE/continuous"
python -I -B inspect_downloads.py ../../../commission/distribution/assembly.json "$NODE" "$DEBIAN"
python -P -B -m unittest -v test_incremental test_service test_intake test_memory_watch test_exchange test_restart test_scripts
python -P -B measure.py "$ARCHIVE"
python -I -B check_segments.py "$ARCHIVE" ../native/evidence/target-515.json
~~~

- [Nested package checks](evidence/downloads.json) bind the original publisher and eight shared NODE files. No detached signature or independent reviewer is supplied.
- [30 tests](evidence/tests.txt) include a recorded request with intercepted controller output, no live signing. The h11 fixture was replayed natively. Refusal and interruption checks preserve the older certified boundary.
- [Projection](evidence/projection.json) compares one historical 515 → 516 update. The former path wrote 311,363,214 reader bytes plus the four public objects and certified feed. The opt-in path wrote only the latter 876,248 bytes, 99.72% fewer logical bytes in this specific operation. This isolates the publication step and excludes heartbeat, controller, replay, storage metadata and physical writes.
- [Backup](evidence/segments.json) compared all 2,066 bytestrings to the originals after recovery, reproduced the legacy block-2 link, stopped on damaged data and a stale backup head, and reused the first four objects on retry. A byte allowance and a file allowance each independently refused an extension. This 18-file offline result does not measure remote storage or availability.

Les résultats portent sur la publication des fichiers et la restauration hors ligne. Le volume écrit ne permet pas de déduire la vitesse d’un téléphone, le débit soutenu ou la résilience d’un hébergement indépendant.
