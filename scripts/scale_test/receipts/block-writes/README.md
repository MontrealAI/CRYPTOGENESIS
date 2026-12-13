# TEST storage instrumentation · #184

[Checks](checks.txt) cover both job roles, missing counters, device changes, resets, partial histories, changed rows and both workflow renderings. [Build binding](binding.txt) reproduces the original 250 plan and prospective geometries. No validators were started.

The [trace comparison](result.json) uses just the 31,392,582-byte runtime trace in the [original h493 failure](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49015875901/artifacts/16638568144). The old and new parsers read the same pinned file in fresh isolated interpreters. All 493 heights and tips produce the same digest. Peak process RSS was 93,644 KiB with full materialization and 31,988 KiB with streaming. The test measures parsing, with no claim about cold storage, signatures, certificate verification time or validator performance. Interrupted replay still verifies all selected seals and alternatives against each successive state. An incomplete prefix has zero qualification credit.

The development workspace recorded 34,516,992 device bytes during trace extraction and file-specific fsync. Device bytes include concurrent I/O and can cross timing boundaries. The trace file length, allocated disk blocks and device bytes measure different quantities. Keep the 250 a3 device counters absent. Use the actual new jobs for sizing.

With the pinned installed Python and original ZIP, run from the repository root. Check that the two height and tip hashes agree. Resource observations vary.

```sh
(cd scripts/scale_test/receipts/block-writes && sha256sum -c SHA256SUMS)
"$engine" -IB scripts/scale_test/receipts/block-writes/control.py ../h493.zip
"$engine" -B -m unittest -v $(sed -n 's/^python -B -m unittest //p' scripts/scale_test/ladder_install.sh)
```

For each new job, measure from the first step after checkout to the end of evidence delivery. Producer setup includes host qualification, predecessor materialization and calibration. Campaign includes local export and local checks. The clean reader's verification interval includes its second admission, the installed bridge and result hash. Use the existing job clock for setup before checkout and final cleanup. Each block observation uses the exact filesystem device common to the workspace and temporary stores. [Linux kernel disk statistics](https://docs.kernel.org/admin-guide/iostats.html) count 512-byte sectors at the block layer. Never sum partitions with parent devices, combine device writes with sampled process writes or infer device wear. Unavailable counters have a reason and a null total. A zero delta is an observation. No device names or raw starting counters enter the public record.
