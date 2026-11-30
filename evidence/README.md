# Local qualification evidence

The recorded local run passed **150 tests**, **13 four-process integration
checks**, and **18 isolated forgery-laboratory cases** on 30 November 2026.
The bounded model passed ten invariants and found all five required negative
controls. It enumerated 2,560 family configurations and 20,480 candidate
signature sets; these are abstract cases, not cryptanalytic experiments.

| Artifact | What it records |
| --- | --- |
| [local-qualification.json](local-qualification.json) | Environment, observed outcomes, timings, packaging, and checks not run. |
| [local-unit-tests.log](local-unit-tests.log) | Exact test names and final unittest result. |
| [local-demo.json](local-demo.json) | Actual network experiment, forgery controls, and SHA-256 digests of all package source and dashboard assets. |
| [local-modelcheck.json](local-modelcheck.json) | Explicit predicates, counts, assumptions, and negative counterexamples. |
| [local-archive-replay.json](local-archive-replay.json) | Replay receipt; its checkpoint came from the same experiment and is not evidence of independent historical trust. |

The source manifest in `local-demo.json` matched every package file at the end
of the run. It identifies package contents rather than a circular self-hash of
the complete repository. The containing Git commit identifies the complete
source, tests, workflow, and documentation. GitHub Actions independently runs
qualification on its checked-out commit and preserves public history, replay
receipts, model output, and test logs as workflow artifacts.

Reproduce with `python -m unittest discover -v`, `python -m cryptogenesis
modelcheck`, and `python -m cryptogenesis demo --directory runs/reproduction`.
Fresh keys change chain commitments and signatures; successful outcomes and
the declared invariants should remain the same. See [operations](../docs/OPERATIONS.md)
for the complete commands and checkpoint trust requirements.

**Scope:** the local execution is evidence for the bounded reference behavior.
It does not establish production qualification, general BFT liveness,
cryptographic security against unknown breakthroughs, or recursive intelligence
amplification. The local host had no Docker runtime, and the cloud browser could
not reach the loopback dashboard, so those two checks are explicitly recorded
as not run. The HTTP server and dashboard evidence reconciliation were exercised
by automated tests. No independent external audit has occurred.

Only public observations are committed here. Generated private wallets,
control tokens, and validator databases remain outside the published evidence.
