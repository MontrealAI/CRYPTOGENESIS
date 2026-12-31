# COMMITTEE Ω — separate complete transport from completed native dispatch

A source-bound signer-free real loopback HTTP experiment using the actual
H66 signed corpus from [native intern-only TEST research](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c15aa0ad3acd24cd954dcfbcd8c8823fd2da3f17/research/r318_mixed_lab/COMMITTEE-FORTYNINE-INTERN.md).
The prior [native verifier fault-injection](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c59c0f1ccd65366478a8256fe53e3f2006b94d2d/research/r318_mixed_lab/COMMITTEE-PACKET-STRUCTURAL-NEGATIVE.md)
showed that a transient OpenSSL runner error and a genuinely altered
signature can both produce the same native invalid-signature result.
Do not permanently cache a generic cryptographic refusal.

## Existing research-adapter hazard reproduced

We served an unchanged complete HTTP manifest containing one genuine
native H66 packet and a separately rehashed one-bit signature mutation.
Both arms independently injected a single explicit CryptoError at the
actual OpenSSL CLI verification runner boundary while dispatching the
genuine packet; this is an artificial fault injection, not a recorded
external outage. The unchanged native verifier failed closed for it and
also rejected the altered packet. The existing SharedChannelReceiver
then skipped both repeated unchanged complete manifests. Neither packet
was in the approved pool: the genuine one remained undispatched after
the backend recovered. A complete, exact transport read is not
necessarily a successfully completed native dispatch.

## Separate pending-dispatch component

Keep an exact previously fetched packet pending only when a locally
observed explicit verifier interruption makes retry appropriate. Bind
its canonical bytes to the exact current complete transport snapshot
and authenticated native context. On unchanged snapshot, re-dispatch
only that exact pending packet without refetching or signing anything.
Clear pending on resolution, on absence from a subsequent complete
snapshot, or context change. Never queue unknown bytes; do not infer
retryability from a generic cryptographic refusal.

In the measured candidate, the unchanged manifest still skipped both
network readbacks; the genuine exact pending packet was retried once
when the backend returned and was accepted natively. The altered
counterpart was checked once and never admitted or queued.

| Scoped measured counter | Existing research receiver | Explicit pending candidate |
| --- | ---: | ---: |
| Genuine approved packets | 0 | 1 |
| Altered approved packets | 0 | 0 |
| Native authorization calls | 2 | 3 |
| Packet HTTP response-body bytes | 55,709 | 55,709 |
| HTTP request-target bytes | 207 | 207 |
| HTTP requests | 4 | 4 |
| Unchanged manifest polls skipped | 2 | 2 |

Exact snapshot absence removed pending; changed authenticated context
(H64 versus H65 parent) could not carry pending forward; unknown packet
was not eligible. No native vote/quorum, signature verifier, wire, journal,
ledger or authority rules changed.

The explicit transient classification here is locally observed at the
injected CLI backend boundary, not a complete native tri-state result API.
A production design must systematically distinguish observed temporary
unavailability from other native refusals (including ambiguous backend
nonzero exits and in-memory providers) without repeated hostile invalid
signature verification. The candidate is not integrated into a deployed
native peer; this result isolates its signer-free transport/admission
behavior. It is not a network-wide liveness, Byzantine, performance or
field custody qualification.

All prior histories preserved. All 163 formal operational cases remain
HOLD. No real SOV, financial activation, protected changes or incremental
expenditure (C$0).
