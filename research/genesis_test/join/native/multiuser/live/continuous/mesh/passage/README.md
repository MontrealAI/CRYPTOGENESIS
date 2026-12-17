# Browser sync across block 512 · Synchronisation du navigateur au-delà du bloc 512

**Private, valueless TEST. The public link remains closed.** [Operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) · [Evidence log](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) · [Build inventory](record.json) · [Native accounting](native/evidence/native.json) · [Archive checks](native/evidence/archive.txt)

**Essai privé uniquement.** Sur une même chaîne TEST, un portefeuille a reçu 100 TEST au bloc 2. Un autre navigateur a restauré la sauvegarde chiffrée. Après une interruption, il a repris la lecture, vérifié le solde et le reçu initial, puis envoyé 3 TEST au bloc 516. Avec 9 TEST de frais, le solde final était de 88 TEST. Un seul ordinateur a servi à l’essai. Safari sur réseau cellulaire, la perte de l’hôte initial et le retour le lendemain restent à vérifier.

## What changed

The original browser computed a growing collection of history prefixes and rejected feeds longer than 512 entries. [The linked reader](app/passage.js) consumes a compact tip and the same one-height native headers as [Beacon](../beacon/README.md). After authenticating the directory and first commitment it checks the terminal witness before indexing backwards. It follows each previous CID, then replays forward against the fixed initial chain, any saved floor and the actual native tip. The [worker](app/linked.py) retains the original Stream.feed validation of roster, quorum, ancestry, execution, proofs and settlement. Only a fresh witness for the exact verified state can enable payment.

IndexedDB holds untrusted proof bytes, lookup indexes and progress. Every cache hit is hashed again. Reopening a tab repeats native execution from block 1 and avoids transferring already retained proof data. A running worker executes only new blocks. The UI shows progress, caps recent activity and keeps the wallet grant accessible. A separate receipt check can run during synchronization. A stale balance stays hidden. A gateway acknowledgement does not finalize a transaction.

The reader processes one proof triple at a time. Each raw object is bounded at 1 MiB, each linked header at 4 KiB, and a compact hint at 16 KiB when encoded by the adapter. The transaction index, native application state and retained bytes consume storage as the chain grows. On proof quota exhaustion the reader can discard cached public bytes. Failure to persist required indexes or checkpoints interrupts verification. A device-wide data rollback requires an external trusted floor. Hash checks alone cannot establish present availability.

The [optional adapter](adapter/README.md) lets existing two-front processes serve the new representation. It preserves the old payment and receipt routes. On the earlier archived NODE fixture, [515 headers matched byte for byte](adapter/latest.txt). The closed browser feed shrank from 227,609 to 761 bytes. The upstream compatibility path still consumes the old cumulative feed and is subject to its 1 MiB bounds. Producers should provide native linked headers and a compact head directly. The independent long browser test uses that direct projection. The adapter has no field or live-admission credit.

## Exact scope of the three builds

The original [two-front client](../fronts/README.md) created a disposable encrypted TEST wallet before the [grant](evidence/enroll.txt). The earlier h515 archive has no surviving signing roles. The new isolated fixture uses one continuous native history for the grant, 513 intervening payments and the restored-wallet payment. Its first root differs from the prior archived load history. No prior chain, physical service or production wallet was opened.

| Browser inventory | Test and scope |
| --- | --- |
| [Payment](evidence/payment.json) | [Fresh import, interrupt, reopen and payment](evidence/payment.txt). Chromium started empty in French, changed language during replay, closed at 12 and reopened in English. It rechecked cached data with zero repeated object responses except directory-anchor reads. Elapsed time from import through the balance at block 515 was 195.368 seconds. Peak measured proof triple was 799,198 text characters. Browser origin usage estimate was 288,096,256 bytes. The restored wallet verified its block-2 grant, sent 3 TEST once, checked a three-vote receipt at block 516 and hid the balance when the harness closed the feed. |
| [Following](evidence/following.json) | [Concurrent read-only recovery](evidence/following.txt). The French browser followed a moving head while the first wallet paid. The original receipt opened in another tab while checking block 16. One worker advanced from the original target of 515 to 516. The verified balance was 88, nonce 1. HTTP was intercepted. There were no submissions. |
| [Review candidate](evidence/candidate.json) | Includes the moving-target behavior, the [receipt-tap correction](../receipt/README.md) and [legacy viewer correction](app/compat.py). [Combined French check](evidence/combined.txt) and [archived viewer checks](evidence/archive.txt) are separate from the payment build. No new payment was signed using the assembled candidate. The exact combination needs active acceptance. |

