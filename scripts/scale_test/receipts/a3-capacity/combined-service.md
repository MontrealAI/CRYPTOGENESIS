# Installed TEST diagnostics for the next combined service check

Unarmed child of 8517fc7afcdaf33cf9b0dfc5cc6223e99c3cbe2c. No registration, workflow, validator run, signing, or acceptance change. The existing controller does not activate these diagnostics.

## What the failed a3 clock allows

The [split](service-split.json) uses only the original 206 duty observations through h706. Each has 250 distinct stable worker PIDs at the reported tip. This checks samples, not uninterrupted liveness, votes or eligibility. The full a3 duty clock averaged 49.1933 s per height. At the [optimistic 32.1165 s ceiling](duty_budget.json), each entropy and rotation pair needs 34.1536 s less elapsed time before terminal costs. Across 103 pairs, entropy consumed 4,337.045 s and rotation 5,481.451 s from submission to retention. Other elapsed work averaged about 3.0614 s per pair.

Holding every other interval fixed, rotation alone would have to lose 64.18% of its time, or entropy alone 81.11%. These are sensitivities based on rounded full-window averages. Neither median is a capacity estimate. Measure both paths and keep the whole duty window as the decision clock. No assumption that public replay speedups transfer to live followers.

## Reproduce

With the original 922-file installation and the authenticated, restored a3 public directory, from scripts/scale_test run

```sh
set -eu
"$engine" -IB test_combined_service.py -v
"$engine" -IB service_split.py "$public/stage-250/native/local-runtime-samples.jsonl" > "$fresh"
cmp "$fresh" receipts/a3-capacity/service-split.json
```

The input SHA-256 is pinned in service_split.py and the original inventory 022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723. Output SHA-256 8261179f546c506ce1827c38d623b1a406358fd8af413d6a37c8e9fcde317572. Five installed checks passed on CPython 3.12.16, wheel db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc, 922/922 files matched. The fork check deliberately used an invalid CLI command, without opening a wallet. The initial help-output assertion failed because the child exited without flushing stdout. The replacement checks stderr and parser exit 2. Synthetic faults and timings in tests have no service credit.

## Scope of the opt-in adapter

After review, enter combined_service.trial(campaign, stage, trace) **outside** exact_io.producer(native, campaign) on the same driver. Use the exact stage geometry and a fresh private trace path. No independent invocation or second driver. The trial pairs the indexed opening in return_worker with follower_wake in one fork family. It never sets affinity. The mask checks observe worker leaders at handoff, settlement and both duty endpoints, plus the calling thread around store opening. They do not prove continuous placement of every thread. No CPU partition or restoration speedup is claimed.

The trace observes existing status calls without extra peer requests. first_seen_ns is elapsed from the original submission for the overlapping handoff and payment, otherwise from collection entry. Driver iteration order can delay observation. follower_last_ns excludes both adjacent committees. Missing observations remain outstanding on an interrupted collect. cold_start_ns and cold_seen_ns bracket the returning launch and observed tip, excluding the subsequent provider restoration. complete means the wrapped call returned, never a pass. Keep the installed service, journal, retention, signed-duty and clean replay gates. Preserve the trace separately and bind its digest and costs before any future use. A fresh measured full run and clean job still require Runtime / Capacity admission.
