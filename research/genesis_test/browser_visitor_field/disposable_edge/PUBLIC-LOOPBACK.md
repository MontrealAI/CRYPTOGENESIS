# Two visitors on disposable HTTPS loopback

This rehearsal is off unless the existing disposable runner is invoked with
`DISPOSABLE_PUBLIC_VISITOR_LOOPBACK=1`. Use its usual pinned stock TEST
release and exact fixture inputs. This choice binds only to 127.0.0.1 with an
ephemeral port and a fresh disposable Genesis. It does not change the private
gateway, grant scope, exposed application, or live sponsor custody.

The separate handler serves only manifest-pinned bilingual application bytes
and the stock reader's feed/CID inventory derived from the synthetic chain.
There is no directory serving, operator or session route, or private receipt
endpoint. Operation status comes from native admission/replay and is only ID
and disposition. The two independent browser contexts may coexist, but grant
dispatch is deliberately sequential: each fresh proof must refer to the current
certified sponsor nonce. The test does not claim automatic retry of a stale
concurrent grant or public-scale multi-visitor throughput.

The driver checks both native grants, two payments, one deliberately lost
payment acknowledgement, independent local native verification, and recovery
in a fresh English context without reissuing a grant or payment. Its whole-run
and aggregate proof-body byte measurements include repeated reads; per-verify
timings are browser Verify-to-rendered-result on this machine, not latency
promises for an internet deployment.

This does not authorize a public bind. Before launch, qualify authenticated
policy/custody, a separately reviewed public reader and transport, operational
readiness and field Safari. No live keys, AWS or existing Community chain are
used here.

## Simultaneous sponsor nonce fixture

With the loopback fixture enabled, additionally opt in with
`DISPOSABLE_VISITOR_GRANT_RACE=1`. A barrier collects exactly the first two
disposable grant requests before native admission. Both use the same certified
sponsor nonce, but only one is reserved and dispatched. The browser retains
the prior nonce under its account lock. Neither a refusal nor a lost reply
clears it. An explicit new click succeeds only after the browser independently
replays a strictly newer sponsor nonce and still sees its account unregistered.
The original signed operation is not replayed. Opaque holds from other builds
stay closed. The renderer change is gated to disposable 25 TEST only.

## Immutable CID caching fixture

Add `DISPOSABLE_VISITOR_CID_CACHE=1` to opt in. Every feed read stays
`no-store`. Only hash-addressed immutable proof response bodies can use the
browser cache. The stock reader still checks every CID, witnesses, freshness
on admission, complete native replay, pinned floor and current tip. The
independent negative context substitutes changed bytes for a disposable CID
and verifies that wallet creation stays disabled. Compare proof-body byte
counts with the otherwise identical grant-race run; exercise timing is local,
not an SLA. No private renderer output changes by default.

## Accessible funding reconciliation and third visitor

For the disposable race build the separate polite, atomic live region announces
“Waiting for verified funding. Refresh certified blocks before requesting
again.” / “En attente du financement vérifié. Actualisez les blocs certifiés
avant de refaire la demande.” The request button stays disabled while the
verified state cannot rule out the earlier grant. The visitor explicitly
refreshes certified history. Only when the sponsor nonce is strictly newer
and this wallet remains unregistered does it announce “Ready to request TEST
again. No request was sent automatically.” / “Vous pouvez redemander des TEST.
Aucune demande n’a été envoyée automatiquement.” An explicit click is still
required; the signing path re-verifies before staging a new intent.

To overlap three browser sessions, also set `DISPOSABLE_VISITOR_TRIPLE_RACE=1`.
The reviewed fixture tranche reserves 39 TEST per visitor for 25 TEST plus
the native 14 TEST fee; the first wave has the exact same certified nonce.
A single reservation wins, and each other wallet needs its own fresh verified
nonce and explicit retry. This is an extra local fixture, not a public limit,
iPhone test, or a production funding decision.
