# Community TEST 00001 · payment evidence review

**Experimental TEST. Private disposable rehearsal only.** No deployment authority. The sample has its own temporary chain, generated public policies and trust pins. Never import it into an operating network. All amounts are valueless TEST.

## Review offline

Obtain the archive digest and build digest independently from #188. Inspect the verifier source before executing. Use a clean Linux x86-64 directory, CPython 3.12.16 with zlib 1.4, OpenSSL 3.5.10 and libsodium. No pip installation is needed for replay. From the extracted evidence directory run

```sh
python3 -ISB verify.py "$TRUSTED_BUILD_SHA256"
python3 -ISB negative.py
python3 -ISB audit/test_review.py
```

The first command checks the externally pinned canonical JSON, file inventory, Git trees, Python modules, recompressed core, diff, runtime profiles and disposable configuration binding. It runs a separate verifier against the original #190 sources. It validates each checkpoint at issuance, signed phase proofs, native certificates, transactions, execution roots, fees and supply. It compares the browser result, all three account maps and the final tip. Historical replay does not establish current freshness. The second command mutates the chain, receipt, quorum and signature. The third covers runtime, module, profile, key and pin substitutions. Any changed release input requires a new review and affected reruns.

## Source and execution

* [Unsigned #190 decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7708775740) and [qualification](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7708756604) identify f1451c5747db481977bc0b1bf2aac89130108ad7, tree aec0f1238818588b9dffd60c5611fb7d378798bd. No superseding signed correction was established.
* [Integrated #263](https://github.com/MontrealAI/CRYPTOGENESIS/commit/9ca55009a0a94fe0b9034d8ab0bff9ed9008e3b3) is the TEST source snapshot, tree 8d23a43e1c8511b8a3909feac4ae649a10df00a9. The independent driver is pinned separately. B2 is a signer-free networking package outside the settlement path.
* In a full checkout compare each commit with git rev-parse COMMIT^{tree}. Generate the complete patch with git diff --binary f1451c5747db481977bc0b1bf2aac89130108ad7 9ca55009a0a94fe0b9034d8ab0bff9ed9008e3b3. diff.json lists path, old and new mode/blob pairs for every change. core.patch covers all 14 changed Python modules in the 770-module bundle. The two desktop omissions are explicit in source.py. Python files in the P1 runtime subset match the corresponding bundled blobs. The smaller observer distribution alone cannot rebuild the complete browser ZIP.
* Rebuild core.zip from the integrated checkout via research/genesis_test/join/native/bundle.py with the full checkout root. Its original e555d866a85fbebf918fcf0761ec62bbf0dba388 Python inventory also matches. In that directory the lockfile, packages.py and esbuild command in README.md specify the browser dependencies. The downloaded worker files and Pyodide assets are pinned. Independent npm, Pyodide, Chromium and system toolchain rebuilds remain outstanding.
* Browser runtime.js launches worker.js. Pyodide loads port.py and field.py. Reader.send creates the native envelope, signed using Noble ML-DSA-65 and SLH-DSA-SHA2-128f. Operator.admit calls Seat.start and TransferQueue.admit. LiveNode starts sustained rounds. Seat.step exchanges progress, then verifies and commits via StandardNativeStore. Witnesses authenticate the tip. Separate clean browser workers use payment_receipt, replay, verify_certified and browser_settlement. The independent driver imports the baseline ledger and verifier directly without the browser adapter. Both paths share native algorithms.

## What changed and what this covers

| Area | Necessity, risk and measured scope |
|---|---|
| Network | An isolated JOIN native private TEST identity prevents reuse of the operational network. Checkpoints and chain are pinned within the harness. A wrong chain is refused. No externally authenticated field anchor exists. |
| Money | Sponsor 9,799, Alice and Bob 100 each, recipient 1, fees 0. A bootstrap transfer of 1 costs 9. Registration grants 100 and costs 14. Payment of 7 costs 9. Each height conserves 10,000. No faucet abuse or financial issuance claim. |
| Validators | Four disposable seat processes, three active voters, seat D catches up, two of three history witnesses and four governance policies. One controller owns the lab. Insufficient certificates fail. No independent custody or live succession. |
| Transport | Parent-mediated native frames replace the field transport to isolate execution. Browser requests are fulfilled locally. No inference about discovery, signed GossipSub, relay failover, IPFS recovery or AWS withdrawal. |
| Wallet | Clean Chromium workers sign, recover public history and verify the receipt. Browser cryptography uses JS in place of OpenSSL primitives. Cross-provider checks passed for this trace only. No phone, complete UI or wallet-secret recovery. |
| Consensus and execution | StandardNativeLedger inherits Ledger with standard PQ authorization suites. Sustained peer and unified finality files match #190. ledger.py adds opening_continuity checks at construction and transition. This Genesis excludes those options. Original replay agrees at all three heights. Other profiles remain unqualified. |
| Authority and continuity | Changes span chartered rules, ATOMIC, founder and panel procedures, continuity state, Genesis admission and financial exclusion. They add opening review, dispute handling and certified time constraints. Controller and STELLAR readers also change. Those paths can affect authority or admissibility and require separate review. No schedule is exercised here. |
| Recovery | Each store and queue closes and reopens with keys still in memory. Cold verifier and clean browser recover the same public history. The test does not restore validator custody after process loss. Future upgrades must bind prior and successor digests, authorized activation height and certified head, then replay balances, obligations and receipts on the existing chain before and after activation. |

## Reproduce a disposable run

Use a separate scratch copy with the pinned P1 archive extracted to NODE-P1, the included web and audit directories, the exact Chromium executable named chromium and Playwright 1.62.0. Authenticate all dependencies first. Use an isolated local account. No real keys or infrastructure. Run python3 -B audit/trial.py NEW_OUTPUT runtime.json TRUSTED_RUNTIME_SHA256. The digest is supplied independently. The harness always creates fresh disposable policies, commits the profile locally and checks all four process inventories before the first block, after settlement and after reopening. Results, signatures and times vary. Never substitute the lab binding for Founder approval.

Measurements hash /proc/self/exe, imported module files, executable mappings and explicitly executed adapter sources. OpenSSL CLI and linked libraries are pinned on disk separately. They are self-reports checked against local files, not remote attestation or immutable-memory proof. A signature identifies a key. The trusted operator, host, harness, system libraries and initial pins remain assumptions. Times include local orchestration. Certification includes witness and catch-up work. Browser time starts before signing and ends after a fresh worker verifies.

## Decision boundary

Genesis HOLD. Require a separately authenticated final roster and policies, exact native Genesis, chain and witness anchors, publisher provenance, preflight integrated into the actual validator service and exact-build qualification. Bind the canonical build digest alongside the native Genesis digest in the authenticated approval record. No new native field is assumed. Public opening HOLD until approved independent operators demonstrate fresh browser settlement, durable restart, recovery through a replacement entrance and a second payment after withdrawal. Keep AWS signer-free and preserve the existing Debian history. Decisions belong in #184 and evidence in #188.
