# CRYPTOGENESIS Ω: 24-hour total delivery plan

**Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.**

**Deliver the complete, integrated GENESIS experimental system within 24 hours
of authorized kickoff.** The target includes implementation, verification,
documentation, and handoff. The deliverable is a runnable and reviewable research
release with explicit security boundaries.

The deadline is an execution target, not a guarantee of an unknown scientific
breakthrough. A failed acceptance gate remains failed at H+24. Deliver the
preserved evidence and an explicit NO-GO decision rather than claiming a
qualified release that the evidence does not support.

## The delivery contract

H+00 begins when the authorized kickoff, owners, repository, accessible
resources, and resource limits are recorded. Record the corresponding UTC
deadline once; handoffs and unavailable optional services do not restart the
clock. Work already completed contributes to delivery and must be verified
against the final source.

The integrated GENESIS package covers:

- Real Ed25519, ML-DSA-65, and SLH-DSA-SHA2-128f signing and verification through
  the reviewed OpenSSL interfaces, with fixed algorithm/key binding.
- A deterministic ledger, multi-family ownership policies, authenticated family
  retirement, and key rotation with replacement-key proof of possession.
- Four local validator processes, three-validator certificates, durable voting
  locks, restart, catch-up, and exact-material recovery after interrupted delivery.
- An isolated family-forgery laboratory, implementation regression tests, and
  an exhaustive finite model with retained counterexamples.
- Public archive replay, a mandatory completion record, independently supplied
  history anchors, an operator CLI, and a read-only dashboard.
- A research journal that retains failed and successful proposals, compares
  observed results with a capable baseline, and has no deployment authority.
- Versioned source, reproducible execution instructions, evidence, English and
  French introductions, security boundaries, and a release decision.

This scope does not include an audited public mainnet, independently operated
validator infrastructure, arbitrary future-breakthrough resistance, or proven
recursive superintelligence. Those properties require separate evidence and
engineering. Existing chains do not automatically migrate into this local
reference network.

## What survival and restoration must demonstrate

Under the declared model, a single compromised active signature family cannot
alone satisfy a policy requiring at least two independent families. Authorized
retirement removes the failed family from subsequent authorization; legitimate
owners can rotate through surviving credentials. The full assumptions and
counterexamples are part of [the protocol](PROTOCOL.md) and
[verification specification](VERIFICATION.md).

After one retirement, the default 2-of-3 policy becomes effectively **2-of-2**.
It does not regain a third independent family and no longer tolerates one
unavailable signing credential. A 3-of-3 account becomes unavailable after one
retirement; two retirements leave the default policy below its threshold. A new
key in a broken family is not a replacement for the broken assumption.

Historical verification has a separate boundary. Cumulative breaks of formerly
accepted families can let an attacker manufacture alternative old history for
a verifier starting from genesis alone. Continuing honest nodes depend on
intact heads and voting locks; bootstrap or recovery needs a sufficiently recent
checkpoint obtained through an independent trusted channel. This release checks
a supplied checkpoint's chain and height but does not establish its provenance
or freshness. Exporting a checkpoint alongside an archive does not create trust.

## Four parallel workstreams

Run independent construction and challenge tasks concurrently. Keep protocol
decisions, integration, approvals, and the final release gate sequential. Each
handoff contains code or a concrete finding, its evidence, and unresolved risks.

| Workstream | Responsibility | Required handoff |
| --- | --- | --- |
| Protocol and cryptography | Bind keys, algorithms, domains, policies, transitions, and migration authority. | Executable rules, real-crypto checks, and explicit invariants. |
| Network and migration | Persist votes and certified blocks; coordinate, restart, catch up, and resume exact proposals. | Four-process execution and retained interruption/conflict evidence. |
| Challenge and verification | Attack the implementation and its stated model; preserve counterexamples and compare with capable alternatives. | Negative controls, regression results, bounded model report, and unresolved findings. |
| Integration and delivery | Maintain interfaces, CLI, dashboard, archives, research flow, packaging, and operator instructions. | Reproducible versioned package, public evidence, and final gate decision. |

### The 24-hour schedule

The windows overlap deliberately. Integration begins immediately, and final
verification is reserved inside the same delivery window.

