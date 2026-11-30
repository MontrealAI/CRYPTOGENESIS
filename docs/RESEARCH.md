# Research, evidence, and governed improvement

CRYPTOGENESIS includes a bounded research journal for comparing a proposed
implementation with a capable baseline under predeclared conditions. It retains
failures, abstentions, and candidates that deserve independent review. The module
does not run AI, execute proposal text, generate new cryptographic primitives,
sign transactions, modify a blockchain, or authorize deployments.

## What the gate establishes

The evaluator checks the structure and internal consistency of **caller-supplied
measurements and test outcomes**. It does not independently execute or authenticate
the referenced experiments. A `review-ready` decision means the submitted record
meets its declared conditions; reviewers still need the referenced artifacts,
logs, reproducible commands, and an appropriate independent security review.

Each proposal fixes the baseline and candidate artifact digests, the security
policy digest, workload digest, required security tests, a performance objective,
and cost or resource guardrails. The proposal's content digest binds subsequent
evidence to those exact criteria. Revising any criterion creates another proposal.
The journal records local event order, not a trusted external timestamp: an author
can still construct a proposal after seeing measurements. Independent preregistration
requires publishing or otherwise anchoring the proposal digest before the experiment.

For this initial gate, a candidate that changes the security policy is ineligible,
even if it claims to strengthen it. Cryptographic-policy changes need a separate
expert approval process; favorable timings cannot authorize one.

The evaluator produces one of three decisions:

| Decision | Meaning |
| --- | --- |
| `review-ready` | Supplied observations satisfy all declared conditions and are ready for independent review. |
| `needs-work` | A security case failed, the security policy changed, a guardrail regressed, or the required improvement was not demonstrated. Retain the baseline pending further work. |
| `abstain` | Evidence is missing, estimated, inconsistent, incomparable, or cannot support the percentage comparison. |

Every decision has `deployment_authorized: false`. A failed baseline safety case
also blocks acceptance: an invalid comparison is not evidence of superiority.
Additional supplied safety-test failures cannot be hidden by omitting them from
the original required-case list. The evaluator cannot discover failures that a
producer does not submit, or judge whether a chosen baseline is competitive; those
remain review responsibilities.

## Python interface

```python
from cryptogenesis.research import ResearchJournal, strict_json_loads

journal = ResearchJournal("local-research/journal.jsonl")
proposal = strict_json_loads(open("proposal.json", "rb").read())
created = journal.create(proposal)
identifier = created["proposal_id"]

evidence = strict_json_loads(open("evidence.json", "rb").read())
evaluated = journal.evaluate(identifier, evidence)
print(evaluated["payload"]["decision"])

portable_proposal = journal.export_proposal(identifier)
history = journal.inspect(identifier)
trusted_head_to_retain_separately = journal.head()
```

`import_proposal(dict)` applies the same validation as `create(dict)`. Reimporting
an identical proposal or reevaluating identical evidence is idempotent. New
observations are appended; they do not overwrite earlier failures. `inspect()`
validates the complete journal before returning records. It is safe to modify
returned dictionaries: no live in-memory object is shared with persisted records.

## Proposal schema

All listed fields are required; unknown fields are rejected.

```text
schema: "cryptogenesis.research.proposal.v1"
title: nonempty text, at most 160 characters
hypothesis: nonempty text, at most 4,000 characters
baseline_rationale: nonempty text, at most 4,000 characters
baseline:
  artifact_sha256: lowercase SHA-256 digest
  security_policy_sha256: lowercase SHA-256 digest
candidate:
  artifact_sha256: lowercase SHA-256 digest
  security_policy_sha256: lowercase SHA-256 digest
workload_sha256: lowercase SHA-256 digest
acceptance:
  objective:
    metric: metric name
    direction: "lower" or "higher"
    min_improvement_bps: positive integer basis points
  guardrails:
    - metric: another metric name
      direction: "lower" or "higher"
      max_regression_bps: integer from 0 to 10,000
  required_security_cases:
    - distinct security case name
```

