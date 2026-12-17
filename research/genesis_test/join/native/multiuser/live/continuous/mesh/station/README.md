# NODE ∞ · station1 · private TEST qualification

**HOLD for live service, signed release and production.** See [Start Here · Commencer ici](START-HERE.md). [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7779169929) is the operating record. [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) holds acceptance evidence. No public service URL exists for this candidate. This change only adds files under mesh/station. The observer has no validator role, admission path or ledger write interface. Run it in its own account without wallet or validator access.

## Build and repeat

Use the [released mesh1 ZIP](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-tools-test-20261216.1), the sources in this revision and empty output paths. Python 3.12.16 with runtime zlib 1.4 on Debian 13 amd64 produced two identical completed ZIPs. Check an independently authenticated archive digest before running its contents. A digest from an untrusted website cannot establish initial trust.

~~~sh
set -eu
umask 077
work=$(mktemp -d)
python ../field/build.py "$MESH" "$work/field1.zip"
python build.py "$work/field1.zip" "$work/SOVEREIGN-NODE-TEST-station1.zip"
python build.py "$work/field1.zip" "$work/second.zip"
cmp "$work/SOVEREIGN-NODE-TEST-station1.zip" "$work/second.zip"
pin=$(cut -d' ' -f1 evidence/ZIP.sha256)
python install.py "$work/SOVEREIGN-NODE-TEST-station1.zip" "$pin" "$work/new"
kit="$work/new/current"
(cd "$kit" && sha256sum -c --quiet SHA256SUMS && sha256sum -c --quiet FIELD.sha256 && sha256sum -c --quiet STATION.sha256)
python measure.py sh "$kit/station.sh" test
python measure.py sh "$kit/field.sh" test
python measure.py sh "$kit/node.sh" h96 audit
python verify_graphs.py "$kit"
~~~

- Input mesh1 SHA-256 997de417378a08b5ab05085020ccef6288bdbb8454e1e580de8ccb3deafe59e4. field1 SHA-256 627daa3f11a3ae75af2aee0290417f3e9832984463109d394ce7bfae8c4347a2. All 4,180 field1 members retained.
- [Output ZIP](evidence/ZIP.sha256) 56,459,062 bytes. 4,191 files, 100,060,984 bytes uncompressed. [Additional checksums](evidence/STATION.sha256) SHA-256 f8abb1509e6d55fecae9b6fcc237682391e1470ccdbf697c2c6a3ef6e2364629. inventory.json covers 83 JS lock entries and external runtime requirements. Inspect original manifests for vendored files. Runtime installations remain external.
- [Installer](evidence/install.txt) clean 6.005 s, upgrade 7.556 s. Installed field1 with this installer, copied the 53 h13 objects into a separate proofs directory, upgraded using the same home and compared the installed tree with the fresh install. The final digest in the log is the unchanged hash of the sorted file checksums in proofs. Rollback and a byte change at offset 2000 in the second ZIP failed. The initial comparison while the second writer was still running was discarded. Completed archives compared equal before the corruption test. Only static systemd verification ran. No system service installed.
- [Station](evidence/station.txt) 3/3 and [inherited field suite](evidence/field.txt) 10/10. The printed native ValueError is the intended receipt refusal. Machine-specific traceback paths omitted. First seven objects survived interruption. Another 34 were retrieved and replay materialized twelve prefix manifests. The copied and restored stores contained all 53 objects and two private metadata files. Both [historical receipts](../field/evidence/payment.json) read back and field.sh reconcile reproduced that file byte for byte. Independent recovery digest mismatch, wrong route floor, missing prefix, corruption and unknown transaction were refused. A fresh loopback reader recovered a 165,784-byte receipt via Circuit Relay v2 after two attempts at an intentionally unusable direct route. A different reader used a direct TCP stream. No independent network, browser relay, external provider or physical outage is implied.
- [96-block audit](evidence/h96.jsonl) 385 objects, 41.113 s, 99,196 KiB peak individual RSS. Seat E first appears in a certificate at h80 after admission at h43. No first F vote is claimed. Timings were collected in overlapping runs. RSS is the largest single process as measured by getrusage on Linux. No aggregate, sustained capacity, live finality or growth estimate follows.
- [Cross-reader replay](evidence/graphs.jsonl) used only installed NODE modules on each separately pinned #200 browser graph. Both the upgraded and clean readers matched. [Jobs](../../routes/community/evidence/jobs.json) h12 held 61 through change, paid 40 and refunded 21 on separate obligations, followed by a payment. No incoming vote in this history. [Payments](../../routes/community/evidence/overlap.json) h5 used intercepted transport. Old reader refused v4. [Synthetic LEGACY](evidence/legacy.txt) used #204 50544035a96c7fbf922aba4c979c1c7555290e68 audit.py, proofs.py, recognition.py and evidence, with station1's mesh, live, multiuser, native/web and package root on the Python search path. Verifies archived challenge and native history, without an actual cross-device portal loss. These are distinct chains.

## Directory compatibility and limits

[Offline extension check](directory_check.py) runs in the source tree with the same PYTHONPATH as the continuous routes tests, passing the installed kit directory as its sole argument. [Result](evidence/directory.txt). Only the issuer fixture generates an ephemeral route key in that check. The installed reader receives public input. The check and issuer helper stay outside the ZIP. Use separate private distribution for any private peer addresses. Existing gateways and HTTPS-only layouts still work without the optional fields. The existing browser relies on its pinned origins. A new reader must reach at least one authenticated original source or obtain a separately authenticated updated trust configuration. Cached extensions are used only within validity. No demonstrated independence of the operators behind distinct origins.

An observer or mirror checks signed route versions and expiry and replays native evidence before publishing an inventory. A route issuer can impede availability. It cannot provide the native certificate. Keep trust pins and the latest retention boundary separately. A wholesale rollback of both the store and its external reference cannot be detected locally. On restart use RETENTION_FLOOR. During a refresh failure a local edge may still return previously verified immutable objects. Only the participant verifier may establish a current balance. The edge does not operate a full IPFS daemon.

## Release boundary

#200 browser parent c5c8ea94ad1867b2ee6aa38001a46d532fe09f87. The separate #202 Debian service 6148808897128d703144285a454a35f3af4f4765 and #205 concurrency branch d0e84abec452a58fcd9c9fb2bbc52447931df90b are outside this package. No combined deployment was tested. No changes to historical archives, Pages, existing releases, financial controls or founding decisions.

Before public release obtain authorized signing and independent review of first-load integrity, account isolation, power interruption, restored state and upgrade refusal. Verify the downloaded signed bytes, independent retention, full field routing, payment recovery and next-day readback on the actual deployment. See [field procedure](../field/FIELD.md). Payments are decided separately from Jobs, governance, Compute and recognition. Each remains closed until its own evidence exists.
