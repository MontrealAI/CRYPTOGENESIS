# Same-origin upgrade from the original guided TEST wallet

This is a disposable regression for #306, separate from its two-origin no-storage
fixture. It does not change the browser return implementation or field runtime.

## Exact inputs and command

Use the authenticated #295 stock kit and #301 prerequisite variables listed in
the [#301 reproduction instructions](https://github.com/MontrealAI/CRYPTOGENESIS/blob/27ea054285d36ba853b78faeebe4764445eb7ff5/research/genesis_test/browser_visitor_field/guided/reconciliation/README.md).

- `LEGACY_GUIDED_DIR`: `research/genesis_test/browser_visitor_field/guided` from
  exact [4e8f4cce](https://github.com/MontrealAI/CRYPTOGENESIS/commit/4e8f4cceb4c074919ca1c22aad88f558d3a78e1d).
  The fixture checks both original source hashes before rendering. Do not use
  the later #301 exact-ID browser for this half.
- `RETURN_GUIDED_DIR`: `research/genesis_test/browser_visitor_field/guided/rotated_return`
  from exact [#306 at 8df126f](https://github.com/MontrealAI/CRYPTOGENESIS/commit/8df126f0177ceb0000499ea1079e55dd479a194d).
- Run `bash run_guided_smoke.sh` in this test directory. It only binds a fresh
  loopback TLS gateway with synthetic roles and removes its temporary files.

## Assertions

1. Use the genuine old EN/FR wallet and deliver one browser grant POST. Drop its
   HTTP acknowledgment, then read back its literal `hold` from the real Chrome
   local storage. Nothing injects the marker, clears storage, or rewrites it.
2. Independently read the exact request ID/account from the staged disposable
   gateway mailbox, render the return-only profile and replace the gateway at
   the same HTTPS origin and port. Reopen in the same Chrome context. The
   original literal marker is not an ID; recover locally against the pinned
   account and assert the preserved actual ID in PendingOrPartial status.
3. Missing exact status keeps Pay hidden even after native inclusion. The
   authoritative native history plus exact status unlock one device-signed
   payment. The legacy marker still reads `hold` after durable native H3/H4 and
   independently verified H4 receipt. One grant and one payment POST, no
   resubmission, 10,000 TEST conserved, no recovery secret in persistent storage.

The independent #306 clean/rotated-origin regression is retained unchanged.
This test is not physical Safari or AWS qualification and has no live-chain
read/write path or funding/configuration authorization.
