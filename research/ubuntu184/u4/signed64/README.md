# U4 · signed 64-role controls

**Physical 64 remains on HOLD.** These are private valueless TEST controls for [the unchanged runner](https://github.com/MontrealAI/CRYPTOGENESIS/commit/457d9c2d78bdaaef0b0039c6368c870f35126d71) and [plan](../plan.json). Keep the [physical deployment](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7671753731) on its own source and storage. No service, launch command, controller approval or receipt is created here.

## What the tests establish

[Installed suite](installed.log) · [Native readback](control.json) · [BLS boundary](links.json) · [Operator checks](launcher.json)

The installed suite ran on a Linux development host with CPython 3.12.16, the shared-proof wheel, the pinned OpenSSL provider and all 47 locked dependencies, including Wasmtime. It exercises agreement between full 25, rotating 25 and rotating 64 on payments, funded Jobs, pending escrow through recovery, settlement, cancellation and fee accounting. The signed collector must also reject six missing or substituted votes.

The additional [native test](control.py) stages each registered 64-role smoke schedule separately and signs fresh TEST histories with both signature families. The signing process creates no validator services. Endpoints, process numbers and status reports are fixtures. The test uses no benchmark pacing. Its one-CPU field and proof projection input are offline test inputs only. The physical runner retains its own measured allocations.

The test packages four signer-free files, discards the original directories, then launches a fresh reader on the ZIP. The reader verifies the archive hash, exact contents, certified transitions, assignments, signatures, account changes and escrow. It checks the terminal height, tip and balances against the signing side. Only the summary is retained. New TEST keys make each run's hashes different.

| Independent history | Outcomes | Certified heights | Service proposals | Per voting phase performed / assigned | Included per phase |
|---|---:|---:|---:|---:|---:|
| Payment | 34 | 184 | 60 | 297 / 297 | 237 |
| Funded Job | 1 | 155 | 31 | 152 / 152 | 121 |
| Refund | 1 | 152 | 28 | 137 / 137 | 109 |

The three voting phases are prevote, precommit and application. Each history includes 124 setup heights. The outgoing committee certifies each handoff. All 64 roles sign during the service portion with at most five seats at once. Each independent history conserves 900,000 TEST and closes escrow at zero.

**Why 34 payments are insufficient.** The test removes the final two certified events from a disposable restoration. Terminal replay rejects the incomplete history. The interruption reader confirms all 34 outcomes at height 182 and returns HOLD with dispatch and scoring disabled. This reproduces the decision condition in the [earlier Ubuntu readback](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7662880663). It does not reproduce that run's timing or diagnose the 23 late payments.

[Direct-link test](links.py) checks 128 BLS signatures by 64 distinct test keys on two synthetic checkpoint links. The quorum helper accepts 43 voters per link and rejects 42 or a missing link. Signatures fail against a different role or epoch. This test covers the signing domain, assignment and direct-link threshold. It does not exercise a client, full beacon history, execution receipts, or sync aggregates. The [earlier private Geth and Lighthouse payment transcript](../ethereum64.json) remains separate evidence. Fresh live Ethereum Job and refund qualification at 64 remains open.

[Launcher test](launcher.py) checks the pinned launcher and operator hashes. A temporary copy substitutes argument recording for the privileged invocation. The test checks all 20 service properties, the exact owner and payload, invalid inputs, private stop marker, refusal to overwrite it, and status reporting. Static syntax validation used systemd 257 and a harmless test executable. No sudo, unit launch, disconnect, cgroup accounting or physical stop was exercised.

## Reproduce offline

Use the pinned installed environment described in the [operator handoff](../README.md). Use an unprivileged development account and private temporary storage. Set PYTHON, CRYPTOGENESIS_BUNDLED_LIBCRYPTO and WHEEL to the local absolute paths. From this directory, run the following commands in Bash.

```bash
set -euo pipefail
umask 077
sha256sum --check SHA256SUMS
(cd .. && sha256sum --check MEASURED.sha256 && bash check)
"$PYTHON" -I -B validate.py
"$PYTHON" -I -B refuse.py
out=$(mktemp -d)
"$PYTHON" -I -B launcher.py > "$out/launcher.json"
"$PYTHON" -I -B links.py > "$out/links.json"
"$PYTHON" -I -B control.py "$WHEEL" > "$out/control.json"
"$PYTHON" -I -B validate.py "$out"
```

[Summary validation](validate.py) checks source bindings, the schedules and the expected service totals. Reproduction with fresh signatures requires the full sequence. No summary, offline replay, or process fixture can advance the ladder. All higher profiles remain unrun. Unequal stack counts remain **NOT COMPARABLE**.