| Window | Work and required output |
| --- | --- |
| H+00-02 | Record the mission, deadline, owners, actual resources, and limits. Freeze the threat model, acceptance conditions, interfaces, trusted genesis/checkpoint policy, capable baseline, and negative controls. |
| H+02-06 | Complete real signing, canonical transcripts, algorithm/key binding, threshold enforcement, deterministic transitions, and migration proofs. Cross-review the paths that authorize changes. |
| H+04-10 | Integrate four validators, durable vote locks, certificates, catch-up, and restart. Retain proposals and certificates before delivery; demonstrate safe exact-material recovery. |
| H+08-16 | Exercise each isolated family-compromise case, malformed inputs, replay, downgrade, key substitution, storage corruption, and historical trust limits. Run the finite model and preserve adverse controls. |
| H+12-20 | Complete CLI, dashboard, archives and footer, checkpoint checks, research import/export, packaging, and recovery instructions. Compare a proposed improvement with the declared complete baseline. |
| H+18-22 | Freeze the candidate source commit. Reproduce qualification from a clean checkout; record versions, parameters, results, costs where observed, artifact commitments, and limitations. |
| H+22-24 | Replay independently, review the exact release, and hand off source, artifacts, instructions, and evidence. Mark every mandatory gate PASS, FAIL, or NOT RUN. Publish only the claims supported by this result. |

A blocked optional model, unavailable GPU, or unfinished proof is recorded as a
blocker. It does not authorize a weaker security rule or an invented result.
Continue executable work with the verified resources and preserve the honest
H+24 decision.

## Frontier capabilities and actual access

Use the strongest authorized capability for each bottleneck, with independent
checks of its artifacts. Published capability, available access, and demonstrated
performance on this project are three different facts.

