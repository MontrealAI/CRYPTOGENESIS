# Consent-bound opening relay — distinct local TEST research

A previously certified commitment authenticates the exact corresponding
opening. Requiring every contributor to sign again after the opening is
available adds a discretionary veto, without adding integrity to a valid
opening. The separate source-pinned V2 candidate preserves all contributor
signatures at commitment, validates every opening, and preserves ordinary
Founder/operator/Governor/reviewer authority, predecessor finality and
incoming quorum/entrant consent. It permits relay of the exact openings
without any fresh checkpoint-contributor signing capability.

This is not a claim of independent unbiased randomness, permanent non-reveal
recovery, independent custody, field operation, or deployed consensus. If any
opening itself is unavailable, rotation remains pending; ordinary payments
continue under the predecessor. No redraw or fallback seed is introduced.

A first separate run certified and independently replayed H1–H15 but its three
incoming replicas did not synchronize in the 30-second local fixture
observation window. The failure is retained, not overwritten. V2B uses the
same distinct source-pinned rules, and allows up to 120 seconds for local
harness observation of full-history transfer, separate from all protocol
round and finality deadlines. No threshold, membership rule or certificate
constraint was weakened.

V2B actual local seven-peer run: 24 blocks; 4→7→4→7 active roster,
3→5→3→5 quorum, a payment after each transition. Three fully revealed
decisions were built with every checkpoint contributor signing capability
removed. Missing commitment signatures, incomplete or wrong openings,
attempted redraw, missing ordinary authorization, premature rotation, and
parked keys were refused. Independent native and round replay with direct
OpenSSL CLI verified 846 genuine signatures and rejected 846 one-bit
mutations; 15 additional transition and 72 round-seal mutations refused.
Compared with the distinct preceding 24-block exercise, these three relay
decisions omit six native signatures each: exactly 18 fewer (two signature
families × three contributor identities × three decisions). This is an exact
fixture comparison, not a performance guarantee.

All 24 independent balance comparisons preserve 10^18 atoms (one billion
valueless TEST); no ownership or frozen constitutional source changed.
Historical lab origins remain distinct; no real SOV, public launch or
independent field custody is asserted.

Run within the authorized, exact source-bound R3.18 fixture environment:
```sh
python peer_registry_relay_lab_v2b.py ../peer-registry-relay-example private-source/R3.18-source-commitments.json
python verify_peer_registry_relay.py ../peer-registry-relay-example
```

Private source commitments and raw signed archives are not included in this
public research note. See the detached aggregate for the exact origin/tip.
