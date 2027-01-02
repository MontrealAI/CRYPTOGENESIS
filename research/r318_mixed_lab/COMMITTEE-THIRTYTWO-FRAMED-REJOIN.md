# Same-origin H49 framed peer-sync after cold restart

Continuation of the exact distinct 32-peer first-proposer-loss TEST history
[verified at fd57352d](https://github.com/MontrealAI/CRYPTOGENESIS/blob/fd57352d8d32a808128f67cc35e62e7055d7e1d1/research/r318_mixed_lab/COMMITTEE-THIRTYTWO-FRAMED-VIEWCHANGE.md).
The original H49 round-one certificate and all 22 actual locally formed
native seals were preserved. Ten previously stopped H48 native Stores
were restarted alongside the original 22 H49 Stores, using the same
unique disposable local wallets and exact authenticated 48-block prefix.
No new consensus round or application vote was permitted.

Actual cold reopen across all 32 processes took 344,764 ms. Before
sync, 22 native Stores reopened at H49, ten at H48. After release of the
transport-only poll barrier, each of the ten lagging processes actually
retrieved an existing H49 bounded component seal over loopback HTTP,
authenticated the full original native certificate and committed that
same native block. Each reported peer-sync; the 22 original stores
retained local-quorum and the exact original seal bytes.

Detached re-examination replayed every native prefix block, checked
the exact original command, all 32 cold boot and final native state
readbacks, all 32 complete seals, all 22 original component hash
inventories and the same final native block. The original intent could
not be included again. The controller observed zero new round journals
in the ten returning Stores; the detached verifier checks the preserved
controller observation, not private signer journals. Exactly one
billion TEST remains conserved. No additional SOV, no new block, no
duplicate payment and no authority change.

This is actual framed peer-sync of the authentic originally over-limit
composite seal under unchanged native verification, beyond the
earlier signer-free HTTP transfer test. It remains common-admin
loopback research: no independent field custody, deployment, cross-host
fencing, native v1 oversized message admission or production acceptance.
All 163 formal operational cases remain HOLD, W28 five PASS/six HOLD,
C$0 incremental. No protected or previous history modified.
