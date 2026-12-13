# Runtime / Capacity • 250 remains HOLD

Unarmed TEST work extending dedcb7207fdb00402998a0fa207d978e95e9dd86. No controller ref, change to the prior attempts, draw, funding, worker dispatch or release. The stage controller now charges for the retained partial run and missing work on the combined producer path. The installed adapter requires a fresh, hash-bound, admitted 250 plan and calls the existing admission, source, timing and draw guards. Historical readers and successors keep their own paths. The trace is retained on shell exit if written. Evidence that a run qualifies still requires the complete original retention and independent replay contract.

## Original measurements

[Attempt 3](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49030351092) ended at h706. At h498 the first observed verification alone took 108.101 s against the 100 s settlement gate. Retention added 0.188 s. At h500 the recovery missed 30 s by 40.100 s. Over the next 206 heights, 9,354.142 s passed from submission to first verification. That includes waiting for other work and peer progress. It cannot all be assigned to verification CPU.

## Sensitivity and hold

The old forecast of 19,095 s for the campaign is already below the sampled profile duration of 20,321.301 s. Starting at the plan sample and keeping observed mean pace for 110 remaining duty heights plus 3 terminal proxies gives 25,776 s against 20,232 s. This is a time deficit of 5,544 s on the historical host, before separately pricing any extra terminal burden. The 54,949,099,904 bytes cover work and staging before OS reserve. These are estimates. No smaller-host speedup credited. Even reducing all other duty intervals to zero would leave 4,200.255 s missing before terminal work. With other duty intervals fixed, the submission-to-first-verification interval would need to fall by at least 37.607%.

Runtime / Capacity owns the next measurement. Capture the combined peer trace under representative follower pressure, including cold return and first verification. Require the same h498 and h500 gates, reprice using demonstrated throughput, allow for archive and clean replay, then register only through the single controller with a fresh host. No successor admission without the full h819 lifecycle and signer-free independent pass.

## Read-only reproduction

Use the matching 922-file application install and the [retained public original](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7658119960). From scripts/scale_test, set A to the isolated interpreter, PUBLIC to the reconstructed public export directory containing inventory.json. The instrumented fixture tests exercise local refusal and worker paths only.

```sh
set -eo pipefail
a=receipts/a3-capacity
"$A" -IB check_combined_budget.py "$PUBLIC" | cmp - "$a/combined-budget.json"
python3 -IB "$a/service_floor.py" "$PUBLIC" | cmp - "$a/service_floor.json"
"$A" -IB test_combined_250.py -v
"$A" -IB test_combined_service.py -v
bash -n installed.sh
sha256sum -c "$a/combined.sha256"
```
