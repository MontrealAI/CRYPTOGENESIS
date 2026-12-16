# NODE ∞ · Segmented historical TEST archive

Private research extension · Extension privée de recherche. Requires the unchanged Debian amd64 station1 directory. This extension supplies no signing, listener, current balance or launch authority. Use an isolated unprivileged account with no access to signing material. Keep the directory and the independently authenticated retention record separate.

Cette extension hors ligne réutilise le moteur natif de station1 sans modifier le logiciel installé. Elle vérifie des preuves historiques. Elle ne confirme ni le solde actuel ni la disponibilité du réseau. Ne lui confiez aucune clé de signature. Gardez la dernière hauteur et sa racine authentifiées sur un support indépendant.

## Verify inputs · Vérifier les fichiers

Use the station1 version and dependencies recorded in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7780368885). The test input ZIP has SHA-256 `eec6027551ea68394626b349924be85366d86da32ec4ac0743255648a440163d`. Use the real extracted directory as STATION. Check the operator-approved source before running anything. Python 3.12.16, SQLite and zlib were used alongside station1's dependencies. No install or service startup is performed.

Vérifiez la provenance du logiciel et les empreintes par un canal indépendant. Définissez STATION comme le chemin absolu du dossier station1 déjà extrait. Le fichier de 256 blocs est facultatif et ne sert qu’à la mesure hors ligne.

~~~sh
set -eu
umask 077
: "${STATION:?Absolute extracted station1 directory}"
sh run.sh "$STATION" h13
sh run.sh "$STATION" h96
sh run.sh "$STATION" interruption
sh run.sh "$STATION" transfer
JOIN256=/absolute/path/JOIN-1-256-TEST.tar.xz sh run.sh "$STATION" h256
~~~

The last command checks the [h256 archive](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7753811926) against SHA-256 `5e42b7c3cd2cfa81bdd6369fd34a75ebe570316a16a2429269b03585be19128e` before extracting only its index and raw CID objects to a private temporary directory. Reserve space separately for the original archive, extraction, database, transaction journal and temporary indexes. The h13, h96 and h256 fixtures are measured individually. Never join their results into a fabricated longer history.

## Keep and retrieve · Conserver et retrouver

The following commands retain the existing public h13 objects and retrieve a historical payment by its transaction ID. Set STATE to an absolute, empty 0700 directory. The 16 MiB budget here applies only to the SQLite main file used for h13. Set a separate durable-volume quota and reserve temporary capacity before using other inputs. For an evolving history obtain the new target and the last independently recorded floor separately. If recovery is uncertain, preserve the stopped store and investigate. Never reinitialize it.

Les commandes suivantes enregistrent les objets publics de l’exemple de 13 blocs. Utilisez un dossier privé vide au premier lancement. Au redémarrage, indiquez la dernière hauteur et la racine précédemment vérifiées. En cas de doute, suspendez la mise à jour et conservez les données.

~~~sh
set -eu
umask 077
: "${STATE:?New absolute private path}"
mkdir -m 700 "$STATE"
pin=9c92c9ad18b274eeefef221e871d5ceed972da698cc39bec5ed36ddb0e50b71d
root=bafkreidg6iftomnpdtn2lguvplo7opvsg463j7ttblguhwryglhiscrniy
tx=8e416471e305be87f1d5862c2321c4e008e186abcf26876c1ee5d792ba802455
retain() {
  sh run.sh "$STATION" retain "$STATE" 16777216 "$STATION/h13.json" "$pin" "$@"
}
retain --import-flat "$STATION/h13"
retain --floor 13 "$root" --audit
retain --floor 13 "$root" --transaction "$tx"
retain --floor 13 "$root" --object bafkreif4qvb6enu3iyt2p7zzxzmgr47lklodsd4ean2wzgguxpjbu2id6e
retain --floor 13 "$root" --manifest 13 "$root"
~~~

The last two commands write raw bytes to standard output. A manifest lookup needs both height and CID. All CLI reopens revalidate the stored prefix. The caller must provide a separately authenticated anchor file and SHA-256. The anchor format matches station1 h13.json and contains pins and a target root. In the fixture examples pins are public and historical only. A stale copy of both archive and trust record cannot detect its own rollback.

## Mechanics and limits

