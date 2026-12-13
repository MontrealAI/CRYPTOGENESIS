# Fresh exact 250 · combined trace readback

The [combined producer](combined-budget.md) records a trace. This child checks that trace inside the installed clean bridge after signed accounting. Before sizing a successor, the downloaded inventory path independently recalculates the trace summary and compares it with the external verified.json pin. Missing traces, incomplete callbacks, repeated rows, misplaced cold observations, incorrect peer sets, committee changes, lost handoff overlap and incorrect endpoint mask counts fail closed. The SHA-256 file alone confers no authority. The stage inventory, original plan, authenticated logs, draw, native proofs, votes and terminal checks remain mandatory.

The [service clock reconstruction](service_floor.json) and [host deficit](combined-budget.json) matched byte for byte on the retained a3 measurements with all 922 installed files checked. All 12 hashes in combined.sha256 matched. The original producer failed. No reader repair applies.

* The observed duty interval was 10,133,815 ms for 206 heights. A 34.714% elapsed reduction allows at most 10,148,757 whole ms for **316** heights on the fresh run. The comparison uses integer products. The first failing duration is 10,148,758 ms. The clock includes work outside submission through retention.
* The original 100,000 ms payment and 30,000 ms recovery limits still apply. Collection timestamps overlap only for the queued payment. The disabled worker is absent from h499 and h500 samples, then must return. All 250 are required for every duty observation. First seen times include driver polling order. Affinity observations apply to worker leaders at four checkpoints. These checks cannot establish continuous placement or independently attest host clocks.
* At a3 pace, the original 20,232 s window was 5,544 s short of the 25,776 s estimate with three terminal proxies. This diagnostic cannot establish a fresh producer budget, archive transfer, clean job timing, full h819 replay or host capacity. No stage credit or dispatch.

## Offline reproduction

From repository root with the matching 922-file isolated interpreter in ENGINE and original authenticated public export in PUBLIC, run

```sh
set -eu
"$ENGINE" -IB -c 'import sys,unittest;sys.path.insert(0,".");unittest.main(module=None)' tests.test_successor_capacity tests.test_exact_duty tests.test_exact_ladder tests.test_receipt_bridge tests.test_host_ladder
cd scripts/scale_test
a=receipts/a3-capacity
sha256sum -c "$a/combined.sha256"
sha256sum -c "$a/combined-reader.sha256"
out=$(mktemp -d)
"$ENGINE" -IB check_combined_budget.py "$PUBLIC" > "$out/budget"
cmp "$out/budget" "$a/combined-budget.json"
"$ENGINE" -IB "$a/service_floor.py" "$PUBLIC" > "$out/floor"
cmp "$out/floor" "$a/service_floor.json"
for f in test_combined_250.py test_combined_service.py test_combined_readback.py; do
  "$ENGINE" -IB "$f" -v
done
```

42 regressions and 8 + 5 + 7 combined checks passed on CPython 3.12.16. The seven new checks use the producer trace writer with synthetic peer callbacks. The existing fork check issues an invalid CLI command. Neither signs, replays a successful chain, proves the 70 runtime mutation refusals on a future archive or measures a live speedup. The unarmed controller still rejects registration on all spent refs.
