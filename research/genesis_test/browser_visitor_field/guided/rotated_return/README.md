# Private return-only wallet after an HTTPS origin change

This source-only derivative of #301 is for a separately authorized private
return link. It does not change ordinary EN/FR visitor creation, the native
payload, wallet cryptography, gateway server, the chain, or a current launch.
An arbitrary new origin does not inherit any browser localStorage records.

Render a new private build with the original authenticated gateway renderer
and #301 inputs. Set `--visitor-return` to an owner-only JSON file with exactly
`{"account":"wallet-<40 lowercase hex>","id":"<64 lowercase hex>"}`. Use only
the exact previous operation read from the approved private record; do not
guess from localStorage or a user-provided request. Treat both real fields as
private operational metadata: never put them in this repository, a URL, public
site, telemetry, or logs. This file is an input to the inactive builder, not
an authority to start the gateway. Pin the produced private build hash and
use the same validated expiry as the runtime gateway. The existing controller
must carry forward the original mailbox (or an independently verified identical
readback) with the exact grant request and status; a new empty mailbox cannot
fabricate that status or authorize a payment.

Private visitor mode exposes only recovery before wallet open. Recovery code
stays on the device; the derived account must match the exact pinned account.
Returning status remains pending or partial with the preserved exact ID if
anything is unconfirmed. An independently verified fresh native history must
contain the grant transaction with the exact original canonical request ID
(SHA-256 of native `{body,proof}`), funding policy and account; an exact
current status record must also say Finalized. Only then enable one device-signed
TEST payment. A server Finalized bit alone, similar balance from another grant,
wrong code, absent status, or stale proof must not unlock Pay. No grant POST
exists in the returning browser flow. This source does not authorize a new
payment if a prior payment is pending; the test uses no prior payment. Existing
field controller one-payment admission and exact payment reconciliation remain
binding.

Test with the authenticated #295 kit and exact #301 prerequisite inputs
documented in [#301](https://github.com/MontrealAI/CRYPTOGENESIS/pull/301), then
`bash run_guided_smoke.sh`. Its two disposable TLS gateways have distinct real
loopback HTTPS origins; it shuts down the first, carries the exact staged
grant, and opens a clean browser context for the replacement. No production
authorizations, assets, accounts, signing material, cloud operations, or
physical Safari are involved.