As reviewed on **30 November 2026**, the
[OpenAI GPT-6.2 Astra release](https://openai.com/index/introducing-gpt-6-2-astra-sol/)
and [model documentation](https://developers.openai.com/api/docs/models/gpt-6.2-astra)
support complex engineering and coordinated agent workflows. The
[Anthropic Fable/Mythos 5.2 release](https://www.anthropic.com/claude-fable-and-mythos-5-2)
describes additional coding and reasoning capabilities with different access
conditions. These are sources for candidate tools, not evidence that extra API
accounts, restricted models, or compute are provisioned in this workspace.

| Capability | Use in this mission | Access condition |
| --- | --- | --- |
| Available frontier coding model | Architecture, implementation, integration, counterexample analysis, and delegation of independent work. | Use the selected environment; record model identity and actual limits. |
| Additional frontier model | Independent critique, alternative derivation, or a focused formalization attempt. | Verify access, account authority, usage limits, and spending limit first; no restricted-model access is assumed. |
| Conventional tools and baselines | Compilers, tests, static checks, finite enumeration, protocol review, and reproducible measurements. | Run locally where possible. A simpler verified method is allowed to win. |
| Proof assistants and independent checkers | State exact invariants; inspect theorem identity and assumptions; check exported artifacts independently. | Install and run only when actually available. Retain unsuccessful attempts and their scope. |

The [Lean FRO/Mathlib RH statement](https://leanprover-community.github.io/blog/posts/riemann-hypothesis/)
and [MIT's independent short-proof checks](https://math.mit.edu/~drew/shortgrh/)
provide strong published evidence of formal statement and proof checking in the
AI-assisted RH/GRH work. Human exposition and
[Clay's institutional status](https://www.claymath.org/millennium/riemann-hypothesis/)
are separate questions. This supports ambitious verification workflows; it does
not establish a break of the signature algorithms used here. Similarly,
[Anthropic's formal software-verification work](https://www.anthropic.com/research/formal-verification)
illustrates proof under explicit assumptions, not an automatic proof of this
ledger implementation.

### Resources and scaling

The delivery workspace initially exposes four concurrent agent slots, local
CPU execution, source-control tools, and an OpenSSL backend. Record exact
versions in the release evidence rather than treating this document as a live
inventory.

Use existing workstations or GPUs, if available, only after a working authorized
connection is verified. Add vendor APIs, cloud workers, CI capacity, or specialist
review only with actual access and an explicit resource/spending limit. Choose
GPU workloads on measured benefit; signature operations and replay may remain
CPU-bound. No benchmark, service invocation, or independent audit may be listed
as completed merely because it was scheduled.

## Compounding research, measured honestly

The research loop is: propose a falsifiable improvement, construct it, challenge
it against a capable baseline, retain the code and evidence, and use that
retained capability to attempt a better successor. Each evaluation binds the
candidate artifact, unchanged security policy, workload, environment, required
security cases, objective, and guardrails.

Record observed latency, cost, memory, or size in explicit units. Missing,
estimated, incomparable, or failed-security evidence cannot support a
`review-ready` outcome. The baseline can win. A favorable result is a review
request and carries no signing or deployment authority. See the full
[research schema and limitations](RESEARCH.md).

Repeated agent activity is not evidence of recursive intelligence improvement.
Any claim that the research process itself improved needs its own predeclared
comparison and independently reproducible result.

## Eight decisive acceptance gates

Each result names the exact source commit, command or method, inputs, observed
output, evidence artifact, and remaining assumptions. A passing bounded model
does not substitute for real-implementation tests, and passing tests do not
constitute an independent audit.

| Gate | Required evidence |
| --- | --- |
| G1: Real cryptography | Each allowlisted primitive signs and verifies real messages; tampering, malformed material, and relabeled keys are rejected. Use the actual OpenSSL backend. |
| G2: Single-family failure | Model complete forgery of each family separately. Unauthorized transfers and policy takeover fail under the declared threshold assumptions. Preserve oracle scope and adverse controls. |
| G3: Authenticated migration | Old-policy authorization binds the entire replacement; new keys prove possession. Chain identity, nonce, expiry height, policy version, replay protection, and downgrade rejection remain enforced. |
| G4: Validator safety and recovery | A block needs three distinct validator identities. Restart preserves vote locks. Catch-up and exact proposal/certificate recovery are exercised. Conflicting-proposal stalls are exposed, not relabeled as solved consensus liveness. |
| G5: Archive and historical trust | Replay rejects tampering, incomplete archives, mismatched footers, and wrong supplied anchors. Prefix checkpoints allow later valid blocks. Explain genesis-only historical exposure and the independent-trust/freshness boundary. |
| G6: Implementation integrity | Exercise strict parsing, bounded input, atomic transitions, storage corruption, custody boundaries, and interruption paths. Ordinary nodes never accept the simulated verification backend. |
| G7: Research honesty | Retain failed and successful proposals; block security regressions, changed policies, missing evidence, unmeasured improvements, and incomparable workloads. Demonstrate that a valid baseline can win. |
| G8: Reproducible handoff | Reproduce the exact final source from a clean checkout. Deliver the archive, actual report, model output, test logs, runtime/build information, operational instructions, EN/FR introduction, and release verdict. |

## The H+24 artifact package

| Artifact group | Required contents |
| --- | --- |
| Versioned implementation | Exact source commit; cryptographic adapter; protocol and ledger; validator runtime; operator interfaces; read-only dashboard; research journal. |
| Verification | Public certified archive with completion record; actual-run report; bounded model report; regression and adversarial logs; independent replay; failures and their disposition. |
| Trust and recovery | Checkpoint format and provenance procedure; source of any trusted commitments; pending-proposal/certificate recovery instructions; custody and anti-rollback limitations. No private wallets or control tokens in public artifacts. |
| Reusable interfaces | Python interfaces, protocol and research schemas, import/export examples with invalid placeholders clearly separated from actual measurements, and retained successor experiments. |
| Build and operation | Runtime/build manifest, container recipe, CI configuration, observed CI results or an explicit unexecuted status, clean-checkout commands, EN/FR introduction, security scope, and recovery guide. |
| Release decision | PASS/FAIL/NOT RUN per mandatory gate; exact remaining risks; owners for next actions; NO-GO when a mandatory gate is missing or failed. A CI configuration is not evidence of a successful CI run. |

The core reproduction path is:

```bash
python -m cryptogenesis doctor
python -m cryptogenesis modelcheck
python -m unittest discover -v
python -m cryptogenesis demo --directory runs/genesis
python -m cryptogenesis verify runs/genesis/public/ledger.jsonl
```

The last command checks internal consistency and completeness. Add a separately
trusted checkpoint or exact terminal commitment for anchored verification, as
specified in [operations](OPERATIONS.md#verify-completeness-and-independent-trust).

Keep the release verdict tied to evidence from the final source. A later fix
requires the relevant qualification to run again; an earlier green run cannot
certify a changed artifact. A qualified GENESIS research release establishes
only its documented, tested reference behavior.

## Standards and implementation references

- [NIST FIPS 204: ML-DSA](https://csrc.nist.gov/pubs/fips/204/final)
- [NIST FIPS 205: SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final)
- [OpenSSL 3.5 signature operations](https://docs.openssl.org/3.5/man1/openssl-pkeyutl/)
- [NIST cryptographic agility](https://csrc.nist.gov/projects/crypto-agility)
- [CRYPTOGENESIS source and evidence](https://github.com/MontrealAI/CRYPTOGENESIS)

**Build now. Verify relentlessly. Evolve continuously.**
