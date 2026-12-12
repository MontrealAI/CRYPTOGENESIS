# Rotating TEST history

**GO for signer-free readback of the pinned seven-identity archive only. HOLD for scoring.** This is a new verification of an existing single-pool history. All timings, service placement and process observations in that history remain historical. No signer, benchmark, launcher or network endpoint is required by the reader.

## Replay

From this directory, use Python 3.12+, the existing verified runtime installation on `PYTHONPATH` and its OpenSSL 3.5+ provider. Set `SMOKE_ZIP` to the original smoke ZIP and `U3_HISTORY_NATIVE` to its unchanged extracted `smoke/native`. These commands assume the original pinned x86-64 provider.

```sh
set -eu
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
printf '%s  %s\n' 638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0 "$SMOKE_ZIP" | sha256sum -c -
printf '%s  %s\n' 95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" | sha256sum -c -
python3 -B history.py "$U3_HISTORY_NATIVE" 2dc98791e351b3d775481f142e2f943ce79a5e18f56c20ab08341a08a24ef833 7 | cmp - history.json
python3 -B -m unittest -v test_history
```

The archive records source `9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e`, tree `570e9654cee342a214a0eb1c9beb7fea059ccf9c`. Verify the installed runtime against `cryptogenesis_omega-1.1.0-py3-none-any.whl` with SHA-256 `db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc`. The caller supplies the trusted environment, archive and genesis pins. Pinning genesis alone cannot distinguish valid histories that share that genesis or authenticate an operator's timestamps. Compare the complete [reference output](history.json) for this fixture. Without `U3_HISTORY_NATIVE`, the test runner explicitly skips the installed-history controls.

## Evidence and bounds

| Readback | Result in this fixture |
|---|---|
| Certified chain | Heights 1–47. Twelve rotations, governed seat changes from 4 to 5 to 4 to 6 |
| Registry | Three admissions. Seven eligible during the common window, six after retirement |
| Participation | Seven synchronized worker PIDs per sample. All seven identities signed. Heights 15–44 have 174 assigned, 174 independently verified and 144 certificate-included application votes |
| Authority | The parent verifies the proposal, prevotes, precommits and final certificate. Every elected handoff uses the incoming quorum. Both ML-DSA-65 and SLH-DSA-SHA2-128f are required |
| Lifecycle | Parked worker report at 44, retirement preserving 102 TEST at 45, dual-key replacement at 46 and successor application signature at 47 |
| Accounting | 15 transfers, 3 sponsored accounts. Independent fee split credits 900 to validators. Final supply remains 1,000 TEST |
| Proof volume | 22,437,319 canonical wire bytes. The array starts at height one. It excludes filesystem allocation, indexes, duty files, replication and retransmission |
| Negative controls | Reject wrong genesis and count, a substituted roster with unchanged size, missing or displaced duties, a substituted vote, a missing family, insufficient quorum, missing handoff, absent or corrupt proof pages, duplicate members and worker substitution |

`verify_step` consumes a verified parent and a native seal. It delegates election, membership, signer policy and transition verification to the installed runtime and emits a per-height summary. `check_duty` verifies additional application votes against that same parent. An included signature is already evidence of performance. The transcript digest covers canonical summaries, certified tips and manifest roots, each followed by a newline. The common worker window requires stable membership. Enrollment and exit are allowed outside it. The expected count is only a final assertion against authenticated reservations. The reader never fabricates role names.

`replay_archive` is the compatibility reader for the managed single-pool payment and lifecycle export. It also compares the cold and parked observations against certified positions. These observations cannot prove actual device isolation, signing custody, provider failure or recovery timing. Rejecting an insufficient certificate is a verifier control. A live safe-halt experiment remains separate. Funded Jobs, pending obligations, cross-pool settlement, externally attested concurrency and complete durable retention require their own evidence before any promotion.