The first viewer build lost the v1 manifest bytes on the closed feed path after parsing. Its standalone receipt links still worked. The correction keeps the same bytes for stream verification. Tests exercise both old and new receipts, wrong transaction IDs, a lower tip, incorrect IDs on an otherwise valid feed, recovery to the correct tip and a format downgrade. Expected connection failures in the wallet logs come from the unavailable second loopback origin. Only the first local TLS origin served the wallet. The private fixture checks a single writer and does not implement deployment admission. Preserve the existing two-gateway, shared-inbox and quorum controls for the field.

## Reproduce without live signing · Reproduction sans signature

Use the [authenticated two-front inputs](../fronts/README.md) with FRONTS.json SHA-256 7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1. Supply absolute paths. CHROMIUM is the packaged Chromium executable. Use Python 3.12 with Playwright, cryptography and aiohttp. ARCHIVE is the privately retained proof-only export with the digest in [ZIP.sha256](native/evidence/ZIP.sha256). Use the [native verification instructions](native/README.md) for complete settlement replay. The offline browser check creates a temporary directory authority for this fixture, serves historical public proofs by request interception and never advertises availability.

~~~sh
set -eu
umask 077
OUT=$(mktemp -d)
python -I -B app/assemble.py "$FRONTS" "$OUT/builds"
for variant in payment following candidate
do
  cmp "$OUT/builds/$variant/PASSAGE.json" "evidence/$variant.json"
done
python -I -B trial/archive.py "$ARCHIVE" "$FRONTS" "$OUT/builds/candidate" "$CHROMIUM"
~~~

Le contrôle hors ligne reconstruit les trois versions, compare les empreintes et vérifie les anciens et nouveaux liens avec des preuves publiques. Il n’ouvre aucun service. Le portefeuille doit revérifier les certificats après redémarrage. La mémoire de travail est bornée pour les preuves, mais le stockage des objets et des index augmente avec l’historique. L’adaptateur conserve la limite du flux amont v1.

## Developer-only active test

On an isolated, authorized Debian 13 amd64 test guest, follow the [native producer instructions](native/README.md) with a new private RUN directory and use the verified Debian Chromium, certutil, OpenSSL and Python environment. Use absolute paths, a free IPv4 loopback TLS port 8871 and no public forwarding. The directory authority expires after one hour. Run the enrollment once when the first block is available. Wait for a certified block 515, then run restore. During its catch-up, start moving in a second terminal with the same variables, early enough that it observes 515 before the payment and late enough to complete after the payment. Run combined once the restore trial closes and the new certificate is available. The processor needs to keep renewing until all three clients have finished.

~~~sh
export PYTHONPATH="$PWD/app"
python -B -u trial/enroll.py "$RUN" "$FRONTS" "$CHROMIUM"
# After block 515
python -B -u trial/restore.py "$RUN" "$FRONTS" "$OUT/builds/payment/web" "$CHROMIUM"
# In a second terminal during the preceding step
python -B -u trial/moving.py "$RUN" "$OUT/builds/following/web" "$CHROMIUM"
# After the payment, once port 8871 is released
python -B -u trial/combined.py "$RUN" "$FRONTS" "$OUT/builds/candidate/web" "$CHROMIUM"
~~~

Never supply real accounts or operational journals. Keep the private test mailbox, browser backups and locally generated credentials out of every artifact. Timings and chain IDs change with each fresh run. The data used here came from one machine. Physical Safari, independent desktop, loss of A, independent IPFS availability, surviving quorum, dual-path recovery and next-day operation require the assigned field network. NODE signing and release remain separate. No founding action is implied.
