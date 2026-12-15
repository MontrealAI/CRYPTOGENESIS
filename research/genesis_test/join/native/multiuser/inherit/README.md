# JOIN-1 · Browser continuity laboratory

**HOLD · Private, valueless TEST.** No public enrollment, persistent chain or recovery authority. All roles in this directory are run by one controller. Keep the original hosted histories separate. Never serve the laboratory build to the public. It includes disposable test roles.

**En attente · Essai privé sans valeur.** Aucun accès public. Les portefeuilles, les soldes et les autorités de cet essai sont temporaires. Ne communiquez jamais votre code ni votre phrase secrète.

Start from the [pinned native build](../../README.md). Reproduce web/core.zip, web/py and web/pq.js as instructed there. The build verifies the exact phone2 base before making an independent copy. Use Python 3.12.16, OpenSSL 3.5, Linux x86-64 with libseccomp, Wasmtime 51.0.0 installed in the virtual environment (also importable under Python -I), aiohttp 3.14.5, Playwright 1.62 and a local Chromium binary. Select an empty destination outside the checkout. No keys or backups belong in the output directory.

```sh
# From this directory with the virtual environment active
export PYTHONPATH="$PWD/../../../../../..:$PWD/../../web"
export CHROMIUM=/absolute/path/to/chromium
python scenario.py /tmp/join-full
python audit.py /tmp/join-full
```

The shorter trial.py runs a separate eleven-block control. Use the existing ../candidate/offline.py verify on its trial.json. The legacy verifier labels its output native_only because it is a native reader. The generating process here is Chromium.

## Runtime boundary

strict.py is an experimental browser port applied to the digest-checked, unpacked worker copy. It changes engine construction and replaces the strict Linux process request with a local, import-free WebAssembly instance. It retains native proposal, fee, authorization, installation, execution effect checks, accounting, certification and replay. The source archive itself is unchanged. This is a different implementation and a **partial** one. It does not provide a general Wasmtime engine or Linux isolation inside a browser.

Only a single exact binary layout with five i64 parameters, two aliases for the same function, no imports and a bounded expression is admitted locally. The decoder restricts loads to local parameters and single-byte signed constants. It allows add, subtract, multiply and three bitwise operations. The entry fuel and return debit are experimental for this straight-line case. Only the tested vectors have evidence. Programs outside the decoder stop execution with WorkerUnavailable, including otherwise valid contracts. Unavailable workers must abstain. Never convert this into a charge, invalid block vote, successful no-op or contract revert. This gap alone precludes community admission.

The read-only developer call is preview(action, terms) on an initialized wallet worker. For example, pass job_commission and complete native terms. The return value contains the exact intent and simulated receipt for the verified head. Use a separate disposable reader for negative cases. The laboratory sponsor signs its own contract calls. Validator, governor and witness credentials are never needed to verify historical data.

## Results and handoff

[Capability register](CAPABILITIES.md) · [Operator runbook](RUNBOOK.md) · [18-block evidence](evidence/comparison.json) · [19-block candidate](evidence/registry/comparison.json)

**Use the 19-block registry profile for further private rehearsal.** It combines staged Compute and Commerce with separately reviewed future application storage growth. Its exact synthetic genesis is in the read-only archive. The [public anchor](evidence/registry/anchor.json) pins that rehearsal alone. Use the original 18-block kit by leaving JOIN_REGISTRY unset. No changes have been applied to any prior genesis.

| Height | Observed on both histories |
|---|---|
| 1–5 | Bootstrap transfer, sponsored grant, 7 TEST payment during a pending grant, second grant, 5 TEST between guests. Encrypted backup restored the sender at 70 TEST and nonce 2 in a fresh Chromium profile. |
| 6–8 | Stage proof and governor quorum activate Compute. Sponsor escrows 40 TEST. Worker submits a reconciliation of the first five certified blocks. |
| 9–12 | Validator replacement, journal reopen and Commerce activation, reviewer verdict, sponsor acceptance. The escrow stays at 40. |
| 13–15 | After a partial-quorum delay the worker settles once, a second seat is replaced and a new payment finalizes. |
| 16–17 | Deploy and invoke the same strict addition module. 8 + 9 returns 17. |
| 18–19 | The base history ends with a payment at 18. The registry variant grows application storage from 80 to 81 pages at 18 under existing authority and pays at 19. |

The 19-block artifact has 154 TEST in total fees, 10,000 TEST conserved and a minimum of three dual-family votes. The sponsor, worker, reviewer and arbiter have distinct policies. One council worker holds the simulated governors, stage and component reviewers, and checkpoint authority. There is no independent approval claim. The deliverable verifies two distinct grants, 12 TEST sent by guests and 55 TEST in fees through h5. recover.py checks the exact specification, evidence and verdict against the real signed prefix.

```sh
# Same prerequisites and working directory as above. Do not reuse output paths.
export JOIN_REGISTRY=1
python recover.py /tmp/join-reader19
python audit.py /tmp/join-reader19
python cold.py /tmp/join-reader19 /tmp/join-store19
python halt.py /tmp/join-reader19
WEBKIT=1 python direct.py /tmp/join-reader19
# Only to commission a distinct disposable local run
python scenario.py /tmp/join-next-private
```

The cold proof test on the registry history pinned and rechecked 77 blocks and 12,039,210 bytes. The two cold receipt readers fetched 17 and 59 blocks. WebKit exchanged 625,473 bootstrap bytes directly and then reopened that history over raw HTTP after the peer disappeared. Chromium yielded no ICE candidates here. The wallet used WebSocket. This was a single Linux host. No physical Safari, cellular, sustained hosting, replicated administrative domains or live cold restart was observed.

### Preserved attempts

- [Earlier local archives](evidence/earlier.tar.xz) contain the eleven-block control and three-block failed overlap, along with their own manifests. The first browser launcher on this machine lacked an executable. Chromium 158.0.8127.0 then completed the control. Its original worker predates the current adapter cleanup. A comparison against the newer reader covers five extra cases. The first proposed negative vector was ill-typed even on native and was discarded as a comparator. The valid gap is the 54-byte module in comparison.json with local.get 2 and i64.clz.
- The first overlapping grant after a payment failed because the sponsor reconstructed a different expiry. The current shared lab verifies the originally signed expiry against the new head. No failed trial is joined to its successor.
- [18 blocks](evidence/browser18.tar.xz) and [19 blocks](evidence/registry19.tar.xz) retain only the synthetic public histories, public bootstrap and lab reports. The original phone2 kit, hosted evidence and failed Wasmtime attempt remain intact. The application produces new random keys on every rehearsal. Reproducible replay means reopening the supplied bytes. Fresh rehearsals will have different hashes.
- Both cold audits stopped a reader while replay was in progress and started a new one. The control does not establish interruption in the middle of a guest instruction, exclusive signer reactivation or recovery of an operating quorum. The Web Lock and policy checks only show duplicate local exclusion and refusal of an unauthorized fresh key.

### Exact test scope

The generated register enumerates the pinned ledger and Compute dispatch vocabulary and selected service paths. It tests for missing names. Browser entry names refer to worker commands or laboratory roles. Preview alone grants no authority. Qualification does not cover every off-chain SDK, CLI, policy permutation, resource limit or isolated instruction. Missing authorities, profile exclusions, untested operations and the browser runtime gap remain visible. No short-lived chain or operator credential is a substitute for a durable community service.
