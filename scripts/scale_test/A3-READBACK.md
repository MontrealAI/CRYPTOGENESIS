# 250 attempt 3 · producer diagnostic only

Use this read-only path when the [original producer](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49030351092/job/150812608997) has ended and has a grouped public archive. This code never dispatches or changes a workflow. It always reports HOLD and zero qualification credit. The registered [successor and independent replay procedure](MEASURED-SUCCESSOR.md) still applies after a successful producer.

1. On a spare C$0 reader with the reviewed isolated Python, original installed engine and provider, retain the original authenticated GitHub REST run object, full jobs array and full artifacts array as `run`, `jobs` and `artifacts` in snapshot.json. Keep the originals. Use the exact producer log in evidence/producer.log, host ZIP in evidence/host.zip and stage catalog ZIP in evidence/stage.zip. No private working data. Check that the API responses are complete. Do not manufacture a log from displayed excerpts.
2. Run the first command. It checks the original source and tree, attempt, workflow, campaign, unique draw, registered host ZIP, group catalog, metadata for every segment and measured additional download and restoration space. Preserve the reported shortfall if any. The first invocation does not inspect the certificate bytes.
3. When it fits, download every original raw group into evidence/groups on the same filesystem. Run the second command serially. Originals and failed outputs stay intact. The reader removes only its own temporary copies. Preserve both standard output and standard error to retain measurements if a later check fails.

```bash
"$engine" -IB scripts/scale_test/read_producer_250.py snapshot.json evidence
"$engine" -IB scripts/scale_test/read_producer_250.py snapshot.json evidence --replay
```

A verified h494 seal and a verified peer report are independent observations. A separately captured timeout certificate cannot extend the collected prefix. Missing evidence leaves certification unresolved. A missing subset pin or manifest leaves the independent subset check unproved. Recheck all retained manifests and the selected history when available. The first unsuccessful GitHub step identifies the workflow boundary only. Inspect the campaign trace and signed adverse evidence for the actual failing gate.

The download estimate and the restoration estimate run at different times. The second excludes groups already occupying disk. Discard the temporary transport parts before staging the public proof pool. Price each object at the measured filesystem allocation unit and retain the safety margin and OS reserve. Report the actual sampled extraction and replay growth separately. Never infer the next host size from this diagnostic.

The nine offline tests in tests/test_read_producer_250.py exercise synthetic catalog metadata, real grouped transports and refusal cases. Mocked routing probes cannot qualify a signed prefix. Use the authenticated run and the complete keyless reader for any qualification decision.

## Actual interrupted stream

[Captured inputs, timing and comparison rules](receipts/a3-certified/README.md) cover the adverse-only inventory. Unpack A3-250-TEST-Receipts.zip into an empty evidence/ directory. Keep the three original test-group-*.zip files intact in evidence/groups/. When recovering from those files the snapshot is evidence/snapshot.json. The three original ZIP digests and sizes are in [catalog.json](receipts/a3-certified/catalog.json). Reauthenticate the API metadata independently where available.

```bash
"$engine" -IB scripts/scale_test/read_producer_250.py evidence/snapshot.json evidence --replay --readers 4 > adverse-readback.json
```

Use the admitted CPU count for local readback. The default is one. Keep the producer and verifier serial on shared hardware. An admission shortfall still produces HOLD. Require both replay digests, the checkpoint and coverage, not just a zero exit code. Extra certificates have their own field and earn no duty credit.
