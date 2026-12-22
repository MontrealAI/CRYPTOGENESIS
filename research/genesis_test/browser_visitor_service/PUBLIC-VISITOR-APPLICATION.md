# Inactive visitor request boundary

This source-only component does not start a process listening on a network
port. It defaults to disabled and accepts only an exact independently pinned
disposable profile on a loopback HTTPS origin. The caller must supply existing
verified native admission and a separate curated fixture snapshot; user
requests never configure either. This does not change private gateways.

The English root and French page share exact manifest-pinned assets. Runtime
paths never resolve to a disk path. The only dynamic GETs are the current
JSON feed, CID-addressed approved proof objects, and exact operation status.
The feed matches the independently obtained native view, and bytes served
under a CID must hash to that ID. The browser separately verifies the full
native proof. POST is same-origin JSON transfer or grant only and delegates
native validation and exact-once journaling to the existing admission layer.
An uncertain dispatch is not permission to resend.

In the existing disposable browser runner, set
`DISPOSABLE_PUBLIC_VISITOR_LOOPBACK=1` and
`DISPOSABLE_VISITOR_APPLICATION_BOUNDARY=1` to exercise the request boundary
through the already isolated test transport. The private and legacy fixtures
remain selected by default.

A public deployment still needs an explicitly authorized real-chain launch
profile and a verified public-only snapshot producer, authenticated build
and reviewer-pinned release, operational service binding behind trusted
HTTPS, durable sponsor custody/STOP and exact current-chain signer authority,
cross-network persistence/cost evidence, physical Safari and a separate
opening decision. This adapter intentionally does not allow an arbitrary
public bind or claim that those conditions are satisfied.