Use a manifest digest that covers all relevant code and configuration for each
artifact; use the same policy digest only when the security rules are unchanged.
The workload manifest should include the input corpus, concurrency, warmup,
sampling plan, and summary statistic. A hypothesis and baseline rationale should
explain the expected benefit, the strongest practical alternative, and why the
comparison is meaningful. The gate cannot infer those facts from a digest alone.

Metric and case names use lowercase ASCII letters, digits, and underscores, begin
with a letter, and contain at most 64 characters. Encode units in metric names,
such as `latency_us`, `signature_bytes`, `cost_microunits`, or
`throughput_per_second`. Measurements are nonnegative integers no larger than
2^63 − 1. One basis point is 0.01%, so 500 basis points means 5%. The objective
and each guardrail must use distinct metric names. An empty guardrail list is
valid, but the proposal must require at least one security case.

## Evidence schema

```text
schema: "cryptogenesis.research.evidence.v1"
proposal_id: digest returned when the proposal was created
baseline: run record
candidate: run record
notes: nonempty text, at most 4,000 characters

run record:
  artifact_sha256: lowercase SHA-256 digest
  security_policy_sha256: lowercase SHA-256 digest
  workload_sha256: lowercase SHA-256 digest
  environment_sha256: lowercase SHA-256 digest
  run_log_sha256: lowercase SHA-256 digest, or null when absent
  measurement_kind: "observed" or "estimated"
  metrics: {metric_name: nonnegative_integer, ...}
  security_cases: {case_name: true_or_false, ...}
```

Retain the actual referenced logs and artifacts outside the journal. The journal
stores their digest references, not their contents, and does not check that they
exist. Both runs must match the proposed artifacts and workload and use the same
environment digest. Missing run-log references, required measurements or safety
cases cause abstention; estimates cannot pass. Percentage improvement with a zero
baseline also abstains. Acceptance uses exact integer arithmetic, avoiding a
rounded percentage admitting a result below the declared threshold.
Comparison records retain an exact improvement fraction. The convenience
`improvement_bps` field is null when the baseline is zero or the scaled ratio
would exceed the journal's bounded integer range; acceptance still uses the
exact comparison when the baseline is nonzero.

Input parsing rejects duplicate JSON fields, floats, NaN, infinity, oversized
integers, unexpected fields, excessive nesting, and oversized documents. Do not
place private keys, credentials, personal data, or proprietary source in proposal
text or notes. Obvious private-key PEM text is rejected, but this is not a general
secret detector. No imported text or command is executed.

## Local and manual AI use

A local model or a manually operated assistant can draft a proposal JSON object,
suggest a candidate, examine exported failures, and propose a successor. The
operator supplies the actual candidate and independently collected measurements.
Each successor has a new proposal digest, leaving the earlier record intact.

This is an evidence-preserving iteration workflow. Repeated proposal creation
does not establish recursive intelligence improvement; that claim would require
separate experiments demonstrating improved research ability against a capable
baseline. No subscription, paid API, model, or network connection is required by
the module.

## Persistence and integrity limits

The POSIX journal uses a nonblocking OS lock, restrictive new-file permissions,
bounded records, append-and-fsync writes, and a digest chain. Symlink targets and
nonregular journal files are refused. Each read revalidates schemas, proposal
bindings, record digests, and decisions. A partial final record causes failure;
it is never silently discarded. Preserve a damaged file for investigation before
performing an explicit repair.

A digest chain alone cannot detect an attacker replacing the entire file or
truncating it to an earlier valid prefix. Keep a trusted head digest separately
and compare it to `journal.head()` when rollback detection matters. The journal
does not provide consensus, externally trusted time, authenticity of benchmark
claims, or post-quantum protection for its storage. Its SHA-256 digests are
research-record identifiers, separate from the blockchain's security protocol.

## Signature-family retirement and research claims

Moving from a 2-of-3 family policy to 2-of-2 after retiring a broken family can
require an attacker to compromise both remaining families. It does **not** add a
new independent cryptographic family or restore the original ability to lose one
signing credential while remaining available. Distinguish forgery tolerance,
availability under key loss, implementation compromise, and consensus assumptions
in every experiment. A new key from a broken algorithm does not repair a global
break of that algorithm.
