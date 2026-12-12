# Flexible validator deployment · #184

**Valueless TEST only.** This is a local, preauthorized, round-zero research driver. It changes deployment and transport. It emits sustained seals for the existing native ledger, with no change to the protocol or protected sources. No release, financial activation, independent-site credit or substitution for the 10,000-active qualification.

See the [measured scorecard](SCORECARD.md), [replay instructions](#independent-replay) and [Ubuntu replication owner](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7659688346). Dotty owns physical dispatch. Run only in a reserved noncompeting slot. The controller takes the U4 exclusive workspace directory lock. Coordinate any launcher that does not take that lock separately.

## Trust boundary

The historical [U2 control](../ubuntu184/u2/native.py) starts a RemoteComponentNetwork with one TLS peer, state store and wallet per validator. The [pinned runtime](https://github.com/MontrealAI/CRYPTOGENESIS/tree/9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e/qualification) supplies the original rules.

| Stock responsibility | Split implementation | Independent check |
|---|---|---|
| LiveNode admission, RemoteComponentNode transport | [Single-use TEST projection](project.py), framed JSON and common public objects | Every Node re-executes the proposed transactions from its own parent, checking the body, state root, roster and anchor |
| StandardNativeLedger, Routes, verify_certified, ComponentCrypto | One ledger and proof cache per [Node](service.py) process | Every node independently replays committed seals and durably indexes each seal hash and tip. Restart reads the local index from genesis |
| Peer.consensus, leader, proof, apply | [Arm](run.py) schedules one native round at a time, using the parent committee and rotating which exact quorum enters the seal | Signers check the authorized commitment, height, node ticket, proposer, preceding phase proof, role and both families. Validators outside the certificate still perform all assigned duties |
| Peer.send, Peer.cast, _Signer.vote, Store.vote | Per-role Journal with exclusive creation, file lock, FULL synchronous SQLite and commit before reply | Signers generate ML-DSA-65 and SLH-DSA-SHA2-128f keys in their own process. An identical current retry returns the committed signature. Stale, conflicting, out-of-turn and skipped requests fail |
| Outbox, voting table and application certificate | Complete decision inventory plus every signature, including non-inclusions | The [cold reader](verify.py) recreates each certificate, authenticates extra packets and reconciles the journals, roles, exact balances, fees, payout or refund, supply and escrow |

The original implementation keeps some votes in a separate table. The split export takes all phases directly from per-validator decisions. The Ubuntu launcher pins the two original inventories and cold-replays the existing integrated 25-peer payment control without relaunching it. The new 25-node arm uses the same split driver as the other two layouts, isolating replication within that driver.

The trusted local coordinator fixes the authorized script before service, relays proofs and issues liveness secrets. It holds no validator private keys. Node tickets use a local symmetric secret and cannot produce a consensus signature. Signers check candidate digests against the approved script, verify predecessor proofs and sign native messages. Rotating setup approvals use a separate domain, journal and setup-only API. No general message signing endpoint exists.

**Boundaries.** The supervisor and OS are trusted. The coordinator and public seal store are common availability dependencies. Multiple roles in one signer process share its failure and compromise domain. This experiment provides process separation, with no HSM assurance, remote custody, general live transaction intake, timeout-round liveness or protection against a compromised host. Projected future work never earns qualification credit. The initial projection stages application signatures during setup, so only same-driver comparisons isolate replication cost.

The fault arm stops the smallest suffix of nodes that breaks quorum after funding at height 2. It tests missing routes and partial prevotes, restores terminated nodes from their own history, reconnects a signer on a fresh channel and reopens its journal. It retries a precommit, probes conflicting and stale requests, then finishes the obligation and the later refund. The per-node loss figure comes from withholding the corresponding ticket from each assigned role. Only the combined quorum-breaking loss is a process-kill test. The driver waits for complete participation. It makes no claim of continued service during a smaller outage.

Signer keys are ephemeral. A dead signer process or power failure mid-arm leaves an incomplete attempt for reconciliation. Reconnection to a live signer and restart **between** verified arms are the supported recovery cases. A failed attempt cannot automatically resume under a different identity.

## Exact build

Use the research commit linked in #184. The engine is a second checkout of the same repository at the U2 runtime pin. The older engine at the harness root is incompatible with the rotating fixture. Use Linux, Python 3.12.16, Wasmtime 51.0.0 and the existing U2 provider. The Python inventory, helpers, producer and provider are bound in each receipt.

| Input | Pin |
|---|---|
| Harness parent | `87cd94b800d0142de8ce669c5e1b89a9b1e04a9b` |
| Engine | `9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e` |
| Engine Python inventory | `192f2f3159fe49fa01e2ff5818e426a7c0354a10bb48c7d8105364a3f5f9a169` |
| Original U2 wheel for Ubuntu | `db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc` |
| libcrypto.so.3 | `95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab` |
| Split producer | `d0fdc214fa1bffd718917120619c93ce77c9956a666f00bed3b2a90dbaca98e5` |
| Controller and export revision | `a2804bcee8f64b6287204720e9310d96c8bc8fe0` |

## One Ubuntu launch

Dotty exports the approved U4 directory as `APPROVED_SSD_WORKSPACE` and the absolute second checkout as `FLEX_ENGINE`. Keep the existing venv, runtime.whl, libcrypto.so.3 and u2 inventories in place. From this directory run

```bash
bash operator
```

This verifies the source inventory and requests a transient private-network systemd unit under the owner account with no swap. It leaves two physical cores free, selects 70% of available RAM on first launch and pins the allowance for repeats. Preflight checks the direct non-archive SSD, memory, disk growth, CPU pressure, signer count and scope. Each arm measures fresh headroom, reserves 20% of available RAM and 10% of storage and counts RAM-backed storage against memory. Forecasts incorporate observed RAM and disk, including the worse of two consecutive rotating measurements. No 320 MiB proof reservation. A capacity hold earns zero participation credit.

Monitor with `systemctl status sovereign-flex184.service`. Create `STOP` inside the approved workspace for a clean stop request. Mid-arm stops leave incomplete evidence. Preserve failures. Reissue the same launch after resolving a preflight hold and clearing any requested stop. The controller rechecks preceding signed receipts, meter digests, build, CPU set and chain history before advancing. Mid-arm interruptions require reconciliation before a new series.

The physical series begins with three 25-role recovery drills and nine short paired runs. It then runs the U4 payment, funded Job and refund offers, each with a 64 s smoke and three 256 s fresh repeats, up to 300 s of drain. The main comparison holds signer processes at 25. A companion varies signer processes with replicas at 1 and 5 and reuses the 25 arm. It never starts Ethereum. Before pairing Dotty's independent results, compare offer digest, workload, builds, CPUs, memory allowance, measurement window, active count, node count, signer mapping, background load and finality definition. Mismatched results remain unscored.

Beyond 25 the Ubuntu sequence uses the existing governed single-pool coverage adapter, four founders, rotating committees of at most five and one signer process per identity. It repeats all three replica counts, serially doubling after 64, including 128, 256, 512, 1,024 and 2,048. Each tested profile is subject to its real engine bounds. Admission, entropy, handoff and working signatures are verified separately. A registered role earns activity credit only after a verified service duty. Remaining coverage rotations stay in the service-and-drain denominator.

## Independent replay

Use the same engine and provider pins. Export `PYTHON` as the isolated Python executable, `FLEX_ENGINE` as the pinned engine checkout and `CRYPTOGENESIS_BUNDLED_LIBCRYPTO` as the provider path. The reader needs only public evidence. Use an independently supplied digest from the scorecard.

```bash
sha256sum -c SHA256SUMS
"$PYTHON" -I -B checks.py
"$PYTHON" -I -B receipts.py "$ZIP" --sha256 "$ARCHIVE_SHA256"
```

The ZIP reader accepts exactly the allowed members and reconstructs one arm at a time. A fresh process runs the independent verifier against each inventory and compares the full report. For individual arm verification, place only launch.json, blocks.jsonl and finish.json in the public directory. Keep result.json alongside that directory.

```bash
"$PYTHON" -I -B verify.py "$PUBLIC_ARM" --receipt "$EXTERNAL_DIGEST"
"$PYTHON" -I -B checks.py "$FIVE_NODE_FAULT_PUBLIC_ARM"
```

To reproduce the engineering batch under reserved CPU affinity, use a private owner-only directory. For the published replacement run the affinity mask was 0–6. The explicit signer process count follows the measured 64-worker configuration. Raising or omitting the checkpoint continues under the pinned plan. The physical plan has no such checkpoint.

```bash
"$PYTHON" -I -B batch.py lab "$PRIVATE_EMPTY_DIR" --pool 64 --through 256
"$PYTHON" -I -B receipts.py "$NEW_ARCHIVE" --export "$PRIVATE_EMPTY_DIR/flex-lab" --arms 0 1 2
```

Only export verified public records. Never publish work directories, TLS material, SQLite files, operator paths or private logs.

For a single custom development cell use `batch.py lab "$PRIVATE_EMPTY_DIR" --layout placement.json`. Generate the JSON with `common.placement(n, nodes, workers, committee)` and edit each role's zero-based [node, signer worker] pair or each process's operator and site fields. Every declared process must be used. Labels describe operator intent. Local execution admits exactly one site. Uneven assignments and independent signer placement are supported. The all-voting component profile retains the native limit of 49. Larger populations require rotating committees. The driver never creates fictitious sites or independent operators.

