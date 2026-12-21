# Disposable Community TEST visitor adapter

**Inactive engineering fixture.** No server is started here. Do not use this
module against the deployed chain or with operating keys. No public route,
approval, sponsor custody, cost qualification or Pages change is included.

## Interface

Wire the candidate to a private disposable NODE fixture: construct
`Journal(path, chain_id, verified_view, submit_bytes, verify_receipt_by_id)`.
The trusted coordinator must supply a locally verified native view for the pinned
valueless TEST chain, an existing native submit path and a locally verified
receipt callback. A queue response is not finality. The journal directory must
be private, durable and exclusively controlled by the test operator; never
publish the database or its signed envelopes.

- **Fund:** call `grant_fresh(body, proof, sign_sponsor, sponsor=...,
  amount=..., max_grants=..., ttl_blocks=...)`. Derive the account from its
  canonical public policy; validate both native possession signatures, the
  configured sponsor, budget, actual nonce, native fees, the recipient’s absence
  and a bounded expiry. No pre-enrolled visitor roster. The existing two-wallet
  helper is preserved, not generalized or switched on. Use the funding policy
  only for the disposable chain; no suitable live sponsor is asserted.
- **Pay:** `payment(canonical_native_envelope_bytes)`. The native submission
  preview validates the signed transfer before making a reservation; the
  native submission service independently validates admission. This fixture
  does not provide production network authentication or request handling.
- **Verify:** `reconcile(txid)` reports Finalized only if the locally validated
  receipt callback supplies the exact requested ID. Missing, wrong or ambiguous
  data stays Unknown. Never infer accepted from a gateway acknowledgment.
- The journal reserves before dispatch. Identical repeats return the original
  ID without sending twice; changed intent and competing sponsor nonce refuse.
  A crash after reservation but before send can therefore remain Unknown; an
  operator must reconcile with durable native evidence before intervention.
  Do not delete a reservation or resend from an uncertain response.

The module still needs a reviewed HTTP binding, durable single-writer custody,
operator recovery for an unresolved reservation, abuse controls tied to the
finite TEST pool, and integration with a qualified browser build and eventual
approved live funding policy. This disposable test does not prove mobile Safari,
public readiness, real gateway withdrawal or the existing chain’s liveness.

## Reproduce from two clean source checkouts

Use Linux x86-64, Python 3.12, Node.js 24 and OpenSSL 3.5+ with its native default
provider. First authenticate the exact `community-00001-test-b1fe8530f7ee`
outer/inner release and extract the inner archive as described in the merged
[#296 runbook](https://github.com/MontrealAI/CRYPTOGENESIS/pull/296). Work in a new
private temporary directory; set STOCK to the extracted SOVEREIGN-Validator-TEST
path. Get BROWSER from the exact #297 Git checkout
`92a843838ae37264a742b490461d5cfd46fef15e` directory
`research/genesis_test/browser_return`; get GRANTS from exact #290 commit
`9ceb8d4d4c9c8399db577b0976deeea9f5ae0bd9` directory
`research/genesis_test/trial_grants`. Copy only these two adapter source files
and the public fixture inputs; do not copy any credentials or private wallet
files.

```sh
set -eu
umask 077
cp "$BROWSER"/{exercise,entrance,journey,local,wallet,ui_test}.mjs .
cp "$GRANTS/trial_grants.py" .
printf '%s  %s\n' e5013e7beeaa49094a445b4578f1c47943656e110fdf7f138709978b7719796b trial_grants.py | sha256sum -c -
(cd "$STOCK" && env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py 37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626)
LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$STOCK/candidate/baseline:$PWD" \
  "$STOCK/python/bin/python3.12" test_fresh_adapter_native.py "$STOCK/candidate/web"
```

The Node fixture exercises browser-wallet JS logic and disposable recovery data,
not a real browser. The original native modules verify every grant, settle the
payments and replay the certified TEST history. A third fresh account comes from
the native test wallet, demonstrating that the backend is not restricted to two
pre-enrolled slots. The signed envelopes and temporary SQLite state are not
release artifacts.

## Ordered successor rehearsal from a disposable Block 2

Copy `rehearse_next_field_native.py` beside the adapter files above. Under the
same bundling and environment settings, run:

```sh
LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \\
  PYTHONPATH="$STOCK/candidate/baseline:$PWD" \\
  "$STOCK/python/bin/python3.12" rehearse_next_field_native.py
```

Expect independent native replay from a witnessed disposable Block 2, then
certified Block 3 grant A, Block 4 grant B, and Block 5 payment. The pinned
native queue and a single explicit relay step are used for each operation;
three deliberately dropped acknowledgements must resolve by exact ID after
verified history becomes available, without any second send. Expected: native
3-of-4 finality, two witnesses, 10,000 TEST conserved and no live hosts. This is
a sequence rehearsal, not permission to resume operational AWS, unlock a
sponsor or submit any transaction on the existing chain.
