# Matched historical lookup protocol

Frozen before collection. Use Node 24 on the same Linux host in rotated order.
For each arm run three fresh processes, each with two waves of three original
TEST-Y requests (H13, H14, H15). Read the same canonical checkout at
`e182f87cda44834c68e74d972fd1a9135703f575` without network access.
The independent variable is reuse of verification for these immutable records.

* Per request, perform six complete reads and signature checks.
* Per wave, share one full verification across three requests.
* For a pinned session, read and rehash each wave. Reuse a successful complete
  check only under the identical, fixed verifier and byte commitments.
* As a stronger latency baseline, retain one immutable result in memory and
  explicitly answer all six requests for that **snapshot**. It does no later
  media health check and is unsuitable if rereading the store is required.

All four must yield the same six expected envelope IDs, heights, amounts and
fees. The verifier must check all 180 signatures per full verification. The
bundle check must refuse a changed member. No alternative may claim new state,
current finality, live operation, or state-transition execution.

Compare counted ledger bytes read, complete signature passes, elapsed time,
process CPU and peak resident memory. Record each sample. Startup of the
interpreter and the final negative control are outside the timed section.
Memory is a process high-water mark. Prioritize fewer passes for equal media
checks, then report any observed resource tradeoffs, without claiming a
statistical speedup. No cash prices, runtime caps or universal winner assumed.
