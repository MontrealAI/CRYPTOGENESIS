# COMMITTEE Ω — actual 32 local Store bootstraps

A separate exact R3.18-bound valueless TEST fixture enrolled 35 genuine
disposable cryptographic identities across 32 synthetic operator labels, then
certified native committee transitions 4 → 7 → 32. H43 was certified by the
predecessor 3-of-4 quorum and H48 by the predecessor 5-of-7 quorum. H48 was
1,158,155 canonical bytes, under the existing native 2 MiB limit. Successor
quorum was 22-of-32.

Thirty-two actual local processes each independently retrieved and replayed
48 directly certified blocks into a native durable Store. Their 32 distinct PID
status readbacks and 32 bootstrap records agree on exactly the H48 native tip
and state commitment. Common-administration local bootstrap completed in
290,980 ms. This is not evidence of 32 independent real operators.

A new detached CLI examination replayed the entire 48-block history,
reconstructed all registry and operator-group commitments and independently
checked the signature material and balances. It accepted all 1,100 genuine
signature components, rejected all 1,100 one-bit alterations and eight other
tampered transitions, and conserved exactly 1,000,000,000 TEST.

**The executor disconnected before either proposed H49/H50 peer round was
retained as a certified block.** The H49 signed command exists in the private
record; there is no retained native or peer settlement certificate. We do not
assert it settled, failed consensus, or advanced beyond H48. The earlier
20-peer 14-of-20 payment and 13-of-20 hold/resume results remain separate
verified histories. Initial V1 harness failure (an incorrect HTTP status
comparison) is also preserved separately; V2 corrected only that comparison.

These results establish native admission and exact local bootstrap at 32,
not 32-peer payment throughput, liveness, field custody, production parity,
or a universal optimal quorum. All existing codec and native acceptance
constraints remain unchanged. Frozen R3.18 and its 163 full operational HOLD
dispositions are unchanged. C$0 incremental expenditure.

Detached reproduction: `python verify_committee_thirtytwo_bootstrap.py <retained-private-V2-history>`
