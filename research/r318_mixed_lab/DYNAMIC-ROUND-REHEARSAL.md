# Sustained native rounds across constitutional validator succession (research)
This local experiment composes the exact existing R3.18 mixed membership adapter and native chained Peer consensus. It deliberately uses one common administrator and the prior fixture's **ordinary one-for-one voluntary Class C** authority, not production activation. It does not establish cross-host exclusive custody, actual independent reviewers, live witness service, public admission or the full 163 qualification cases.

Run in the same exact offline R3.18 runtime prepared by `prepare.py` with the pinned four qualification modules; copy `dynamic_round_lab.py` and `verify_dynamic_round.py` beside the earlier mixed research sources. From the runtime:

```sh
python -B dynamic_round_lab.py /path/to/new/private-history private-source/R3.18-source-commitments.json
python -B verify_dynamic_round.py /path/to/new/private-history
```

The original signed initialization, separate TEST identity, exact proposal input, native states and signed round seals remain private. The incoming process first verifies the complete chain of round seals using the current certified predecessor roster; then the original native Store's `install_member` validates the entire native block prefix, terminal commitment and the exact wallet. No direct quorum-worker substitution, new signer on the original H15 history, or admission bypass is used. Retired Store remains historical/read-only. The detached check derives the roster anew at each predecessor, independently verifies dual-family round and native finality signatures using OpenSSL, rejects one-bit modifications and modified seals, and checks the old signed successor vote fails under the new authority.

Perpetual qualification continues; a finite laboratory rehearsal is not evidence of indefinitely operating or independently controlled live nodes. All operational HOLDs remain in force.

## Observed runs (December 30, 2026)

- Attempt 1: nine certified blocks, including Class-C replacement. Retired Store correctly threw "this node has no signing role"; the original harness caught only LedgerError, so execution stopped. Original failure and prefix retained.
- Attempt 2: ten certified blocks, H9 replacement and H10 actual successor certificate v1/v2/v5. Fresh detached verifier confirmed 208 original signatures (including the retired signer's cryptographically valid but inadmissible vote), 208 altered signatures refused and 31 altered seals/retired-vote tests rejected. The stock 30-second startup observation deadline expired when v3 reopened its nine-height durable archive; no complete-run PASS claimed. Original failure and exact prefix retained.
- Attempt 3: increase only the enclosing harness startup observation window to 120 seconds; no native consensus, authority, proof or vote timeout change. Observed cold-start times approximately 49 and 48 seconds, confirming the previous timeout was too short. Actual persistent incumbents v1/v2; H9 predecessor handoff, H10 successor v1/v2/v5 (round 2), cold rejoin v3 and cold restart v5, H11 new payment. All four successor stores agree. Detached verifier independently verified 240 original signatures (including retired inadmissible vote), refused 240 bit mutations and 34 altered seals/retired-vote tests. Exactly 1B TEST conserved. No operational commissioning.
