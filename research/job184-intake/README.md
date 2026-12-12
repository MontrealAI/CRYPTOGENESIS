# #184 · Job placement, signer continuity and unarmed scale checks

Private valueless TEST. This is a supplementary read-only handoff. It contains no production inputs, signer files, stage ref or launch authority. Keep the [original evidence and instructions](../job184-followup/README.md) at `5e1be2a21b9eb9a0131aa3a812ead76d8e1d4600`. The same tree supplies the pinned clock and comparison definitions.

## 1. Codex Certification · host HOLD

On 12 December 2026 at 20:15 UTC the attached executor allowed affinity 7 and 8 and scheduler runtime/wait counters. Linux advertised different logical core IDs. It exposed neither the physical sibling lists nor the cgroup hierarchy and pressure counters. The four-second sample in local-telemetry.json estimates competing work from all busy ticks on both CPUs minus the observing process and its finished children. Includes interrupts and tick rounding. No reservation can be inferred. No new timed arm ran.

The capacity operator needs to confirm one exclusive C$0 allocation encompassing both cores and siblings, with matching physical topology throughout. Reserve the entire series through teardown and replay. The registered service windows alone sum to 4,896 seconds. Capture CPU pressure, CPU affinity, competing work and quota counters at the visible leaf and ancestors. A hidden physical mapping or an inaccessible limit needs host operator evidence. Keep the original controls, scheduled offers and the separate 750 ms inclusive and block clocks unchanged. Preserve the interruptions. Do not start new obligations before local signer and journal recovery is available.

```sh
d=research/job184-intake
(cd "$d" && sha256sum -c SHA256SUMS)
taskset -c 7,8 python -IB "$d/telemetry.py" > "$out/new-host.json"
```

The command samples only. Timings will vary. The original [order and observer](../job184-followup/README.md) still apply. Use telemetry.watch in place of observer.observe around the same clocks.arm.main() in the separately authorized private harness. Its arguments are clocks, ordinal, argv, placement_path and host_path. The final two paths must be fresh and private. It writes a durable before record prior to entering the observer. Retain a missing end record, drift, quota reset, throttling, unexpected interference or any incomplete output as unscored. A complete record does not itself prove a reservation or cleanliness. The observer must still reconcile native histories, signed payouts and cutoff, clocks, family-specific timings, journal commits, full CPU and cold replay. No code changes to the application.

## 2. Codex Integration · public signature checks PASS, continuity HOLD

The original immediate arm was busy2-A under Codex Certification. The executing process generated and held the keys locally. No durable outside signer custodian is evidenced. The original actor or operator cannot be inferred from a TEST role name. Follow the original B source `304aaefc90de33e44fb1e270525650c64135c997` in the private kit. The A and B arms use the same wheel.

| Private source location | Significance |
|---|---|
| scripts/scale_test/admission_run.py lines 493–505 and 570–581 | Disposable per-arm working directory and two original pools |
| scripts/scale_test/linked_cost.py lines 301–325 | Local journals, per-pool actor key generation, public genesis and initial rotations |
| scripts/scale_test/rehearsal_control.py lines 27–38 and qualification/federation_schedule.py lines 62–70 | Original fixture owns the validator and account keys |
| qualification/committee_rotation_campaign.py lines 120–128 | Generates role and owner keys in memory |
| scripts/scale_test/admission_run.py lines 93–142 and qualification/distributed_peer.py line 43 | Round-zero proposer, four voters, FULL synchronous SQLite stores and outbox |

The independent readback verifies each parent edge, signed governance or actor transaction, original outgoing committee quorum and both ML-DSA-65 and SLH-DSA-SHA2-128f on those signatures. It binds the exported Job commissions and submissions to the exact prior open cuts, and reservation decisions to the original recipient and source. Its totals exclude auxiliary proofs and private locks. It does not re-execute Wasm, reproduce missing round messages or replace the original state-machine replay. Use the pinned original 204-block [native audit](../job184-followup/README.md) for state, fees, entitlements and balances. The recovered archive order across slots was reconstructed, so only the per-chain sequence is original.

