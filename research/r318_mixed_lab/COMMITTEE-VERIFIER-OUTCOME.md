# COMMITTEE Ω — conservative verifier outcome and pending dispatch

31 December 2026. Separate source-bound, signer-free TEST research, based on
the independently verified H66 intern-only local fixture. No new block,
signature, validator, network deployment, or financial activation. The
R3.18 constitutional text and original native verification implementations
are unchanged. Public research does not qualify independent field operation.

## Mechanism

The existing Boolean verifier correctly fails closed but does not distinguish
all cryptographic refusals from infrastructure interruption. An observing
subclass delegates its accept/reject decision to the exact existing native
Boolean implementation, and exposes a local three-way result: valid,
refused-unclassified, and explicitly observed local interruption. Only an
explicit OSError/timeout cause from a locally observed backend call, or a
returned negative subprocess status, supplies a retry signal. A generic
CryptoError, a nonzero CLI status, or false from the in-memory provider is
not proof of cryptographic invalidity and is not classified as retryable.

The observer adds no signature authorization, no new key and no wire change.
The research dispatch supplies the existing native authorization path with
the same Boolean and retains exact current-snapshot/context-bound pending
data only for explicit interruption. A retry performs original native
authentication again, not an acceptance shortcut.

## Executed results

The actual 133 genuine archived H66 packets yielded exactly 266 distinct
native component transcripts (133 ML-DSA-65 and 133 SLH-DSA-SHA2-128f).
For each of OpenSSL 3.5.10 CLI and in-memory default-provider library,
separate invocations of the existing Boolean verifier and observation candidate agreed:
266 genuine accepted and 266 one-bit altered signature components refused.
Malformed signature and empty message also refused. Actual native Boolean
authorization remained false under deliberate injection of CLI TimeoutExpired
and memory-wrapper OSError. After restoration, the exact genuine component
was accepted and the altered component refused. Opaque nonzero/false/error
cases remained unclassified. The CLI signal status was synthetically injected;
no naturally occurring provider failure was claimed.

In a second executed real loopback HTTP experiment, each backend received the
same two native H66 packets (genuine, single-bit altered) in a complete
snapshot. The original unchanged-manifest skip suppressed the genuine packet
after an explicitly injected interruption. The outcome-bound pending
research arm re-dispatched its exact bytes on the next unchanged poll;
both genuine signature components passed, the altered packet was refused
once and never placed in pending. Each arm per backend measured identical
55,709 response-body bytes, 207 request-target bytes, four requests and two
unchanged polls. Candidate made three native packet dispatches vs two,
not extra network traffic. Pending emptied after successful authorization.

## Boundaries

This is the actual native Boolean validation path with a separate instrumented
research dispatch, not a deployed Peer or full multi-peer qualification.
Deliberate injected faults do not establish naturally occurring error
frequencies, comprehensive error classification, or recovery from every
provider failure. In particular refused-unclassified is intentionally not a
negative-cache authority: an uncertain refusal may be transient. The
instance-local observation scope does not qualify concurrency or arbitrary
provider internals. The transport's completion and context handling must
still be tested in real peer integration, and persistent/repeated
interruption and adverse workload costs remain relevant.

No operational acceptance, independent custody, real SOV, or production
qualification claimed. All 163 full operational cases remain HOLD. C$0.

## Reproduction

Run from the exact mixed-lab research module directory using the authenticated
historical key-free H66 evidence and installed exact pinned native runtime:

`python verify_committee_verifier_outcome.py H66_HISTORY --memory /absolute/path/to/libcrypto.so.3`

`python verify_committee_outcome_pending.py H66_HISTORY --memory /absolute/path/to/libcrypto.so.3`

The named local library must be OpenSSL 3.5 or newer. Results below preserve
exact measured outcomes; no signing keys are included.
