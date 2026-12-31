# COMMITTEE Ω — do not permanently cache ambiguous cryptographic failures

A source-bound signer-free qualification using the actual genuine H66
certificate corpus of [the native intern-only trial](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c15aa0ad3acd24cd954dcfbcd8c8823fd2da3f17/research/r318_mixed_lab/COMMITTEE-FORTYNINE-INTERN.md)
and the archived native OpenSSL CLI verifier.

## One real interface ambiguity, reproduced by fault injection

The existing native OpenSSLCrypto.verify returns Boolean false both for
cryptographic invalidity and for CryptoError/OSError (including transport
unavailability or timeout from its subprocess runner). The ledger maps
false to "invalid cryptographic signature". This is a fail-closed native
verification result, not evidence that every false result is permanent.

We authenticated the genuine source corpus first. Then, for the same
genuine packet bytes, injected exactly one CryptoError at the actual
OpenSSL CLI verify runner boundary, matching the error type emitted for
unavailable/timed-out commands. The native check refused the valid
packet with "invalid cryptographic signature." Restoring the exact
unchanged backend and retrying the identical packet succeeded. A genuine
one-bit altered counterpart was refused with precisely the same native
message. No signer, generation of signatures, or changes to the original
history occurred. A naive negative cache persisting that failure would
incorrectly suppress the real valid packet. This is an explicit
fault-injection counterexample, not a report of an observed external outage.

## Conservative exact structural preflight

A research guard runs the actual unchanged non-application native
check_packet structural path through a proxy that stops at the
cryptographic authorization boundary. It distinguishes proven structural
refusal from "requires native cryptography" without treating the latter
as an admission or a negative cache candidate. Application-vote paths are
conservatively outside this component's scope. No cryptographic refusal is
cached, and no transport retrieval is skipped.

All 133 genuine H66 packets tested:
- 100 non-application objects reached the unchanged cryptographic boundary;
- 33 application-path objects classified as unknown to this preflight;
- zero genuine objects structurally refused.

Six concrete malformed variants provably failed the same deterministic
native pre-auth path: unknown validator, out-of-range round, unpinned
proposer commitment, unpinned vote commitment, unexpected field, missing
field. All six exact structural metadata records were memoized only in
the same source-bound process context (chain, parent, height, epoch,
roster, pinned proposals, round bound and field schema). A genuine and a
cryptographically altered packet were both excluded from structural
memoization. Unreferenced metadata was cleared from complete known
snapshot scope; changing to a different authentic H64 parent/context
cleared the cache and refused stale-context lookup.

This establishes a conservative preflight boundary and an ambiguity
counterexample. It does not yet establish transport-level safe selective
retrieval or a production detailed/tri-state crypto API. In a future
design, distinguish definitive structural refusal from native authorization
failure or transient verifier unavailability. Do not cache a general
cryptographic failure permanently merely because repeated bytes are equal.
No new native authority, quorum rule, signing, field custody or deployed
protocol. All prior histories preserved, 163 formal operational HOLD,
incremental expenditure C$0.
