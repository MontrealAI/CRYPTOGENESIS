# Docket 184 · diagnostic handoff

Valueless TEST. This evidence branch changes no runtime, workflow or frozen document. The base is `55308317c71ebfbb98d6f47b6e15795c6cce6a3c`. All observations refer to the original inputs in `scripts/scale_test/receipts/tail-traces` unless specified. No fresh scored arm, chain restart or validator launch here.

## Reproduce the comparisons

From the checkout, on Python 3.12, use a new empty output path.

```sh
set -eu
d=research/job184-followup
(cd "$d" && sha256sum -c SHA256SUMS)
out=$(mktemp -d)
python -IB "$d/paired.py" "$out"
for f in matched-ns.csv diagnosis.json placement.json
do cmp "$out/$f" "$d/$f"
done
python -IB "$d/test_observer.py" -v
python -IB "$d/test_headroom.py" -v
```

The audit verifies the pinned inventory, original offers, limits, wheels, timing arithmetic and 3,376 stage identities against their original ticks. It joins 680 long B/D stage pairs by schedule, pool, wave, phase, height and ordered Job identifiers. It reports the original A immediate reference separately because A uses different certificate widths. All seven D misses have the same helper setting in B. The 38 pairs with different helper settings remain in the CSV. Durations there are ns. Each arm in diagnosis.json includes its original CPU, cold, receipt and backlog metrics. The 300 ms slice is a retrospective diagnostic. The absolute guard remains 750 ms on both the inclusive and block clocks. No credit derives from removing runnable time.

The CPU tick fractions span the entire observed child invocation, including setup and teardown. Busy is user + nice + system + IRQ + softirq divided by total through steal, excluding guest columns already counted. These are whole logical CPU observations. They cannot attribute a competing process, measure throttling, or prove a specific build caused the delay. Durations, nested cryptography, scheduler delay and overlapping work cannot be summed. Each median describes one column across the same seven affected certificates, selected by D misses. This is a paired description, not a causal estimate.

## Future placement trial · Codex Certification

The 36 arms in placement.json cover all four independent slot-to-CPU and slot-to-worker assignments. Each uses the original three long traces with A, B and D. For each trace, B and D run first relative to one another equally often within each physical CPU and within each lane assignment. Keep all 12 triples serial on one stable reserved machine. The design screens main effects. It does not identify every order interaction. Retain every adverse outcome. Never backfill a dropped trial. Preserve the primary and supplemental vetoes in the original registration, including separate short and concentrated schedules before any promotion.

The capacity holder owes a signed noncompetition and C$0 window covering warmup through cold readback and retained evidence. Use the same two CPUs 7 and 8, pinned dependencies and provider, matching resources, visible leaf and ancestor quota counters, exclusive local TEST custody, and an interrupted-history recovery arrangement before opening obligations. The restored local observation has no visible throttling counter. No reservation was evidenced. No live or independent-site claim.

The observer is a private harness adapter. It has no command to start a trial or access a signer. The TEST operator uses the unchanged private kit from the prior docket and its original two isolated installs. Substitute the following context only around the existing arm.main() call in a private driver that imports the original tail_clocks module as clocks. Keep its install and export calls, original argument vector (including the wheel and digest), all begin/end pins, same CPU mask, original resource checks and the original public verification. Use the 1-based ordinal from the flattened order, plus a fresh sidecar path. Record the private driver hash and reservation before measurement.

```python
clocks.install()
with observer.observe(clocks, ordinal, sys.argv, sidecar):
    clocks.arm.main()
clocks.export(Path(output) / "raw" / f"{profile}-{mode}")
```

