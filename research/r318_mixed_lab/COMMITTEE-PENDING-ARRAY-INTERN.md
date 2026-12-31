# COMMITTEE Ω — exact immutable retry-array reference reuse

The shared approved cache and endpoint-specific pending retry mechanism
already preserve native authority. Earlier array measurements explicitly
excluded PendingDispatch.current, pending, and snapshot allocations. This
research quantifies and reduces those **additional** allocations with no
change in wire, native dispatch, authorizations, pending membership,
snapshot validity or rejection behavior.

The candidate uses reference identity only after verifying exact equality
of all current and pending packet bytes against the same complete endpoint
transport snapshot. A native-refused packet can share its own transport
array but never enter the approved pool. No generic crypto-refusal memo,
cross-context reuse, approved pruning, new caps or retry changes are
introduced. Atomic session replacement remains unchanged. The added
reference checks have an unmeasured CPU cost; equal native dispatch counts
are not a CPU comparison.

## Matched native observation

Both arms use the previously qualified shared approved pool plus pending
exact retry, with identical actual signer-free native H65 observer Peer,
OpenSSL CLI and loopback HTTP; three constructed endpoint snapshot
sequences include deliberate local verifier timeouts, an invalid HTTP
index, unchanged successful retry, and changed snapshots that remove and
restore the altered packet. The original H66 signed timeout corpus yields
the original 33 native-admitted packets and persisted round 0 → 1 journal.
No new vote or block, H65 unchanged. Both arms independently refuse the
same mutated packet, and a fresh replacement native Peer at the same
authenticated context re-fetches and re-authorizes the full quorum.

| Metric (before fresh replacement) | Baseline shared pool | Equal-array intern |
|---|---:|---:|
| scoped HTTP requests | 15 | 15 |
| response body bytes | 1,030,696 | 1,030,696 |
| request-target bytes | 2,715 | 2,715 |
| actual native dispatch calls | 171 | 171 |
| shared native-approved reuse hits | 34 | 34 |
| distinct approved-pool/channel raw-array bytes | 982,615 | 982,615 |
| extended retained raw-array references | 245 | 245 |
| extended retained distinct arrays | 109 | 39 |
| extended retained and peak raw-array bytes | 2,900,261 | 989,621 |
| pending/current reference replacements | 0 | 171 |
| exact recovered native timeout packets | 33 | 33 |
| deliberate local verifier interruptions | 2 | 2 |
| same-context replacement requests/body | 2 / 903,989 | 2 / 903,989 |

Exact savings 1,910,640 retained and peak array bytes (65.88%) within
the **expanded** measured category: approved pools, channel packet
arrays, pending/current packet arrays, pending snapshots and last
complete snapshot arrays; identity-deduplicated across the local session.
Parsed packets, native inbox/store, Python allocation overhead, receiver
metadata, server arrays and total RSS remain outside this metric.
No compute, latency, network throughput or independent field performance
claim is made. Both arms use exactly the same complete native rejection
and retry semantics.

Source result SHA-256:
`bc4b53468742efd8ed61892bb53edb89916accd63935948331b2e7dfceaae5ed`.

Reproduce with the exact archived H66 key-free history and pinned
research environment:
```sh
python verify_committee_pending_array_intern.py PATH_TO_H66_HISTORY
```
All prior operational HOLDs preserved; no signing, production, real
SOV, changes to original certified history or incremental expenditure.

A second fresh entire run reproduced the result byte-for-byte.
