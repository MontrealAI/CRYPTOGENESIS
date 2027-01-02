# COMMITTEE Ω — distinguish admitted evidence from unadmitted transport retention

A signer-free, matched real loopback HTTP test using the genuine signed H66
corpus from [the actual native intern-only trial](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c15aa0ad3acd24cd954dcfbcd8c8823fd2da3f17/research/r318_mixed_lab/COMMITTEE-FORTYNINE-INTERN.md).
The existing adapter retains all raw bytes from complete transport snapshots,
even when the native authorization callback has refused the content. Only
exact native-admitted contents enter the shared approved pool. These are
different retention classes.

The candidate runs after complete endpoint snapshot reconstruction and
dispatch to the same native context. It retains every approved object, interns
identical raw arrays and discards only receiver/raw-pool bytes not equal to
an exact native-approved byte string. It does not change the approved pool,
signature or quorum checks, native inbox, journals, finality, message bounds,
or authenticated-height lifecycle. Existing unchanged-manifest skipping remains
unchanged after dispatch. A changed snapshot must refetch missing bytes.

## Matched observations

133 genuine signed packets authenticated; 198 distinct rehashed one-bit binary
signature mutations independently refused by native checking. Six constructed
endpoint identities, not actual separate adversaries. Every readback transcript,
native acceptance/refusal count and exact approved digest set matched between
the two arms across all three cadences (8,556 readbacks per arm, 2,970 repeated
altered packet refusals per arm). All 133 genuine objects retained.

| Constructed cadence | Baseline retained raw byte-array peak | Candidate peak | Baseline scoped HTTP bytes | Candidate scoped HTTP bytes |
| --- | ---: | ---: | ---: | ---: |
| Genuine only | 3,650,795 | 3,650,795 | 3,892,087 | 3,892,087 |
| Stable mixed invalid contents | 6,366,713 | 3,650,795 | 20,391,248 | 20,391,248 |
| Invalid reappearance/churn | 6,366,713 | 3,650,795 | 53,271,428 | 69,606,746 |

In both mixed cases post-sweep retained nonadmitted raw bytes reduced from
2,715,918 to zero while all 133 exact genuine objects remained admitted.
The corresponding total retained distinct raw-array peak reduction was 42.66%.
No additional transfer or requests appeared in the stable mixed case (38
requests each) or genuine-only (23 requests each). In deliberately constructed
invalid reappearance churn, scoped transfer increased 30.66%, requests
86→104, because complete manifests with omitted old objects were reconstructed
again; the cost is visible, not hidden.

"Scoped HTTP bytes" means packet HTTP response-body bytes plus request-target
bytes through this measured component. Raw byte-array retention means unique
retained Python byte objects in the approved pool, raw pool and channels
after a sweep. It excludes temporary arrays, decoded objects, metadata,
native process RSS, native inbox, total TCP/TLS wire bytes and CPU.

Post-dispatch retention is an optional research policy; unconditional
deployment is not justified by these three synthetic cadences. In particular,
a malicious endpoint can churn; memory protection is not total adversarial
load resistance. Prefer non-eviction for approved contents, and evaluate the
nonadmitted-content retention tradeoff separately. A future negative-content
cache would require source-bound verification of rejection context, without
ever treating a hash alone as native authority.

The first attempted run failed on the fresh executor's missing Wasmtime
dependency, which was restored offline from the exact pinned wheel. The second
attempt failed before HTTP because the mutation fixture treated the actual
base64 signature as hexadecimal. The final run strictly decoded the base64,
flipped one binary bit, and canonically re-encoded. Both earlier failure logs
are preserved privately; no measurements from either were used.

This is common-administration research, not a deployed native adapter,
independent operator, field throughput, or production/real SOV activation
claim. Prior exact origins unchanged, all 163 operational qualification
cases remain HOLD, incremental expenditure C$0.
