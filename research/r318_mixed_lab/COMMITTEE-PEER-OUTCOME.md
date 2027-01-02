# COMMITTEE Ω — actual native peer recovery from repeated verifier interruption

31 December 2026 · source-bound, key-free TEST research. Existing native Peer,
pacemaker, journal, Store, signature and quorum rules are unchanged. No new
signed vote, block or financial effect. All formal operational cases HOLD.

## Actual native peer experiment

The authenticated historical H65 anchor was opened in separate native
observer Stores, with no validator keys or signing authority. Each actual
ChannelPeer was constructed with its pinned H66 proposal and an empty native
round journal. The public corpus consisted of the 33 original genuine round-zero
timeout packets and one single-bit altered packet from that same history.
Matched real loopback HTTP snapshots were used in both arms. Only native
`Peer.receive` exact inbox equality authorizes cache admission; the pending
candidate can re-dispatch exact bytes, never authorize by hash.

At the actual CLI verification subprocess boundary, a deliberately injected
TimeoutExpired selectively interrupted the first authentic packet. The existing
unchanged-manifest skip then retained only 32 authentic native inbox entries,
below the 33-member threshold, and the native pacemaker stayed in round zero.

With the research OutcomePeerReceiver and explicit local observation, the
first re-dispatch also failed closed under a second injected timeout. A malformed
subsequent HTTP snapshot did **not** cause a retry on an old snapshot. Once a
successful unchanged manifest was observed again, the original packet passed
native authentication, yielding the exact original 33-member quorum. The
altered packet was refused and was not retried.

| Actual observed metric | Prior transport | Outcome-bound pending |
|---|---:|---:|
| Original timeout packets in native inbox | 32 | 33 |
| Native round after pacemaker | 0 | 1 |
| Native timeout quorum journal persisted | no | yes |
| New votes | 0 | 0 |
| Native packet dispatches | 34 | 36 |
| HTTP requests | 5 | 5 |
| Response body bytes | 938,013 | 938,013 |
| Request-target bytes | 2,302 | 2,302 |
| Successful unchanged polls | 2 | 2 |

The native pacemaker itself persisted the original timeout proof. Closing and
reopening the actual round journal with the native ChannelPeer constructor
independently verified the same authentic 33 original packet identities and
resumed round one. Both observer Stores retained the exact original H65 tip;
no consensus/apply/send path was invoked to synthesize a settlement.

The first test harness invocation failed because its verification query used
a nonexistent SQLite column name (`record` rather than `proof`). The initial
source and error log are retained separately; corrected exact harness passed
without a native code or journal schema change.

## Boundaries

This qualifies one actual key-free native Peer receive and durable pacemaker
recovery path, not a multi-peer live deployment, naturally occurring failure
rate, comprehensive provider error classification or production admission.
A generic native refusal stays unclassified, not a permanent negative-cache
proof. Pending is only retried after a successful observed unchanged
snapshot, never merely because a fetch returns an empty list. A changed
complete snapshot binds exact current packet membership; new peer contexts
require new receiver state. Remaining work includes full live peer integration,
independent administration, cross-host and prolonged failure/DoS tests.
No real SOV, financial activation or operational qualification. C$0.

Reproduction with authenticated key-free H65/H66 fixture:
`python verify_committee_peer_outcome_receiver.py H66_HISTORY`