The unmodified plan lists CPUs [7,8] as the allowed set. The adapter permutes these same CPU IDs for the two workers during service, including opposite-core helpers. The original slot, actor, keys, proof, fault and returned row order stay fixed. Each lane has one persistent worker. Capture the sidecar, original ticks, event log, archives, per-CPU deltas and full host counters. The sidecar includes per-wave and whole-run throttle deltas by level. Never sum nested cgroups or assign an entire group's delay to one stage. Requires Linux cgroup v2 with a visible non-root leaf. Validate host limits separately if an ancestor is hidden. The isolated tests use simulated handoffs and counters with the registered plans. Actual timing, recovery, cold replay and end-to-end observer integration are still unverified.

## Original interrupted histories · Codex Integration

Rebuild the old verifier from `64f58b5ee25d89764f8b25637fb8826288e9fcfc` as directed in #184 comment 7656318847, with regular file modes, Python 3.12.16, setuptools 84.2.1, SOURCE_DATE_EPOCH=1797021921 and the pinned provider and Wasmtime 51.0.0. Use the isolated interpreter, original verifier wheel and an empty private directory containing the three original inner ZIPs from SOVEREIGN-184-Tail-Interrupted.zip (SHA-256 19145d26736ef2086aa7384f40a2e02c1b0b079877e551b51a94e26ead410334). Do not unpack inner ZIPs. Never provide keys or journals to the replay operator.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export MALLOC_ARENA_MAX=2
inv=ced6f9548ffe5af097fb2b6757442b1585b82d632059739e2b1d03b8d58e8f08
"$py" -IB scripts/scale_test/tail_audit.py "$oldwheel" --inventory "$inv" \
  --histories "$HISTORIES" --only interrupted1 interrupted2 interrupted3 > "$out/partial.json"
"$py" -IB "$d/obligations.py" "$oldwheel" "$HISTORIES" > "$out/cuts.json"
cmp "$out/cuts.json" "$d/cuts.json"
```

Each certified cut in cuts.json is independent. The 17 already claimed at the destination must only be settled at origin. The 3 cancelled awaits its certified origin refund. The two pending outputs require original recipient decisions. The four submitted Jobs on the other chain keep their individual worker, sponsor, reviewer, evidence and spec bindings. Follow the original review, acceptance and payout or an applicable authorized refund. Expiry requires a height greater than 250 in the relevant history. No wall-clock expiry or synthetic blocks.

The earlier keyless replay and local journal inspection preceded loss of the temporary executor. Local-observations.json records what survived as observations, with no restart grant. A separate custodian with original, stopped fixtures may pass three private roots to obligations.py via --stopped-roots, in original order. This only inspects matching copies, may resolve a rollback on the copy and does not certify an unsealed body or establish authority. Keep those bytes local. No such roots survived here. Never continue just from a last certified checkpoint when higher votes exist.

## Validator handoff · Runtime / Capacity

Use the controller's original admission artifact 16635021031. This independent arithmetic check confers no execution credit.

```sh
python -IB "$d/headroom.py" --controller "$HOST_ZIP" > "$out/host-readback.json"
cmp "$out/host-readback.json" "$d/host-readback.json"
```

For future hosts, headroom.py --sample WORKSPACE uses the existing host_snapshot code, records the effective visible CPU/memory/task minima and samples only the selected CPUs for four seconds. Check all mounted stores and the separate clean replay host. The local observation is unreserved and unrelated to the 250 host. A low instantaneous busy fraction cannot establish isolation. The tool does not change the controller, launch any work or carry forward a capacity ceiling.

For a proposed capacity plan, headroom.py --storage FILE accepts a JSON object with devices and items. Each unique physical device has free and reserve in bytes net of unrelated commitments. Each disjoint allocation has allocation (unique label), device, kind, bytes, first and last (integer interval [first,last)). See CLASSES for the required breakdown and test_headroom.py for a synthetic example. Explicitly justify any absent cost. Count shared physical bytes once, subsets separately only if extra, and every real copy including retention, segmentation and replay. Use conservative overlapping lifetimes for uncertain deletion times. Check the calculated peak and remaining bytes per device against the signed host and predecessor receipts. This arithmetic cannot certify the estimates. No stage-specific cost exists here for 256 until 250 completes and supplies measured growth, durations and evidence.
