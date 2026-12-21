# Operator-local sponsor handoff (disposable TEST qualification only)

This is an inactive local module, not a listener or an activation procedure. It
uses the previous `adapter.Journal` and pinned #295 validators. It has no
connector to any existing wallet, AWS account, or operating chain.

A gateway may forward only the browser's public `{body, proof}` native grant
intent, then return only `{id, status}` to the same browser. The existing local
custodian must independently review and authenticate: native chain ID and
retained H2 tip, sponsor public-policy digest, current sponsor nonce, an exact one- or two-grant
limit, amount, registration fee and protocol validity. Pin the exact canonical
scope on the operator's side, not from the gateway or sponsor request.

Use `SponsorHandoff` inside the authorized private custody boundary. The
`verified_view` and `tip_at` callbacks must derive from stock verified native
history and a current witness checkpoint. `sign_sponsor` is the operator's
local signing callback for only that verified body; it never exports a key,
passphrase or custody file and must not directly send a transaction. A later
field host must bind the callback to the approved vault and start/STOP
authorization, enforce operator-local authentication, and ensure no parallel
writer can use the same sponsor nonce. This module does not add a remotely
accessible signer. The old one-use payment handoff is not reused.

Use the stock native `TransactionPool` as `enqueue_once`; native relay is one
explicit operator action after readback, not a background retry. Before a second
grant, the first exact reserved ID must be verified as finalized. After an
ambiguous enqueue, the journal supplies that exact ID and Unknown without
resigning or re-enqueueing. The independent receipt callback must check native
inclusion at the exact pinned chain and a current witness bundle; a transport
receipt, browser response, or pending queue observation cannot imply
Finalized. Close the authorized path and verify STOP; treat future commissioning
and public launch separately.

The authenticated #295 release already includes
`cryptogenesis.wallet_enrollment.SponsoredEnrollment`: a protected signer
callback and native pool, but its issuer-signed receive-card protocol and
custody fragments differ from this browser's direct native possession
proof. Its resume method can offer the retained envelope again. No stock
module is changed here.

## Reproduce accurately

Authenticate and extract #295 using merged [#296](https://github.com/MontrealAI/CRYPTOGENESIS/pull/296).
Stage the disposable `adapter.py` and pinned #290 `trial_grants.py` per the
adapter runbook. Add `operator_sponsor_handoff.py` and both test scripts in the same private work directory. Run:

```sh
umask 077
LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$STOCK/candidate/baseline:$PWD" \
  "$STOCK/python/bin/python3.12" test_operator_sponsor_handoff.py
LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$STOCK/candidate/baseline:$PWD" \
  "$STOCK/python/bin/python3.12" test_operator_sponsor_one_grant.py
```

Use OpenSSL 3.5+ and the original authenticated files. This runs four stock
local loopback TLS validators with generated keys and a synthetic certified H2.
The two-grant case makes two sequential grants and then a test payment. The
one-grant case awards one new wallet and pays the existing verified Alice,
rejecting a second grant and non-integer or out-of-scope grant counts (including
Boolean values). Both confirm operations by witnessed native replay, drop every
operation acknowledgment deliberately, and stop their four subprocesses. No operating credentials, real Safari, public
route, public opening, AWS or deployed network are exercised. Publish source
and redacted result only; never publish a journal, envelopes, vault or keys.
