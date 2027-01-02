# COMMITTEE Ω — incremental packet retrieval

A distinct research-only transport optimization using the genuine signatures
of the already qualified [32-peer H49 framed first-proposer-loss history](https://github.com/MontrealAI/CRYPTOGENESIS/blob/fd57352d8d32a808128f67cc35e62e7055d7e1d1/research/r318_mixed_lab/COMMITTEE-THIRTYTWO-FRAMED-VIEWCHANGE.md).
The native verifier authenticated 89 exact packet objects reconstructed from
the original timeout, proposal, prevote, precommit and application evidence
(178 signature components). The tested snapshot cadences are constructed,
not observations of the original network's traffic.

Instead of retransmitting a complete packet batch when even one signed
packet changes, publish a content-addressed packet manifest, request only
missing exact objects in native-codec-bounded groups, validate lengths,
hashes and canonical bytes, and retain only the last complete snapshot.
The native Peer.receive path still determines whether a packet is authorized.
A stale valid manifest is not an authenticated freshness assertion. Failure
of a changed snapshot cannot poison the prior complete cache; local cache
corruption is repaired by exact refetch.

## Two matched real loopback HTTP executions
Both executions used the same 89 actual signed packets with the same
constructed arrival sequences. All 5,303 packet readbacks in each run
matched exactly between the prior framed transport and the delta candidate.
All measured scenario counts and bytes were identical between runs.

| Constructed cadence | Prior response bodies | Delta response bodies | Body + request-target reduction | Requests prior → delta |
| --- | ---: | ---: | ---: | ---: |
| Quiet repeated snapshot | 73,301,520 | 2,691,155 | 96.32% | 90 → 32 |
| Progressive formation | 35,442,492 | 2,564,714 | 92.75% | 69 → 44 |
| Snapshot churn | 36,784,444 | 14,045,182 | 61.73% | 48 → 33 |

The percentages include response body and HTTP request-target byte lengths,
not all HTTP headers, TCP, TLS or measured wall-clock throughput. They do
not establish field bandwidth, CPU savings, resource-optimal packet
transport or deployed protocol performance. The cadence may differ in
an actual network.

Ten malformed/changed transport inputs refused, one validly rehashed
altered signed packet was refused by native verification, exact cache
eviction/recovery and local corruption repair passed. Initial component
refused local corruption; successor actively refetches and repairs it.
The initial result remains preserved separately. Existing 100 logical
packets and 2 MiB native codec bounds are unchanged in this specific
packet delta component. Actual larger committee composite channel transport
requires separate qualification. All operational cases HOLD, no native
protocol deployment, private keys or live financial activation. C$0.
