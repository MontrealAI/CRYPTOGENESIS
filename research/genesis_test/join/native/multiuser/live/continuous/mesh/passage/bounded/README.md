# Bounded proof reads for Community TEST
## Lecture des preuves par segments

**HOLD · Private, unsigned TEST.** [Review inputs](inputs.json) · [Operating handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7782200925) · [Original block 516 evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7782191191)

The same [combined browser](../evidence/candidate.json) and downloaded [Beacon 1](../../beacon/START-HERE.md) now have an optional common input. The code reads the public output of the Debian TEST service in bounded slices, exposes linked headers through the existing private front and supplies the native replay engine with the same objects. No service, operator, address, public link or signing authority is created here. The archived chain cannot accept a new payment.

**En attente · Essai privé sans valeur monétaire.** Le navigateur et le lecteur natif utilisent les mêmes preuves. La passerelle lit la projection publique par segments et conserve sa progression sur disque. Elle ne peut ni certifier un paiement ni prolonger le droit de dépenser. Les données du bloc 516 appartiennent à un essai terminé. Aucun paiement supplémentaire ni aucune affectation de machine ne sont attestés ici.

## Results / Résultats

| Check | Finding |
| --- | --- |
| [Serving code](evidence/bridge.txt) | The aiohttp router and middleware ran with in-process requests and no upstream session. The reconstructed 228,051-byte closed Debian feed yielded a 761-byte terminal hint. All 516 generated headers matched their original CIDs. Both versions of the block-2 receipt root were served byte for byte. |
| Index recovery | Starting from committed height 2, interrupted while indexing toward 515 after header 258. Only the previous committed prefix remained visible. Reopening the same SQLite index against 516 resumed with 259 and completed through 516. |
| Former 1 MiB boundary | A separate **layout-only** test read a 2,720,772-byte feed and a 1,142,929-byte canonical manifest in slices of at most 16,384 bytes. It tested every column page and the original prefix. These repeated references provide zero additional certified blocks. A live publisher crossing 1 MiB is still a field measurement. |
| Cold transfer | Over exactly 2,066 original raw proof objects, identity bodies totalled 285,468,728 bytes. Browser gzip bodies totalled 208,951,483 bytes, saving 76,517,245 bytes (26.80%). Each decoded body matched its original bytes and CID. Bare native URLs retained identity encoding. HTTP headers, TLS, retries, static assets, directory, renewals and extra v1 roots are excluded. |
| [Native input](evidence/observer.txt) | Beacon independently checked the first two archived heights, advanced by one block, retained the grant and reconstructed its original link after restart. Repeat targets produced no new event. |
| [Separate LEGACY check](evidence/legacy.txt) | The synthetic [#204 browser history](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f8aae9d02ef69515a6547262d474faeb629f0615/research/genesis_test/join/native/multiuser/live/continuous/mesh/legacy/browser) retained one 100 TEST award and the same native policy through a later debit. After removing the temporary public projection and index, the native store recovered its old link, historical balance 93 and nonce 1. No beneficiary data or portal was used. |

La compression économise 26,80 % sur les corps des réponses de preuve vérifiés. Le navigateur conserve les octets décompressés. Les 195,368 secondes et 288 096 256 octets de stockage de l’essai précédent restent les références. Mesurer séparément le premier reçu vérifié, le solde utilisable, les octets transférés et la mémoire maximale sur Safari cellulaire et sur un ordinateur indépendant. Le test de format au-delà de 1 Mio n’ajoute aucun bloc certifié.

## Review boundary / Périmètre de vérification

- [source.py](source.py) reads the first and last canonical single-transaction entries from the same opened publisher file. It intentionally ignores intermediate routing hints. The terminal manifest commits all three object columns. The reader hashes it and verifies its first and retained prefixes before adding headers. It rejects incompatible v1 layouts. The original Debian output uses atomic replacement and immutable CID objects. The reader requires those semantics.
- [bridge.py](bridge.py) persists 128 headers per transaction in a dedicated quota-limited index. It resumes against an extending tip only after recomputing the interrupted manifest's prefix. Only the committed header range can be read. Keep one writer per index, with private space for the SQLite journal. Corrupt or lost cache data requires rebuilding from independently anchored history. The browser and NODE each replay certificates, ancestry, execution and settlement independently.
- Use the optional factory in place of the earlier [v1 adapter](../adapter/README.md) on both authorized fronts. Its arguments are `application(fronts, port, room, ca, client, public, cache, pin, quota)`. The same private origin checks, signed directories, [#205 relay](../../fronts/README.md) and [exclusive inbox](../../fronts/fence.py) remain necessary. There is no new write handler. Both fronts must reach one fenced admission point. Keep the exact loopback configuration private. The factory starts no listener.
- Supply only the read-only public projection, including pins, feed, certified when present, CID objects and the original publisher lock inode. Never mount signing state. A copied lock file cannot establish presence. A missing publisher, stale lease, wrong renewal or lagging projection suppresses current status. The wallet still requires the original fresh witness at its independently verified tip. GET requests to the existing linked feed no longer download the cumulative v1 upstream response. The explicit format=v1 compatibility path retains its original cap.
- Browser requests with format=raw can negotiate gzip. Native stream2 reads bare CID paths with decompression disabled. Those paths keep identity bytes. The existing 1 MiB decoded object bound and 4 KiB linked header bound remain. This extension still hashes a local linear v1 manifest on each new tip. The legacy producer, historical v1 retention and internal admission scans still have growing costs. Reserve disk separately. No claim of unlimited storage, sustained throughput or improved time to spend.
- [observe.py](observe.py) allows an approved signer-free Beacon installation to ingest the same read-only public projection. Its only publishable events come from the pinned native follower. An independently administered provider can use the existing [provider interface](../../beacon/peer/README.md) under its own placement. A failed native advance terminates the observer to permit supervised replay. The distribution archive is unchanged and does not include this optional extension.

N’exposer que la projection publique en lecture seule. Prévoir un index privé par processus et un magasin distinct pour NODE. Conserver la même file d’admission exclusive pour les deux passerelles. Un verrou copié ne confère aucune disponibilité. Le producteur v1 et la lecture locale du manifeste conservent un coût croissant. La trousse NODE existante ne contient pas cette extension. Les contrôles sur appareils physiques et la reprise sans intervention restent à faire.

## Reproduce / Reproduire

Use absolute paths with Python 3.12.16, aiohttp 3.14.5 and the [Beacon prerequisites](../../beacon/START-HERE.md). Use an isolated unprivileged environment. Run from this directory. Independently authenticate source and input digests first. REVIEW_SHA256 refers to inputs.json. FRONTS and PASSAGE are the original authenticated [two-front build](../../fronts/README.md) and [assembled candidate directory](../README.md). NODE_ZIP is the original private Beacon download, DEBIAN_ASSETS the five pinned release downloads, ARCHIVE the private proof-only h516 ZIP and LEGACY the separate #204 browser/evidence directory. No operational files are needed.

~~~sh
set -eu
umask 077
python -I -B audit.py "$REVIEW_SHA256" "$FRONTS" "$PASSAGE" "$NODE_ZIP" "$DEBIAN_ASSETS"
python -I -B check.py "$ARCHIVE" "$FRONTS" "$PASSAGE/web"
~~~

For the native checks, BEACON is the authenticated extracted Beacon directory and BEACON_HOME the clean installed root. The checks use temporary stores and no network. Les essais utilisent des copies temporaires et uniquement les preuves synthétiques.

~~~sh
base="$BEACON_HOME/station1"
mesh="$base/research/genesis_test/join/native/multiuser/live/continuous/mesh"
export BEACON_MESH="$mesh" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$BEACON:$BEACON_HOME/stream2:$mesh:$mesh/..:$mesh/../..:$mesh/../../..:$mesh/../../../../web:$base"
python -P -B check_observer.py "$ARCHIVE"
python -P -B check_legacy.py "$LEGACY"
~~~

For a separately approved private projection, the observer takes absolute PUBLIC, CACHE and STORE directories, independently supplied PIN and ROOM, explicit byte budgets and an optional independently retained recovery floor. Use a distinct store and an empty mode-0700 cache on first installation. No external addresses are arguments. This example opens no network listener.

~~~sh
python -P -B observe.py "$PUBLIC" "$CACHE" "$STORE" "$PIN" "$ROOM" \
  --index-bytes "$INDEX_BYTES" --quota "$STORE_BYTES" --floor "$TARGET" "$TARGET_SHA256" --watch
~~~

The [byte audit](evidence/inputs.txt) covers the exact inputs available for review. The original Beacon distribution statement still names the earlier FRONTS inventory. It cannot authenticate the combined browser. Independent review, authorized signing, field chain pins and operator assignments remain empty. Preserve the public HOLD until one exact installed build passes the physical journey and next-day check. No recognition capability is required to open payments.

Les empreintes identifient les fichiers examinés. L’attestation de distribution précédente désigne encore l’ancien navigateur. Il reste à faire examiner et signer la combinaison exacte, à authentifier la chaîne et à confirmer les affectations et les essais indépendants. Conserver les anciens liens de reçus. Seuls les paiements TEST pourront ouvrir après qualification.