Use the 928-file old verifier as documented there. Set py, oldwheel, HISTORIES and a new out directory locally. The executor needs no private signer directory. The directory HISTORIES contains interrupted1.zip, interrupted2.zip and interrupted3.zip unchanged from the retained interruption bundle.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export MALLOC_ARENA_MAX=2
"$py" -IB "$d/authority.py" "$oldwheel" "$HISTORIES" > "$out/authority.json"
cmp "$out/authority.json" "$d/authority.json"
"$py" -IB "$d/test_intake.py" -v
```

Use authority.json to locate the six distinct chain IDs, certified heads, policy fingerprints, expected certified Job voter records and the two expected h42 sets. Public fingerprints are SHA-256 over the canonical policy, not a possession proof. The earlier stopped-store observations are [retained separately](../job184-followup/Local-observations.json). Neither the existence nor the contents of any surviving h42 store can be inferred from a deterministic assignment. The archive contains no such stores.

For any restart, the original local custodian must supply authenticated continuity against the original heads and both families for the required signer roles, all durable signer journals and sidecars including pending locks, original proposal bodies, and an exclusive fence over prior instances. Only the acceptance and evidence digests belong in the docket. Check each signed vote, application and body on the stopped original before making any restart decision. Never overwrite the h42 commitments with a new h42. No key, journal, fresh replacement chain or settlement is supplied here.

## 3. Runtime / Capacity · configuration PASS, scale HOLD

Run budget_path.py from an isolated clean checkout of `c30e888621191fe312f16ca5946ae9bcb33712b5`, tree `de01958857908c6a2985278fdb22ebeba4eb12d0`. Set ROOT to this evidence checkout and TEMPLATE to that exact unarmed checkout. Use pinned Python 3.12.16 and setuptools 84.2.1 with the existing provider. No workflow runs in this test.

```sh
set -eu
export SOURCE_DATE_EPOCH=1797021921 MALLOC_ARENA_MAX=2
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
cd "$TEMPLATE"
umask 022
python -IB -m pip wheel --no-index --no-build-isolation --no-deps -w "$out/dist" .
w=$(echo "$out"/dist/*.whl)
echo "db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc  $w" | sha256sum -c -
python -m venv "$out/env"
"$out/env/bin/python" -IB -m pip install --no-index --no-deps --no-compile "$w"
"$out/env/bin/python" -IB "$ROOT/research/job184-intake/budget_path.py" "$w" > "$out/budget-path.json"
cmp "$out/budget-path.json" "$ROOT/research/job184-intake/budget-path.json"
```

The test checks all 922 application files against source, wheel and isolated install. It uses the pinned installed.sh preflight prefix and the real read_budget.py in disposable directories. It records the expanded argument vector instead of invoking the profiler, then exercises the original installed parser with the campaign entry mocked. All requests, timings and resource values here are **synthetic fixtures only**. No host projection, booking or credit is inferred. The first diagnostic omitted the profiler working-directory argument from its decoder and stopped at “wrong entry”. The corrected test binds that path to the native directory, with no change to the template. Every case is repeated on a second host shape and seven shortages are tested for each N. No armed exact-request.json exists in the template.

For live qualification, Runtime / Capacity owns the sole dispatch and must first verify the actual 250 producer and independent replay, preserve any legacy work and ensure the old workflow ended. Use the predecessor's real footprint and elapsed costs with each new host, measured packaging, transport and separate restore and replay budgets. The synthetic fixtures cannot authorize a new rung. Preserve incumbent services and protected releases.

### Delivery integration

The unarmed delivery child `ea066470bfdc4327fbcacfcc621e6e353a5d40ea` uses the same application. Run the following separately on its clean checkout, with the isolated 922-file environment above. The script checks every byte of the wheel against the source and installation again.

```sh
cd "$DELIVERY"
"$out/env/bin/python" -IB "$ROOT/research/job184-intake/delivery_check.py" "$w" > "$out/delivery-check.json"
cmp "$out/delivery-check.json" "$ROOT/research/job184-intake/delivery-check.json"
```

This reproduces the two host shapes and seven resource refusals at each size. For the 256 fixture the expanded shell command must reach the installed argument parser only when all delivery budgets permit. An extra second beyond the producer or verifier allowance and a single missing staging byte each stop the test. Doubling the synthetic transfer size must increase pre-restore time and space, without charging those retained bytes a second time after materialization. The independent replay clock is checked at the boundary and one second over in both phases. These are synthetic limits tests using the registered fixture. They give no evidence about the duration or size of the active 250 campaign.
