# JOIN-1 · Multi-user TEST / Essai multiutilisateur

Team-operated desktop evidence and signer-free replay. **Temporary balances only.** The live addresses, room, real participant information and operational secrets are intentionally excluded. A receipt identifies a historical event. Its CID proves content, while the separately trusted chain and witness pins plus native replay prove inclusion. The bundle cannot establish today's live head.

**Essai temporaire sans valeur monétaire.** Les essais sur ordinateur, la vérification hors ligne et la qualification indépendante sont distincts. Les soldes ne sont pas durables. Ne renvoyez pas un paiement en attente. Vérifiez son identifiant d’origine. La récupération d’un reçu ne rétablit pas les clés.

## Reproduce the evidence

Use the parent directory's instructions to prepare the native TEST port from the pinned native checkout, through the step that extracts web/core.zip into run-ref. Use Python 3.12 with OpenSSL 3.5 and the two PQ families. For the offline Job control use the native package's pinned Wasmtime 51.0.0. The payment verification path needs no Wasmtime. From the parent native directory run these commands.

```sh
export PYTHONPATH="$PWD/run-ref:$PWD/web"
(cd multiuser && sha256sum -c SHA256SUMS)
python3 -B multiuser/verify.py --payments
python3 -B multiuser/verify.py
(cd multiuser && python3 -B rebuild.py ../web)
(cd multiuser/phone2 && python3 -B rebuild.py ../../web)
```

Authenticate this branch commit and compare the pins in #188 first. The package holds synthetic QA histories only. The verification commands require no account, service, validator, key, or network. They never sign or submit. Reconstruct the raw directory from the matching folder in proofs.zip for single-receipt inspection. Use overlap for this example.

```sh
python3 -m zipfile -e multiuser/proofs.zip proof-data
python3 -B multiuser/inspect_chain.py proof-data/overlap \
  bafkreig5atsi4k5y7f7f26me3iz3rjyvlchzuvvlk2pmk3sc66hq2vddcq \
  multiuser/phone2/bootstrap.json \
  --transaction 9c709339f01fea29a4923a2d9051f2c7eb361b6dd68562f6a82ffe1d6789a241
```

The two bootstrap files hold public trust anchors recorded at commissioning. The two verified.json files contain the expected head, fees, transaction IDs, native settlement commitments and raw receipt CIDs. The online proof provider has an expiry. Retention in this repository permits historical verification only. Network path, timing, browser interruption and who operated a device are observations beyond the signed ledger.

## What ran on 15 December 2026

- Native source e555d866a85fbebf918fcf0761ec62bbf0dba388, browser base 478a7e3c88900bf33c8a90fe094b4ac6b45ddcc8. Both runs used pq-only-valueless-v1, standard-dual-pq-rounds-v2, ML-DSA-65 and SLH-DSA-SHA2-128f. The unchanged core.zip SHA-256 is 61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd. The hosted operator's original pq.js SHA-256 is 8890b03cb783a349e86d1eea02dea89fc3ea7370abc3de0515eff055971befc8. Only the participant bundle accepts the chain-bound per-family recovery seed, SHA-256 be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f. No verification primitive changed. Rebuilds check every entry of the respective app manifest.
- One test operator, four separate Chromium validator contexts, three witness contexts and a browser grant signer. The browser workers perform native admission, consensus, execution, signatures, checkpoint attestations and verification. The operator supervisor runs lifecycle and forwards submitted envelopes to the browser mesh. Publication runs separately from polling. The hosted WebSocket path relays signed submissions and status. No direct field path was tested. An operator or relay outage halts live service. No native live signer or ledger server. Both hosted services share one administrative owner. Helia 7.2.1 and a separate backing store retain CID-checked raw data for the session. No independent provider availability claim.
- Prior desktop run, app bafkreibvjxvcjjp5xq4blpboea5g5ue5bzr72qnrxxsmceu7c5yfp2bwze, temporary genesis SHA-256 12c7ca97fc91dcb94e7f31a1324531c408e01e18b62d791c14a2f2dde28ebdd9. Gateway 5eeadb9cbb55a7aacef81776a2bb58943ead6c9d then receipt launcher f4b8f9e79677b82f3e3bc6510900e75e2f26891a. Three grants then 5, 7, 3 TEST. Two confirmations needed a recheck. The shared launcher initially failed, then reopened EN and FR. Both local proof stores off at height 6, 20 raw blocks and 3,629,736 bytes. A 4 TEST payment remained pending below quorum then settled after the two seats returned. Height 8 retained. The last operator sample preceded the promised end. Full-window availability was not established.
- Overlap desktop run, app bafkreie2injtcav3ema4m6vmscensgi7ma23ua2pwdv2kzhuohy3rafzbi, 19,348,420 app bytes. Temporary genesis SHA-256 5ce3317c88104422c38b373926c22ea60e894c5076def82b38f805a590047b6a. Gateway 41488c2c10c079fb3ab754fe365ddddce6eb4f2d, transport 2e6ed154502132742ef7212b2ded269fca085fab, proof 7e1de5fb80156049db2361141dc16479c917fbef. Launchers 026ff79654a13d10f3e98199e11d3debbe52300a and e80c01e3506d7de93bd4da90dc3787c6cbbde26d failed on app storage quota in all three tabs. The selected service worker can instead retrieve pinned app chunks on demand and check each CID and file SHA-256. Wallet writes still require storage. Three tabs shared a desktop browser profile with distinct QA wallet slots. The test used browser-bound delivery of the same invitation format. This is not physical Safari testing.
- Both originally observed overlap crashes remain unresolved at the root-cause level. The existing launcher interlock prevents a second copy in a directory. It does not guarantee resilience under device memory pressure. Peak sampled child RSS sums were 3,428 and 3,473 MiB respectively. Shared pages can be counted more than once. Neither figure measures a phone.
- Keep the earlier failed hosted session from #184 comment 7747076967. The synchronous wait for a stale claim timed out at 70 seconds and the session closed early at height 6. No height 7 settlement was observed on that history. The next attempt was interrupted before overlap. The later histories above are separate, ephemeral experiments.

