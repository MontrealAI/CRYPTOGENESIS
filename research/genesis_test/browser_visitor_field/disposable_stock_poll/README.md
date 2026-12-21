# Disposable stock-process framing qualification

This draft changes only the `poll` response decoder in the guarded stock
stdio transport. It does not change the authenticated #295 service, the native
codec, consensus, validator admission, signing, witness validation, or any
other stdio method. No dependency, live permission, cloud control, or launch
mechanism is added.

## Why

The first real four-stock-process rehearsal restored the exact disposable H2
and admitted the visitor grant to all four seats, but its first large stock
consensus replies were refused by the coordinator's stock native codec because
the current stdio service embeds the canonical inner progress frame in a string.
The native codec deliberately limits one string to 262,144 bytes. Actual
stock inner progress frames measured 305,738, 309,598, and 337,116 ASCII bytes
during the grant round and 275,705–277,050 during payment. No grant was reported
as settled in the failed rehearsal. This is an outer vs. inner encoding mismatch,
not an authorization, quorum, or algorithm change.

The outer framing decoder accepts one bounded exact stock writer record with
exactly the stock fields and types, no duplicate keys, and exact writer
serialization. It enforces both existing transport and native bounds. Every
inner frame is decoded and canonicalized with the unmodified stock native
codec, then the existing anchor, progress payload, exact seal, and native and
witness checks remain in force. Non-poll methods retain their original single
decoder. A rejected poll cannot restart a claimed round.

## Reproduce

Use a detached clean scratch checkout. Fetch the exact #299 base
`fa5fb453b9844796acdb55ddf473842ebb0674bc`, #300 head
`c0b033a5e18fdefa9d5e88d502e90ce78658f177`, and #301 head
`27ea054285d36ba853b78faeebe4764445eb7ff5`. Check out exact #301 and stage
`git merge --no-commit --no-ff c0b033a5e18fdefa9d5e88d502e90ce78658f177`.
The expected index tree is `5e9e5b2df5329f445d545c44b40d346f392d34f6`.
Do not change that worktree: the launcher checks its native/browser composition.
Use a separate checkout of this draft for the candidate framing source and harness.

Set `COMPOSED_REPO` to the pinned scratch checkout, `POLLCAND_DIR` to
`research/genesis_test/browser_visitor_field` in this draft checkout, and
`OLD_CONTROLLER_DIR` to the reviewed R7 stock-controller sources (used for the
original `field_driver.Pipe`, not for remote ops). Set `BASE_SOURCE_DIR`,
`READER_SITE_DIR`, authenticated `STOCK`, `GRANTS_DIR` and `DYNAMIC_MODULE_DIR`
as specified by [the exact #301 reproduction README](https://github.com/MontrealAI/CRYPTOGENESIS/blob/27ea054285d36ba853b78faeebe4764445eb7ff5/research/genesis_test/browser_visitor_field/guided/reconciliation/README.md).
From this harness directory, run:

```sh
PYTHONPATH="$POLLCAND_DIR:$STOCK/candidate/baseline" \
  "$STOCK/python/bin/python3.12" -B test_poll_response.py
bash run.sh
```

The launcher uses an exact hardened loopback HTTPS gateway and #301 Chromium
driver; separate processes run the unchanged authenticated stock service with
four fresh separately generated TEST keys/SQLite stores. It calls the actual
guarded stdio dispatcher, using simulated preflight evidence. Its own synthetic
chain is generated internally. It accepts no operational chain, review,
private SSH channel, credential, or AWS state. It never invokes the actual
authority-bound field_h24 coordinator; it uses the field module's read-only
stage receipt reader. No live Safari, deployment, or geographic independence
is claimed. Losing a gateway response and recovering by exact ID remain
separate from losing a native seat ACK (which still requires a stop and read-only
reconciliation without resubmission).
