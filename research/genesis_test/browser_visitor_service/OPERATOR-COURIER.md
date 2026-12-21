# Operator grant courier (inactive, disposable TEST)

This module neither starts a service nor changes a route. Use it only inside
the already authenticated, authorized operator file-exchange process. Never
trust a request ID that came only in the same incoming file.

1. The coordinator obtains the new visitor’s public native `body` and
   possession `proof`, pins the authorized chain and witnessed floor, and
   creates an exact request with `make_request`. Communicate its ID through the
   established authenticated control path separately from the staged bytes.
   The mode-0600 one-line canonical JSON file has one LF terminator.
2. On Ubuntu, the authorized local role processes that specific file using
   `operator_package` and the reviewed `SponsorHandoff`. Its enqueue callback
   must be the courier’s local-only `hold_locally`, so the sponsor side cannot
   offer anything to validators. The validated sponsored operation is retained
   in the existing private sponsor journal and copied exactly once to the
   operator return path. The signed file is **operator-only**, not a browser
   payload. No sponsor key or vault data traverses the channel.
3. The coordinator verifies exact request correlation, native transaction ID,
   signed body, possession proof, native sponsor signature and retained floor
   before claiming the response and offering the one envelope to existing
   standard native intake. It calls its exact-ID verifier after an ambiguous
   response without dispatching a second time. A changed response cannot
   overwrite an existing claim. A crash after the claim may remain Unknown;
   do not delete a claim or retry solely because of a missing acknowledgment.
4. The browser receives only `{id,status}` and obtains independent native
   history/inclusion proofs through the existing reader. Transport status is
   not finality. Wait for the actual witnessed native view before inviting the
   next grant or payment.

Authenticate #295 with the #296 runbook, stage the earlier disposable
`adapter.py`, `operator_sponsor_handoff.py`, and pinned #290
`trial_grants.py`. Stage `operator_grant_courier.py` and
`test_operator_grant_courier.py` in the same private temporary directory. Run
with the pinned archive’s interpreter and existing OpenSSL 3.5+:

```sh
umask 077
LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$STOCK/candidate/baseline:$PWD" \
  "$STOCK/python/bin/python3.12" test_operator_grant_courier.py
```

The regression uses private fixture files and four existing stock **loopback**
TLS peer subprocesses as the test chain. These validators have local sockets;
the courier itself has none. No actual vault, real route, operating keys, AWS,
live funds or public release are used. For a real private commission, verify
the same previously authenticated bidirectional file path in its actual
environment with public disposable probe and exact intact readbacks; bind it
to the exact authorized H2 run package and recipient, qualify the browser
site/STOP controls, and obtain the explicit live scope before any unlock or
activation. Keep the staged files, response data and journal out of GitHub.