## Overlap observations

Times below are seconds since supervisor start. After the height 2 grant, two distinct signed requests at sponsor nonce 2 were forwarded at 371.5. Both tabs left after acknowledgment. One request certified at 378.1 and published at 386.1. One unresolved request remained. The valid payment was forwarded at 416.1, certified at 421.9 and published at 430.4. Reload showed the original pending ID before verification. The balance fell from 100 to 84. The remaining claimant rejoined, verified the new head and submitted at nonce 3 at 451.5. It certified at 458.2 and published at 466.1. No nonce rule changed. Two funded wallets sent concurrently at 481.8. Their transfers certified at 488.0 and 501.7.

All three grants were unique, and three outgoing transfers moved 7, 5 and 3 TEST. Final balances were 89, 95 and 89, each at nonce one. The same four signed requests in phone2/identical.json returned their original responses. The verifier reconstructs those prefix CIDs and checks the original transaction bodies. Stale unfillable requests can remain in the bounded transport inbox. At height 7 one remained. The internal intake reads up to eight records and the client bounds history at 40 blocks. Larger cohorts require safe expiry or pagination and measured replay scaling.

Both operator-local proof readers returned 503 at 521.8. A fresh desktop tab in the same browser verified height 4 with three signatures using the share link, with no bundled receipt or local CAR. The separate service returned 14 CID-checked raw blocks at height 4 (2,435,099 bytes) and 23 at height 7 (4,182,035 bytes). The prior grant, transfer and signatures matched offline replay. This proves neither a physical host outage nor administrative independence.

## Recovery and durable-chain decision

The participant UI supports EN/FR, any existing eligible TEST address, fee/total review, activity and shared read-only receipts. Each wallet encrypts its seed locally using a non-extractable browser key. The private recovery code controls the wallet. A code saved while a payment is outstanding includes its ID for lookup. An older code cannot invent an unpublished pending ID. A lost key without a code is unrecoverable. A receipt restores public proof only. Never silently create a second payment.

The recovery harness created a fresh worker with the original test entropy held only by the test client. It recovered the same address before and after certification, verified the original transaction and made a second payment. All signing contexts then closed. A separate cold browser process verified the four blocks and 13 negative cases with the exact participant worker. This is a worker-level test, separate from device-level recovery from a typed code. The custody model deliberately cannot resume signer authority from the SQLite journals alone.

**Do not use either hosted genesis for persistent balances.** Native replay reports no active Compute configuration, no staged reviewer policy, no profile progression and no capability registry. Validator replacement is enabled. Native admission refuses a Job, further profile activation and capability admission on these histories. Do not edit the certified genesis or migrate temporary balances implicitly.

The candidate directory tests a distinct valueless genesis with strict v4 Compute, staged Compute and Commerce, separate stage keys, four governors and native validator replacement. A candidate browser run reconciled the seven-block desktop history, certified a transfer, then refused Compute activation at block 2. The call from profile_progression.activate through native.initialize and engine requires wasmtime 51.0.0, unavailable in Pyodide. No fallback engine was supplied. The attempt-1 hashes identify those bytes. A later harness correction moves journal reopening into admission. It does not change the missing runtime. No browser Compute PASS. A compatible execution engine or a separately governed and qualified runtime change is required. Keep the app fail-closed.

