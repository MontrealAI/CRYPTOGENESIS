# Docket 184 · from 250 to 256

The [original controller](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7658119960)
owns the only dispatch. The [active dependency graph](https://github.com/MontrealAI/CRYPTOGENESIS/blob/09bb59d284a8f2a72590a03607644802d57d142d/.github/workflows/docket-184-host-ladder.yml#L96-L193)
has no pause between replay250 and run500. Preserve it. Record automatic 500 or 1,000
activity separately and keep it out of predecessor selection. A skipped command,
a running command and a verified worker population are different observations.

## Readback

Use this exact checkout as a separate reader, with no signer state. Its
legacy plan reader is deliberately pinned to the original 250 producer.
Use an authenticated GitHub source for the snapshot, original ZIP files and logs.
This reader checks the supplied evidence against the registered run and the
independent replay. A JSON file alone cannot prove freshness or GitHub provenance.

1. Obtain the run for push commit `09bb59d284a8f2a72590a03607644802d57d142d`,
   workflow 451445568, run 49015875901, attempt 1. Verify the branch
   `research/docket-184-host-ladder-250-a1` and tree
   `599bb3a310fc1d939534b5defa34926d25db9fac` in the authenticated source.
   Refuse duplicate controllers or a superseding owner. Verify no other
   reservation, attempt or dispatch conflicts before any transition.
2. Assemble `current.json` with `run` set to the GitHub run record,
   `jobs` to the complete latest attempt jobs array including steps, and
   `artifacts` to the complete GitHub artifacts array. The equivalent
   connector responses are the selected object from `fetch_commit_workflow_runs`,
   and arrays from `fetch_workflow_run_jobs` and `fetch_workflow_run_artifacts`.
   Keep the original GitHub fields. For compact records the registered producer
   job ID, pinned first-attempt job conditions and artifact origin bind the run.
3. Download host artifact 16635021031 into `evidence/host.zip`. This status
   command always exits 2. It can verify the existing envelope while 250 runs.

```bash
python -IB scripts/scale_test/legacy_cutover.py current.json --host evidence/host.zip
```

4. Once the entire workflow has ended, obtain the original ZIPs
   `stage-250-49015875901` as `evidence/stage.zip` and
   `verified-250-49015875901` as `evidence/verified.zip`. Save the unmodified
   text logs for job 150765741671 and its successful replay250 job as
   `evidence/producer.log` and `evidence/replay.log`. Keep any adverse evidence
   from other counts separate. Refresh the snapshot directly from GitHub.

```bash
python -IB scripts/scale_test/legacy_cutover.py current.json --evidence evidence > boundary.json
```

Exit 0 requires terminal controller and clean 250 jobs, the original host,
matching source and installed inventory, all downloaded bytes and the three
inner digests bound to the correct job logs. It consumes the clean job's native
replay. Follow the original replay job for independent cryptographic reproduction.
Any incomplete or conflicting input stays on HOLD. A partial or failed 250
needs its own diagnosis. Never accept a downstream success in its place.

## New dispatch

Use the verified 250 measurements under `prior` for the **256** plan.
Do not use this branch's historical `successor_capacity.project(250, ...)`
which still describes the superseded 500 comparison. Do not import legacy
budget formulas into a new live controller. Confirm current authority and
that the prior controller is still terminal immediately before the sole
successor dispatch. The reader has no launch or publication authority.

Use a new measured envelope on each actual host. Include runtime, journals,
the complete projected proof subsets, staging, terminal lifecycle, archive
and replay costs plus OS headroom. Keep the registered schedule, signature,
quorum, fencing and recovery checks. Record observed duties and certificate
inclusions separately. Each verified predecessor may lead to its exact next
count, first 256, then 512, 1,024, 2,048 and further doublings only as the
measured resources and evidence allow.
