# COMMITTEE Ω — shared admitted packet reuse with endpoint-bound interruption recovery

This source-bound research combines the exact local native outcome receiver
from [the preceding four-peer work](https://github.com/MontrealAI/CRYPTOGENESIS/blob/a8fa509cda1db7a8cfad606dd8ddb9fe7c7aa367/research/r318_mixed_lab/COMMITTEE-LIVE-FOUR-OUTCOME.md)
with the earlier approved-object transport pool and intern-only retention.
It does not change wire or native ledger/consensus authorization.

## Matched experiment

Authenticate and replay the preserved H65 checkpoint and H66 signed corpus
from the separate 49-local-peer history. Two arms use actual native
signer-free Peer.receive, SQLite journals, OpenSSL CLI verification, and
actual loopback HTTP; both have the existing explicit fault retry. The
candidate shares only exact native-inbox-admitted bytes between endpoints of
one Peer object in the same rule context. Each endpoint retains its own
transport snapshot, pending retry state, counters and exact re-dispatch
requirements. Intern equal raw arrays to approved bytes without pruning
approved entries inside the native height. These are three constructed
endpoint snapshots, not three independently operated validators.

Both arms inject two explicit local verifier timeouts on the original
packet. A second endpoint contributes the other 32 original signed timeout
packets without inheriting the first endpoint's retry. An invalid HTTP
index cannot trigger stale retry; the unchanged successful first-endpoint
snapshot recovers the exact original packet. The complete 33-packet original
native quorum persists and advances round 0 to round 1. A one-bit altered
packet never seeds the approved pool. The fresh same-context replacement
Peer starts with an empty independent native journal; it must re-fetch and
re-authorize all original packets rather than reuse old approved/pending
state. No new vote or block; unchanged H65 state and tip.

| Scope | Per-endpoint approved pools | Shared approved session |
|---|---:|---:|
| HTTP requests | 12 | 12 |
| HTTP response body bytes | 1,924,916 | 996,857 |
| HTTP request-target bytes | 4,798 | 2,588 |
| Native dispatch calls | 104 | 104 |
| Cross-endpoint approved reuse hits | 0 | 34 |
| Retained distinct pool/channel raw-byte arrays | 3,739,395 | 982,615 |
| Reference interning replacements | 0 | 33 |
| Native original timeout packets | 33 | 33 |
| Explicit local interruptions | 2 | 2 |
| Same-context replacement requests / response-body bytes | 2 / 903,989 | 2 / 903,989 |

48.21% fewer response-body bytes and 73.72% less retained pool/channel
raw-array memory for this matched sequence. This is **not** total process RSS:
pending current/snapshot bytes, native inbox, parsed objects, allocators,
journals, server arrays and HTTP framing are excluded. The same number of
native dispatch calls is not a measured CPU comparison. No claim of
correlated-adversarial field traffic, performance at arbitrary scale,
unbounded cache eviction safety, or universal optimality.

## Reproduce

Use the exact historical key-free H66 archive, prior research Python
environment and repository modules. From the isolated research directory:

```sh
python verify_committee_shared_outcome_session.py PATH_TO_VERIFIED_H66_HISTORY
```

The result contains the 33 exact native packet fingerprints per arm and
the replacement-peer readback comparison. No private keys, new financial
authorization, production activation, actual independent field custody or
operational case qualification. All prior operational HOLDs remain.

Source result SHA-256:
`be58522929b0a8671ff7e2c34d7e297f00966833dc0e0a0b10b7df729667407f`.

A second fresh run produced a byte-identical JSON result with the same SHA-256.
