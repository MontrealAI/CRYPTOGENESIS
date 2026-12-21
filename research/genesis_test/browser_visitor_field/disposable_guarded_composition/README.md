# Disposable #300/#301 composition

This is scratch-only source, not deployment tooling. Build a detached clean
checkout from parent #299 `fa5fb453b9844796acdb55ddf473842ebb0674bc`. Check out
#301 `27ea054285d36ba853b78faeebe4764445eb7ff5` and merge --no-commit --no-ff
#300 `c0b033a5e18fdefa9d5e88d502e90ce78658f177`. Expected index tree:
`5e9e5b2df5329f445d545c44b40d346f392d34f6`. Do not push this scratch merge.

Run `bash run.sh` with COMPOSED_REPO pointing at that checkout, and
BASE_SOURCE_DIR, READER_SITE_DIR, STOCK, GRANTS_DIR, and DYNAMIC_MODULE_DIR
matching the exact prerequisites documented by #301 in
`research/genesis_test/browser_visitor_field/guided/reconciliation/README.md`.
Use the same local Python Playwright and Chrome setup as #301. Only the scratch
copy of #297's disposable exercise renames its four generated seat IDs to
the #300 exact seat-name schema. The composed checkout remains unchanged.

This composition uses the exact #301 Chromium test and hardened HTTPS
mailbox path. Instead of the direct disposable ledger callback, the local
journal invokes exact #300 GuardedRound.offer_exact and accept_witnessed.
Four synthetic stdio endpoints feed stock native certificates and use two
disposable witnessed checkpoint approvals. The exact field_h24.stage_receipts
reader verifies durable admission boundaries by exact native ID. The actual
HTTP success response is dropped; browser recovery/authenticated feed should
not resend. A native seat ACK loss is a separate branch of behavior: the
standalone exact test_guarded_h2_round.py injects it after a simulated remote
mutation and asserts halted consensus, no retries, exact read-only diagnostics.

Not covered: field_h24.coord, guarded_stdio_seats, real separate stock validator
processes and transport, real AWS, a real field payment, physical iPhone Safari,
or public opening. Admission and stage receipts never certify settlement.
