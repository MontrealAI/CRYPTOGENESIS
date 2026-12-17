# Private TEST observations · 16 December 2026

[Operating boundary](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7776159927) · [Runbook](../README.md) · [Package checksums](SHA256SUMS.txt)

**One local failure domain.** Automated Linux Chromium 158.0.8127.0, Playwright 1.62.0, Python 3.12.16, aiohttp 3.14.5, cryptography 50.0.0, OpenSSL 3.5.10 and Wasmtime 51.0.0. The controller verified 770 native inputs against its [v3.3.3 pins](../../../restart/evidence/r4/native-pins.json) and the [bounded signer kit](../../evidence/bounded.json). The website derives from [the pinned participant client](../../evidence/work-client.json). The application keeps its existing native workers and bounded browser Compute implementation. Unsupported programs remain outside this qualification.

## Listener failure and quorum interruption

The static origin was 127.0.0.1 port 8764. Listener A on 8771 and B on 8772 served the bootstrap record, public proofs and gateway API. C on 8773 was a replacement API and proof listener. All used one local controller projection. A and B were different loopback listeners in one process. Their route key and the TEST role fixtures belonged to this experiment. Three browser seats out of four were active. A planned outage stopped A before either newcomer opened the invitation. B supplied the previous receipt. A new signed directory moved admission and proof reads to C. The observer explicitly requested a refresh to make the test deterministic. Ordinary refresh is demand-driven at 30 seconds. A was absent for the rest of each run.

The French watcher and historical reader used a 390 × 844 desktop viewport. Both wallets and the English watcher used desktop contexts. Each context started with empty browser storage. The automated harness followed the UI link and entered the recipient and amount. It did not measure independent human comprehension. No physical iPhone, cellular, public NAT, second machine or independent administration was exercised.

* [First browser build](payment-client.json) · [restart](restart.txt) · [flow](payments.txt) · [native accounting](room7.json) · [public projection](room7.json.xz). The first two contexts saw block 3, then a queued transfer was held at height 4. The drill drained seat C before admission, checked the two remaining tips and observed closed writes, including HTTP 503. It rejected a stale resume pin, reopened the original seat and checked all three tips before admitting the retained envelope. The wallet displayed the original ID throughout the pause. At 5 the sender moved from 100 to 86, Bob gained 5, and fees rose from 37 to 46. The desktop repetition finished at 7.
* The same controller then reopened its authenticated clean state at 7 with the [packaged client](client.json). Only discovery.js changed to serve previously verified data after late opt-in and use pinned ICE settings. The trial harness created a fresh temporary **directory** key and corresponding link for the new run. There was no new Genesis, roster, balance import or controller. This does not demonstrate continuity of a permanent public link across key rotation. The two route versions within each run used one invitation.
* Every successful duplicate POST in these logs was an identical signed body after finalization. The relay returned known with the same ID. The public-only audit independently verifies every prefix and all account deltas. A blocked POST is separate from a queued offer. No timed-out response is counted as successful.

## Proof transport

[Direct and fallback log](peers.txt) · local TLS reader origin 8864, routes 8865 and 8866, with the latter providing signaling and raw CIDs. Only the two opt-in Chromium contexts exchanged verified public objects. The test first loaded the same block 3 proof into each browser. It then removed the 11 referenced objects from the HTTPS provider. A fresh worker fetched and replayed that proof through the open peer. The test fetched the receipt object once more for an explicit CID and path check. It restored the files and closed the peer. A separate fresh worker replayed the same transfer over HTTPS. Both returned the recorded ID, settlement and certified block. This is a warmed peer transport test. The newcomer test used empty browser contexts and no direct connection. No TURN service was used.

The proof cache is bounded to 64 objects and 8 MiB of canonical text per peer instance, with a 1 MiB raw response limit, at most three peers, six concurrent raw reads and a 900 ms peer attempt. No peer data is eligible for re-sharing before native verification. Redirects and credentialed cross-origin reads are disabled. The browser rejected an older route version, expiration, same-version conflict, wrong checkpoint, wrong chain, bad signature and missing routes.

[96-block archive](mirror.txt) · a separate historical native payment rehearsal with an authorized seat transition. The same private TLS source was pulled first through 41 and then through 96. The test stopped the source, removed its object directory, reopened a local Helia store, read the original raw receipts over the keyless interface and reconstructed the entire native history offline. Removing checkpoint 41 failed the audit even with the head intact. Node 24.24.0 and the versions in the runbook were used. Both stores were local.

## Failure record and checks

The installed Chromium wrapper lacked its executable. The test used Chromium 158.0.8127.0 from @sparticuz/chromium 158.0.1. The initial Wasmtime dependency was missing. The native mirror then reproduced a post-replay rejection of the 96-block fixture by the controller-specific A/B/C check. The archive now checks authorized membership through native replay, while the controller restart rule stays unchanged. The first browser boot timed out because absolute proof paths missed the transport adapter. It was fixed before the first grant. Two direct attempts produced no usable peer on the loopback-only environment. The successful run explicitly enabled Chromium loopback ICE with a local STUN fixture. Those settings are confined to the test harness.

All 29 continuous checks and 20 lifecycle checks passed with the pinned original clients, Helia enabled and the new roles tests included. Earlier incomplete checkouts were missing the intake fixture, which was fetched before rerunning. Reproduce after the parent kit build with these commands from continuous.

~~~sh
TEST_HELIA=1 TEST_ROOM_CLIENT="$D/baseline/client" TEST_WORK_CLIENT="$D/site/client" python3 -m unittest test_gateway test_replica test_proof_mirror test_exchange test_ingress test_work test_trial_usage routes.test_roles
(cd ../restart && python3 -m unittest test_restart test_service test_memory_watch test_scripts test_intake)
python3 routes/accounting.py routes/evidence/room7.json.xz | cmp - routes/evidence/room7.json
~~~

Build the additional baseline with `python3 assemble_room.py "$D/base" "$D/baseline"`. Build the three ZIPs with `python3 routes/package.py "$D/web" /path/to/JOIN-1-96-TEST.tar.xz "$D/packages"` using the exact fixture in the runbook. The Website and Mirror packages contain the frozen seven-block proof. The external archive digest and local preview digest must be checked separately. The preview has no public capability.

## Packaged browser · second pass to block 13

[Clean restart and quorum observations](restart13.txt) · [client and gateway observations](payments13.txt) · [six transfers and exact account deltas](room13.json) · [53 signer-free public objects](room13.json.xz)

The second pass used the packaged browser manifest fd2af96284cb27fa888d6cb5aa7851a2bbd0acf570996217a9f61a7ee1c036b9 and the original authenticated controller. A stopped after #9. Fresh French and English Chromium contexts read #9. The second drain took place at #10. During the pause, the wallet showed the original transfer ID and a duplicate HTTP submission received 503. Once the three original seats agreed on the tip, block 11 debited 14, credited 5 and collected 9 exactly once. The English desktop transfer reached 13. Its repeat returned known. All seats drained at 13. The clean checkpoint authenticated and its public projection was byte-identical to the file captured before shutdown.

From continuous, run the following to compare the first seven blocks, every settlement, nonce, whole account map and tip. Use the independently recorded TEST pins and roots. Neither the historical proof nor these temporary directory keys can resume signing.

~~~sh
echo '578e1cf475e28dc163f4f0f69fffdf901dfc947d5b6a819e20631e991703e615  routes/evidence/room13.json.xz' | sha256sum -c -
python3 routes/accounting.py routes/evidence/room13.json.xz | cmp - routes/evidence/room13.json
~~~
