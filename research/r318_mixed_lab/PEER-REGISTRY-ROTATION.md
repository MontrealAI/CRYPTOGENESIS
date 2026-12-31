# Peer-driven counted-registry rotation — R3.18 research

This is a **separate local, valueless, common-admin TEST origin**. It composes
the prior source-bound RegistryBound transition rules with the existing native
round peers and persistent Store. Its finite 24-block journey is not a protocol
population limit. No production rule, frozen constitutional text, field custody,
live network, or old TEST history changed.

Reproduce with the same environment and private source-commitment input as the
other R3.18 laboratories (never publish private source material):

```sh
python peer_registry_lab.py ../peer-registry-example private-source/R3.18-source-commitments.json
python verify_peer_registry.py ../peer-registry-example
```

The exact observed run enrolled seven eligible identities, with four active.
The predecessor committee certified each membership change. Native round peers
certified actual subsequent payments: 4→7 (quorum 3→5), 7→4 (5→3), 4→7 (3→5).
The initially new members authenticated the entire prior native/round history
from peers. After a smaller selection, removed committee members remained
enrolled but parked; their signing keys were unloaded, one restarted into its
same pinned store, and a valid old-key vote was refused under the new roster.
Reselection admitted these same roles without changing their identities or
ownership; H24 included three reselected signers. No single registry identity
outside the current active committee could count toward a native vote.

When one committed entropy contribution was withheld, the incomplete reveal,
attempted redraw and premature rotation were refused. An ordinary payment still
settled under the prior committee while the pending commitment remained
unchanged. This demonstrates **payment continuity while a rotation is blocked**,
not liveness of rotation if one contributor never reveals, nor a genuinely
independent unbiased entropy beacon. Committee sizes in this fixture are not
claimed statistically optimal. The existing actual counted registry and
proof-verification limits remain unchanged. Independent operators, remote
anti-cloning, independent entropy, permanent non-reveal recovery, field
availability and large-scale contention require further qualification.

Detached native and round replay and separate OpenSSL CLI verification:
24 certified blocks, 488 native/authorization and 376 round signatures (864
total), 864 one-bit altered signatures refused, 12 additional altered
transition cases and 72 altered round seal cases refused, 24 independently
checked balance deltas, 1,000,000,000 TEST conserved. All signatures and state
are actual, not simulated cryptographic counters. The private raw archive is
retained separately. The public aggregate is `peer-registry-results.json`.
All 163 full operational decisions remain HOLD. C$0 incremental.
