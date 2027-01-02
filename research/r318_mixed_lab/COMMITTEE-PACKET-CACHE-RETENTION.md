# COMMITTEE Ω — identical authenticated content should occupy memory once

Three matched signer-free real loopback HTTP arms exercise exact lifetime
cadences constructed from the 133 authenticated genuine signed H66 packet
objects of [the actual shared-cache TEST trial](https://github.com/MontrealAI/CRYPTOGENESIS/blob/6ec5677a9ef35d18b29a07789cd4445ad3119963/research/r318_mixed_lab/COMMITTEE-FORTYNINE-SHARED-CACHE.md).
All three use the same existing channel/codec bounds and native signature
checking. No field traffic or operational native-memory claim.

1. **Actual adapter-style baseline:** retain the native-admitted pool for
   one authenticated height, with its existing raw-pool cross-endpoint
   interning.
2. **Intern-only:** retain the same admitted objects, but ensure identical
   approved raw bytes and endpoint raw-pool entries reference the same
   immutable Python bytes object.
3. **Reference reclamation:** also remove only admitted transport objects
   no longer referenced by any complete current endpoint snapshot;
   re-fetch and native-reauthorize if an object returns. No arbitrary
   population/byte/time cap. Never remove native inbox votes, round
   journals, durable blocks or the other evidence used by consensus.

All 16,670 readbacks per arm matched with identical transcript digests
across the three schedules. The baseline includes the existing live
research adapter's raw-pool interning; measuring only separate receiver
arrays would unfairly inflate the memory advantage. The earlier
exploratory method lacking that control is preserved separately and not
used for the comparison.

| Constructed cadence | Baseline HTTP body + request-target bytes | Intern-only | Reclamation |
| --- | ---: | ---: | ---: |
| Stable then terminal | 4,317,847 | 4,317,847 | 4,317,847 |
| Relay churn and exact return | 4,327,582 | 4,327,582 | 7,989,501 |
| Progress then terminal | 4,006,515 | 4,006,515 | 4,006,515 |

Peak retained unique raw byte-array content at a complete sweep was
7,301,590 bytes in the adapter-style baseline and 3,650,795 bytes in both
candidates in every cadence: **50.00% reduction**. This measures the sum
of lengths of distinctly retained Python raw bytes objects across the
approved pool, raw-pool, and endpoint snapshots, not allocator overhead,
native Peer state, temporary objects, RSS, total node memory, CPU or
field performance.

Intern-only incurred identical body bytes, request-target bytes and
request counts in all three tests, and retained all 133 approved objects
until height/context closure. Reference reclamation retained only 33
currently referenced application packets (907,363 raw bytes) after
the sparse sweep, before later dropping all raw bytes at the empty
snapshot. Both earlier arms still held 3,650,795 approved bytes at that
point before the existing height closure. However, a return of older
contents caused **84.62% more scoped HTTP bytes** for reclamation than
the matched baseline in the constructed churn scenario. Therefore blanket
eviction is not universally efficient; intern-only is the preferred
default here. Selective reclamation requires an explicit memory/traffic
tradeoff, not an arbitrary TTL or claim of universal optimality.

Exact rehashed native-invalid packet was not admitted or promoted by
compaction. Exact approved raw identity was shared, unreferenced content
reclaimed, evicted evidence fetched and natively reauthorized when
requested again. No transport hash confers voting authority. Compaction
is scoped to an existing authenticated context and does not delete native
consensus memory or journals.

The final module supports both modes. The corrected two-arm run's exact
source is retained with the _v2 suffix; use those two files as
committee_packet_cache_reclaim.py and verify_committee_packet_cache_reclaim.py
in a separate checkout to reproduce that execution. The third-arm script
imports the final module and final verifier and uses the same genuine
history and constructed sequences. The two JSON results bind the same
origin, tip, and exact per-scenario readback count and transcript.

Research component only; not actual 49-peer memory measurement or a
deployed wire change. No independent field custody, production, real SOV,
or universal game-theoretic optimality claim. Frozen R3.18 and previous
histories unchanged; all 163 operational cases remain HOLD, C$0.
