# Payment recovery on the private JOIN controller

**Private engineering only.** The Debian overlay contains the Passage web inventory and a matching local archive adapter. It needs the existing lab controller, gateway and #219 archive. It cannot upgrade a standing installation by itself. The second Debian package is an inactive observer module. Both lack install hooks, service activation and operating data. Run only on a clean, unprivileged, disposable Debian 13 worker. Do not run these commands on an enrolled guest.

## Reproduce from the commission directory

Prepare the exact private kit as in [the bridge instructions](README.md). Use dpkg-deb, Python 3.12 with the pinned browser and native verification dependencies and the kit Chromium executable. B is an absolute private build directory. Use loopback only.

~~~sh
set -eu
umask 077
D=$(mktemp -d)
mkdir "$D/temp"
export TMPDIR="$D/temp"
W="$B/builds/candidate/web"
python -I -B bridge/stage_observer.py "$D/observer"
export PYTHONPATH="$B/private/repo"
python -B bridge/test_boundary.py
python -B bridge/test_indexed.py
python -B -u bridge/cold_recovery.py "$W" "$B/private/chromium"
python -I -B -u bridge/long_trial.py --fresh-long-lab "$B/private" "$B/fronts" "$W" "$D/room" >"$D/trace" 2>&1
~~~

The separate cold check uses the pinned public block-13 fixture. Remove the primary, close Chromium on interrupted delivery, reopen from the survivor, verify payment 4 at 13 through the native reader and separately check its locator. This historical test cannot prove ownership, live freshness or a debit. Negative locator and health inputs are controlled fixtures.

The long trial starts below 12. It drains and seals at 5, verifies the current checkpoint, restarts the same controller and continues with the combined policy in the disposable harness. It switches to the extracted recovery client before A receives TEST at 31. The harness disconnects A after admission, before acknowledgement. The service must reach 32, then B must advance to 42. The client must recover both from the encrypted file on B after interruption and at the rebound original origin in a new Chromium process. The retired primary is inaccessible to the adapter. Rebuild write redundancy from the surviving replica before resuming admission. A separate duplicate-transport control must return the known ID with an empty mailbox, then another payment must reach 43. Require one original inclusion, 100 → 84 → 70 TEST, sender nonces 0 → 1 → 2 and 10,000 TEST conserved. These are assertions, not results. Keep signer journals, browser profiles, TLS material, backup files and passwords off all shared channels.

## What a participant can trust

A strict wallet database transaction saves the signed payment before submission. The local encrypted backup captures the seed and current pending ID when saved. An older backup cannot recover a newer ID. The backup restores a lookup-only request at another authenticated origin. Never send the backup or passphrase to a gateway. The locator is capped at 1 KiB, with a four-second timeout. It can warm CID-checked proof storage. It never clears a payment. The native reader follows linked ancestry, checks the enrollment and retained floor and verifies inclusion and the certificate. It persists verified references and cached objects between sessions. Cold execution may replay the whole prefix. Per-object limits do not imply constant total work.

Only a matching outgoing native transfer can atomically replace the pending entry with the last receipt. A miss, stale feed or interrupted proof is unresolved. A deliberate re-offer requires the original signed transaction, matching ID, sender, chain and unused nonce after synchronization. A restored lookup-only request cannot sign a replacement. A browser with erased storage and no current backup cannot recover a pending ID from this design.

**En français.** Si le paiement reste en attente, conservez le portefeuille et vérifiez le reçu avant tout nouvel envoi. Pour changer de site, vérifiez son authenticité et utilisez uniquement votre sauvegarde chiffrée à jour. Ne communiquez ni le fichier ni sa phrase secrète. Une archive indisponible ne prouve pas un échec.

## Deployment boundary

Follow the [custodian cutover and forward recovery procedure](CUTOVER.md) after the overnight return and explicit window approval in #184. This rehearsal uses a policy override in memory. It does not authorize an enrollment change. Keep the last certified root, native state, obligations, signer journals, route floor and recovery owner bound to the approved installation. The lab fixture contains no open jobs. A real migration needs an explicit obligation comparison before admission resumes.

Treat the observer separately. Its only external candidate shape is HTTPS 443 GET /ipfs/{approved CID} with optional ?format=raw, restricted to the authorized Pages origin. The tested listener is TLS loopback only. No submit, grant, proxy, private mounts, key access or control API. Disable the local quota with enable(state, False), confirm HTTP 503, stop the listener and verify refusal. Stop any approved external forwarding independently. The operator must verify upstream shutdown and zero-overage terms before activation. No hostname, physical outage or mobile-device acceptance follows from these tests.

## Separate native-seat control

Run the following in a different fresh work directory using the dependencies above, including wasmtime available to isolated Python. The native seats from #228 are ephemeral. Their authority ends when their process exits. No resumption from an archive is possible. Keep this result separate from the packaged signer controller and its clean-stop requirement.

~~~sh
D=$(mktemp -d)
mkdir "$D/temp"
export TMPDIR="$D/temp"
python -I -B -u bridge/isolated_gap.py --fresh-long-lab "$B/private" "$B/fronts" "$W" "$D/room" >"$D/trace" 2>&1
~~~

The native workload signs disposable grants and transfers over loopback HTTPS through block 30. The extracted browser package handles subsequent submissions. Distinguish HTTP deliveries from admission. After closing the socket there can be a second delivery of the identical ID on an already pooled connection. Require exactly one queued response, keep all other dispositions, prohibit any automatic submission during recovery and check the certified ID count, account and fee independently.

For a stopped public projection copy, run the following using independently recorded first and final manifest CIDs. The report refuses broken history, duplicate transactions and supply changes. Use only a public proof database copy from the second archive for the separate cold check. The report, pins and static inputs must be authenticated before use. The loopback test establishes its own temporary directory trust. It checks a historical receipt, without wallet possession or fresh settlement.

~~~sh
python -B bridge/report.py "$PUBLIC" "$FIRST" "$FINAL" > "$D/replay.json"
python -B -u bridge/cold_replica.py "$W" "$B/private/chromium" "$D/replay.json" "$PUBLIC" "$SECOND"
~~~
