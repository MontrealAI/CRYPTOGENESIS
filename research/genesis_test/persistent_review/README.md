# SOVEREIGN Ω v3.3.3 | isolated persistent validator trial

**Local qualification only.** Four validator processes were killed and restarted three times during a disposable browser payment. The standalone AWS package is outside this test. The Community chain has no approval or deployment in this record.

## Verify independently

Check the downloaded ZIP SHA-256 and obtain the separate review-manifest digest from the #188 entry. Work in a clean extraction with CPython 3.12.16, zlib 1.4, OpenSSL 3.5.10 and libsodium. Inspect the scripts before running. From the directory containing manifest.json run

```sh
python3 -ISB verify.py "$TRUSTED_MANIFEST_SHA256"
```

The verifier checks every archive input, reconstructs two Git trees from the inventories, hashes the original files and the integrated comparisons, rebuilds the browser ZIP, verifies the measured modules and checks all five records per validator. It then runs a separate replay using the #190 ledger, native certificate checks, checkpoint policy and OpenSSL CLI. The service used the #190 OpenSSL memory provider. The browser used Pyodide and Noble. The verifier checks every transition, inclusion, balances, supply and receipt. Historical verification uses checkpoint issuance time. Four deliberate corruptions must fail. No signer, private key, browser installation or network connection is needed for replay.

## Source decision

Original #190 commit f1451c5747db481977bc0b1bf2aac89130108ad7, tree aec0f1238818588b9dffd60c5611fb7d378798bd.

Integrated adapter reference 9ca55009a0a94fe0b9034d8ab0bff9ed9008e3b3, tree 8d23a43e1c8511b8a3909feac4ae649a10df00a9.

The integrated sources are behaviorally different. This trial selects original bytes for every packaged Python module in both environments. The 14 alternatives in integrated/ are comparison inputs only. Each old and new Git blob and the selected SHA-256 are in candidate/selection.json. In a separate trusted checkout verify both commit-to-tree links with git rev-parse COMMIT^{tree}. The 770-module selection retains the existing two desktop-only omissions. The browser adapter comes from the integrated commit with a single worker digest substitution. The validator adapter and measurement tools are separately pinned. Preserve the later opening and financial safeguards on their own branch. This isolated build is unsuitable for Financial Genesis or governance activation.

| Module | Material change excluded from this candidate |
|---|---|
| atomic_continuity | Amendment and initialization logic |
| chartered_procedure | Admission configuration |
| chartered_test | Scheduling, reviewers, pauses and amendments |
| continuity_machine | Transition checks and evaluation |
| financial_gate | Explicit opening-review refusal |
| founder_authority | Panel action constraints |
| founder_continuity | Dispute adjudication, recovery and scheduling |
| genesis_ceremony | Genesis preparation |
| ledger | Opening profile validation and conditional execution |
| panel_recovery_test | Opening validation and panel decisions |
| chartered_controller | Host production and segment verification |
| founding_bootstrap | Enrollment options for opening and time |
| stellar_domain_reader | Additional approved interpreter inventories |
| stellar_state_wave_source | Additional source profiles |

Only ledger, founder_continuity and financial_gate among these 14 appear in the validator import measurements. Import does not establish branch execution. The evidence for the remaining modules is byte identity. No claim that every governance behavior was exercised.

## Recovery evidence

The four seat services use isolated working directories, private locks, native signing wallets, the ledger store, pending queue and sustained-round journals. At each boundary the driver waits for SIGKILL exit status on all four processes before starting replacements. There is no INIT fallback on restore. The validator checks its public binding, checkpoint, retained floor, keys and database. The grant precedes the first restart. The second occurs after payment admission but before frame exchange. The third follows finality. Three active seats recover the original queued ID and the fourth catches up. A clean recipient worker retrieves the same receipt. All four journals end without a pending payment.

The clean Chromium worker created a 7 TEST transfer, charged 9, leaving 84 of the sender's 100. The recipient moves from 2 to 9 and the collector from 23 to 32. Supply stays 10,000. Browser timing includes the deliberate pending crash. See results/browser.json and results/history.json. Refusal tests cover duplicate service, wrong runtime, identity or profile, prior checkpoint, altered ledger source, missing wallet and missing queue. A separate replay rejects altered chain, receipt, quorum and signature.

## Rebuild and repeat

Use a scratch copy of candidate/ on the matching Linux x86-64 environment. build.py reconstructs core.zip and the worker from pinned originals. guard.py regenerates the inventory for comparison only. Authenticate the runtime pin separately before use. Run with Playwright 1.62.0 and the pinned Chromium 158.0.8127.0 executable.

```sh
python3 -ISB build.py
python3 -B trial.py /tmp/new-test-results 121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45 /absolute/path/to/chromium
```

The driver creates disposable keys in private temporary directories and deletes them on ordinary exit. Never supply live signing material. The generated test wallet is a native mode-0600 file without at-rest encryption. Use an isolated encrypted or memory-backed scratch area. The test uses a local controller and pipes, no network listener. During the experiment storage was tmpfs. Recoverability after a machine reboot, power loss or coordinated rollback of all files is unproven. Restarts require the trusted controller's profile, binding and current checkpoint. The controller, witnesses, sponsor and browser survived the validator restarts. This is no substitute for independent operators, external custody, live networking, a service manager and trusted host measurements. The self-reported file hashes cannot prove remote execution.

Decisions and field commitments belong in #184. Verification records belong in #188.