The offline native control used Wasmtime 51.0.0, different synthetic role keys and no external participants. A sponsor commissioned reconciliation of the hosted history. The worker and reviewer separately replayed it. Three grants, 15 sent and 78 in fees including registration and bootstrap matched. Heights 2 and 6 activated Compute and Commerce. A 40 TEST escrow stayed funded over replacement at 5 and Commerce activation at 6. Journals reopened during admission. Review, acceptance and settlement occurred at 7–9, a further replacement at 10 and payment at 11. Fees totalled 33 TEST on that control. The verifier checks conservation, one payout, refusal of a fresh second settlement, and exact commitments after cold replay. This is a native software control with one test controller, not a live browser upgrade or independent human review.

## Operator runbook

1. Keep test and durable lanes separate. Authenticate the selected app, dependency manifest, genesis, witness policy, initial checkpoint, provider retention, expiry and monitored residual window before admission. Requalify changed bytes. Keep the participant front door scoped, unlisted and revocable. Keep all write access and custody private.
2. Start only new disposable demo seats. Verify four distinct active contexts, three signatures, both PQ families, two witness endorsements, an account-free connection, live grant service and raw receipt retrieval before handoff. No emergency quorum reduction. Record sampled availability separately from user observations.
3. On interruption, query the original ID and replay certified history. Renew a grant only after authenticating absence and the new sponsor state. Preserve any unresolved signed intent. Suspend admission if a storage, signer, certificate or history check fails.
4. Before a persistent opening, demonstrate independent backup retention, authenticated restore to an empty reader, and monotonic exclusive signer continuity or already certified replacement. Halt if those controls fail. Never copy live authorities or promote an old browser profile. A cold reader can prove receipt history while live finality stays paused. A new certified transfer after complete shutdown is still required.
5. At expiry close the room and all disposable signers. Check denial and preserve only redacted evidence. Team-run tests do not authorize production, opening, real funds or the separate independent field exercise.

## Inspect other payments without a signing process

The reporting command takes an arbitrary raw block directory, content root and externally authenticated JOIN-1 anchor. It has no fixed recipient, amount, balance, transaction ID, order, or participant count. It checks receipt blocks, both signature families through native replay, and the selected anchor. A supplied trusted tip must match the actual final tip. The optional account filter shows a balance and nonce together with incoming and outgoing activity. Before/after columns are block boundaries. The default 64 MiB read budget is local and can be lowered or raised up to 256 MiB. This tool does not change the live wallet history limit.

```sh
python3 -B multiuser/payment_report.py "$RAW_DIRECTORY" "$ROOT_CID" "$TRUSTED_ANCHOR" --transaction "$ID" --trusted-tip "$TIP"
python3 -B multiuser/payment_report.py "$RAW_DIRECTORY" "$ROOT_CID" "$TRUSTED_ANCHOR" --account "$ADDRESS"
python3 -B multiuser/test_report.py
```

An ID missing at an earlier height is reported as unknown at that head. It can still finalize later. The report never recommends resending, infers current availability, or treats a provider as an authority. The reader covers native transfers and sponsored registration. It does not interpret Job settlement as a transfer.

## Returning to a retained chain

The offline continuity reader accepts a trusted bootstrap and a previous verified report. It requires that exact retained checkpoint inside every newer history. It rejects a different genesis, rollback, substituted witness policy, mismatched state or invalid certificate. History remains verifiable when the checkpoint is too old for a live client. The reader checks the current validity interval separately and never grants signing rights. It reports Compute as absent, staged or active based on replayed native rules, along with held ordinary Job escrow. It does not infer complete browser support from admission on a different runtime.

```sh
python3 -B multiuser/continuity.py "$RAW_DIRECTORY" "$ROOT_CID" "$TRUSTED_ANCHOR" > earlier.json
python3 -B multiuser/continuity.py "$RAW_DIRECTORY" "$LATER_CID" "$TRUSTED_ANCHOR" --prior-report earlier.json
python3 -B multiuser/test_continuity.py
```

For community operation retain a stable participant origin and chain identity separately from authentication lifetimes. Rotate short-lived sessions, browser-access grants and operator credentials independently. Route renewal must preserve the authenticated witness anchor, wallet origin, genesis and pending IDs. Keep a keyless history reader available during outages. Never place an expiring private invitation in a permanent directory. The TEST branch is engineering evidence only. No community URL or continuous service is commissioned.
