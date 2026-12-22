# Finite starter grant — disposable TEST candidate only

Existing 100 TEST flows remain unchanged unless an independently pinned starter policy is explicitly supplied. The 25 TEST candidate uses the original native registration fee (14 TEST) and leaves the original v3.3.3 runtime and Genesis intact. No wallet UI, listener, gateway route, live balance, custody, or public funding policy is changed by this PR.

The operator-side candidate scopes one sponsor, chain, sponsor nonce range, per-wallet amount, expected Genesis registration fee, and reserve floor. The exact input digest binds the durable journal. Inside its existing immediate transaction, the candidate checks the certified sponsor balance and nonce, maintains existing unique account/transaction/nonce reservations, and consults an independently verified exact receipt before advancing to the next reservation. An unconfirmed operation counts and cannot be silently retried or freed. The opted-in journal refuses the old sponsor path and a different policy on reopen. All use of the scoped sponsor must share that one exclusive durable journal; independent writable copies are not safe. This candidate does not implement an authenticated operating scope, journal migration, or recovery after loss of the entire journal. Preserve STOP on these conditions.

## Reproduce

Use the authenticated v3.3.3 TEST archive, Node 22 and the same disposable files, PYTHONPATH and library environment described in [the existing fixture README](README.md). On this exact branch rerun `test_fresh_adapter_native.py` with the authenticated archive's `candidate/web` argument. The existing browser/100 TEST fixture and the appended candidate must both pass. Candidate assertions cover exact 25+14 accounting, conflicting reservation and same-ID reopen while dispatch is held, lost acknowledgement, fail-closed receipt lookup, changed policy, wrong amount/fee, exhausted cap and reserve, and full native replay conserving 10,000 TEST.

## Before any public opening

1. Review a concrete, finite tranche on a freshly certified balance and disclosed reserve; count all outstanding holds. The 25 TEST figure is a candidate, not an approved live grant. A 39 TEST certified sponsor debit covers the grant and registration fee. Provider cost is a separate C$0 check.
2. Bind the exact configured grant amount consistently through browser signing and public ingress without modifying the established private flow. The existing browser and private gateway still construct/check 100 TEST. Qualify fair availability under load; this tranche protects the reserve but does not establish unique humans or prevent a batch from filling quickly.
3. Connect the reviewed sponsor boundary to an authorised serving path with no sponsor or recovery secrets at the edge; prove a genuine new visitor's grant, browser-signed payment, native receipt recovery, safe shutdown and end-to-end C$0 envelope. Obtain separate Founder approval before exposing the public route.
