# Same-origin H66 — sixteen stopped local validators return

Continuation of the exact [49 local peer first-proposer-loss V2 TEST history](https://github.com/MontrealAI/CRYPTOGENESIS/blob/454f7856863c27dfc333b7c50f767a3730fa8324/research/r318_mixed_lab/COMMITTEE-FORTYNINE-CHANNELS-VIEWCHANGE.md).
The original H66 payment and 33 actual locally formed native seals were
preserved. The first rejoin attempt was interrupted by executor transport
disconnection before new Store status readback. Its start marker remains
preserved. All 49 previous Store statuses remained intact (33 H66,
16 H65). The controller lock was available; a second attempt reused
the same exact origin, native Stores and unique disposable wallets.
No duplicate controller, new consensus vote or application vote.

Actual cold reopen in attempt two took 527,402 ms. Before synchronization,
33 native Stores reopened at H66 and sixteen stopped Stores at H65.
All sixteen returning processes actually fetched an existing original H66
bounded frame certificate over loopback HTTP, verified the full original
native certificate, and committed exactly the same native block. Their
source markers were peer-sync, the original 33 retained local-quorum.
All 49 genuine final native Stores agree on the same tip and state.
The original 33 complete frame hash inventories remain unchanged.

Detached verification replayed the original certified prefix, independently
verified all 49 actual complete seals and exact final native block,
49 cold and 49 final Store readbacks, and all 33 original seal hashes.
It rejected inclusion of the original payment intent a second time.
The controller observed zero new round journals for the returning peers,
and the detached verifier checks the preserved observation; private
signer or DB material is not exported. Exactly one billion TEST conserved.

Actual local framed peer-sync of the original signed H66 evidence is
verified. Existing native codec and quorum signature checks are unchanged.
This remains disposable common-admin loopback research; no independent
field custody, live operation, deployed production wire, real SOV or
native v1 oversized admission. All 163 formal operational cases HOLD,
W28 five PASS/six HOLD, C$0. Earlier failed and completed histories
remain separate; no protected record changed.
