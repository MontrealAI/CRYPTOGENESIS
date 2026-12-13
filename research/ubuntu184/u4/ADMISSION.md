# U4 measured admission candidate · private TEST only

**Offline checks passed. Physical qualification remains open.** This prospective controller descends from [the physical batch source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3d65d2e187af0c0790f342128b1c7adfbec83507). Keep that checkout, service, workspace, evidence and verification tools intact. Never resume an earlier plan on this build. No replacement dispatch, skip or change to the hosted ladder.

This revision covers the [six-stage ladder](README.md) and the separate [measurement study](MEASURED.md). The preceding [42-test candidate](https://github.com/MontrealAI/CRYPTOGENESIS/commit/a7731493a0183b090a25250bc89780e3a9dbbac6) changed admission only for the study. Its approval cannot be reused.

## Why change admission

At the [11:57 UTC checkpoint](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7671753731) the operator reported 17 verified results, 255 minutes inside claim-to-receipt intervals and 258.2 minutes between them. Of 383 recorded pressure windows, 365 failed, including 273 for assigned CPU alone. Those failed windows account for 182.5 nominal minutes of sampling. The aggregate cannot tell us how many overlapping windows would have passed. Time between receipts also includes separate archive verification. No speedup is claimed.

The [pre-worker review](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7664440847) identified an ordering risk. A durable claim could precede a slow preflight and a stale sample. This was a source finding. It does not diagnose a failure in the live batch.

## Changes for a future, separately approved measurement

1. Hold the existing workspace lock. Create the accounted cgroup and run the unprivileged supervisor, verify installed assets and complete preflight before taking a pressure sample. No validator or client starts here.
2. Require 31 observations spanning at least 30 seconds. After a failed window, check again one second later with a new full trailing window. Keep the assigned CPU mask, CPU ceiling of 5%, I/O pressure ceiling of 2%, memory reserve and SSD floor. Reject gaps over two seconds, missing CPUs and counter regression. Overlapping observations are correlated. Never compare their pass fraction with the original disjoint sampling fraction.
3. Recheck the source, plan, CPU assignment, device, predecessor, capacity and stop flag. Only an expired sample before the claim can be resampled. Bind the accepted transcript digest to the claim, archived intent and receipt. Recheck age and STOP before creating the worker. A claim with no receipt stays on HOLD. An absent worker record cannot prove that no process started.
4. Keep worker spawn times and the accepted counters private in the signer-free evidence. Readback recomputes pressure and verifies timing. These are local operator observations. A spawn record alone provides no readiness or participation credit. For ladder readback, verify.py checks the restored ZIP against the receipt, including the CPU assignment and pressure transcript. It no longer reads the loose per-arm keyless directory. The study writes additional local readback timings to readback.jsonl. No clocks, service schedules, signatures, deadlines or backlog requirements changed.

## Evidence and next test

[51 passing tests](admission-tests.log) cover the controller, both admission paths and vote capture. A simulated 144-arm controller stops after one receipt, resumes at arm two and dispatches nothing on a completed restart. Incomplete claims, torn journal records, orphan results, cross-stage time overlap or history reuse, missing worker files and a substituted CPU mask fail. The six profile schedules and identity counts are unchanged.

The simulated two-second CPU burst fails at 30 seconds and clears at 31 seconds. The prior disjoint schedule would next check at 60 seconds. This illustrates a mechanism, with no estimate for real hardware. The process-boundary test spawns /usr/bin/true with simulated accounting. Archive tests use stubbed ledger readers. The ladder test creates a ZIP and removes its original directory before running verify.py. These controls used the pinned wheel contents in a development interpreter. They exclude the installed dependency gate, signed integration tests and the physical systemd service. No production, Ubuntu, cryptographic or capacity credit follows from these controls.

After the original study closes, Dotty can compare both policies on the same recorded one-second counters before considering another armed study. Compare time to first eligible window, worker-start age, monitor overhead and pressure during service, stratified by workload. Use fresh private storage and external digest verification as in [the measured runbook](MEASURED.md). Check the installed dependencies and signed controls on Ubuntu before use. A new source hash requires a new plan. No physical execution is authorized by this note.