* Each transactional page references 1 to 16 consecutive seal, receipt-list and checkpoint triples. The raw profile and every distinct raw object are stored once, compressed independently. Disk-backed lookup tables retain transaction uniqueness and verified membership. A page never confers finality. Each incoming transition passes the keyless reference NODE observer, applicable validator voting and certificate checks, authenticated checkpoint and history checks, and per-transaction settlement reconstruction. The pinned first checkpoint, profile, terminal root and prior retained floor bind replay.
* In a running process transfer.transfer accepts a page reader and a raw CID reader. Every new page starts at the next verified height. Only the suffix needs new proof reads. The calling process supplies the authenticated target independently. Confirm that transfer returns successfully before announcing a target. A failed page rolls back, invalidates the in-memory observer, and requires a cold reopen. Earlier fully verified pages stay on disk. Consumers must retain their newest confirmed floor off disk and update it after successful promotion.
* The format stores one row per height instead of materializing every growing prefix. Legacy manifest bytes are reproduced via three ordered database cursors. One requested prefix takes linear time, including final root verification. Requesting every prefix remains quadratic in total bytes. Native state, retained proof data and auxiliary indexes can still grow. Cold restart replays every block. The application limits database pages and individual objects, not total process memory, journal bytes or network usage.
* The legacy import adapter consumes a conventional manifest of at most 1 MiB. Page-to-page transfer has no 512-height check, keeps the 1 MiB per-object guard, and leaves the approved main DB quota explicit. No claim above the longest measured certified history. No live station1, browser, IPFS, relay, reboot, independent operator, code-signature or physical-device qualification follows from this extension. The original station1 live caps remain in place.
* Le transfert par pages évite de reprendre toutes les preuves à chaque extension. Au démarrage à froid, chaque bloc est revérifié. Les plafonds du logiciel station1 en service demeurent en place. Un reçu historique ne prouve pas un solde actuel.

## Recorded measurements · Mesures historiques

| Height | Flat object bytes | SQLite main file | Reduction | Import (s) | Cold replay (s) | All CIDs matched |
|---:|---:|---:|---:|---:|---:|---:|
| 13 | 8,375,472 | 6,344,704 | 24.25% | 5.208 | 5.459 | 53 |
| 96 | 54,425,531 | 39,469,056 | 27.48% | 33.735 | 44.517 | 385 |
| 256 | 148,023,895 | 104,415,232 | 29.46% | 84.984 | 80.148 | 1025 |

One measured run per fixture on a shared Linux x86-64 workspace. The h256 input contained 1,025 original raw objects, including the 256 old prefix manifests. Import fetched 769 distinct payloads plus the terminal manifest from disk and reconstructed every prefix on demand. Reopening reverified all 256 heights. The 128 MiB main file budget held. Process peak RSS was 57,264 KiB including extraction. Times exclude archive extraction and the final all-object comparison. No speed-up comparison was measured.

In the h13 two-store incremental read, heights 3 → 7 → 12 → 13 → 13 required 10, 12, 15, 3 and 0 proof payload reads. Counts exclude page metadata. The separate interruption and recovery exercise checked fourteen refusal cases. See evidence/ for exact roots, observer transitions, counts and public receipt identifiers.

## Private HTTPS recovery candidate · Reprise HTTPS privée

The opt-in recover command adds a separate path for signed discovery and page retrieval. It accepts the independently pinned join-trust-1 bytes and a current Ed25519 join-routes-1 document at each named bootstrap. It reads only HTTPS without proxies or redirects. Only the selected signed proof origins are used. This extension requires Python cryptography with Ed25519 support (tested with 50.0.0) in addition to station1 dependencies. The earlier station1 observer, directory tools and participant limits remain unchanged. A long deployment needs compatible directory publication, page providers and clients. The original observer cannot supply these pages.

La commande recover exige un fichier de confiance vérifié indépendamment. Elle retrouve les preuves historiques par HTTPS et vérifie chaque transaction. La copie locale ne prouve pas le solde actuel. Aucun port ne s’ouvre par défaut. Garder l’option de service sur la boucle locale derrière un accès privé autorisé. Ce module ne change ni les rôles de signature ni les limites du navigateur actuel.

~~~sh
sh run.sh "$STATION" recovery-check
sh run.sh "$STATION" recover "$STATE" "$DB_BYTES" "$TRUST" "$PIN" "$BODY_BYTES" --receipt "$EARLY_TX"
sh run.sh "$STATION" recover "$STATE" "$DB_BYTES" "$TRUST" "$PIN" "$BODY_BYTES" --prior "$VERSION" "$HEIGHT" "$ROOT" "$DIRECTORY_DIGEST" --receipt "$EARLY_TX"
~~~

Use a new, empty 0700 directory only for first setup. Keep the last confirmed version, height, root and directory digest independently after a successful sync. Use them on every subsequent open. During an interrupted initial pull, preserve the partial database. The operator must independently authenticate the last fully verified prefix and directory before resuming an incomplete import. If uncertain, quarantine the partial copy and restart from a separate empty directory. Never discard the prior floor.

For an approved segmented copy only, append --serve PORT to recover. After successful verification it serves that immutable snapshot on 127.0.0.1, with /join-pages/1/FIRST/COUNT and /ipfs/CID for verified payloads. Stop it before a new import. Keep original prefix lookup and detached renewals on their respective services. This is a separate archival reader, with no browser CORS, automatic catch-up daemon, libp2p page transport or signer. The existing station1 roles remain available separately. Set an external bandwidth cap and require no-overage terms. The body budget counts returned bytes only. CPU and timing telemetry for the process excludes the TLS edge, transport overhead and other processes. Capture independent host and network counters for a field run.

The recovery-check fixture uses in-memory HTTPS responses, an ephemeral directory key and recorded h13 proofs. It verifies fallback after a missing bootstrap and missing first proof origin, exact h12 receipt retrieval, altered trust refusal, expiry and conflicting directory refusal. There was no live connection, signing authority or host outage. The >512-block and >128 MiB cold physical test remains open.
