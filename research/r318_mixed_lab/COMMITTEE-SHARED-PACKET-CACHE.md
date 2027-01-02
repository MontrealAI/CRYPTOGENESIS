# COMMITTEE Ω — reuse already authenticated signed packet contents

Separate signer-free research using the genuine original H66 evidence of
[the verified 49-peer first-proposer-loss trial](https://github.com/MontrealAI/CRYPTOGENESIS/blob/454f7856863c27dfc333b7c50f767a3730fa8324/research/r318_mixed_lab/COMMITTEE-FORTYNINE-CHANNELS-VIEWCHANGE.md).
The candidate reduces redundant downloads of identical signed packet
objects from multiple remote endpoints. It shares only bytes admitted
by the native verifier in the same parent/roster context, not authority
or votes. Existing channel bounds, native codec, signatures and quorum
requirements are unchanged.

## Matched real HTTP retrieval, constructed endpoint schedules
133 genuine signed packet objects (266 signature components) reconstructed
from the actual H66 timeout, proposal, prevote, precommit and application
certificates were authenticated. Thirty-three modeled remote endpoint
snapshots were served over actual loopback HTTP. The per-endpoint delta
cache previously qualified is the control. Both arms have identical
native verification for distinct exact objects; only the candidate can
reuse verified raw contents between endpoint receivers. All 19,873
packet readbacks matched exactly in each arm (same transcript hashes).
The schedules were constructed from genuine material, not recordings
of actual 49-peer network traffic.

| Snapshot cadence | Prior body + request-target bytes | Cross-peer cache | Reduction | Requests prior → candidate |
| --- | ---: | ---: | ---: | ---: |
| Late snapshots twice | 91,426,805 | 4,305,109 | 95.29% | 199 → 103 |
| Progressive formation | 91,449,750 | 4,327,953 | 95.27% | 364 → 265 |
| Reordered endpoint polling | 91,426,805 | 4,305,109 | 95.29% | 199 → 103 |

All 133 distinct native objects admitted in each scenario and arm.
A corrupted shared object was refetched exactly. A correctly rehashed
altered signed packet was transport-readable but native-invalid, and
was refused from the shared pool. Endpoint scope, authentic membership,
native duplicate checks and failure-closed behavior remain mandatory.
The benchmark's shared pool is scoped to one authenticated native height;
no universal memory or adversarial DoS qualification is established.

These are measured response body and HTTP request-target bytes in a
specific matched constructed schedule, not complete TCP/TLS bandwidth,
field throughput, CPU superiority, live deployment or universal optimality.
The previous independently reported measured actual49 controller traffic
is distinct and not extrapolated or replaced. The candidate is not
integrated into the live peer controller in this evidence.

No protocol deployment, financial activation, independent operator or
production claim. All 163 formal operational cases HOLD. C$0 incremental.
