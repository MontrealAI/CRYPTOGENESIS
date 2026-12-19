# NODE 00003 — one ENI, two private roles (review addendum)

Recommended candidate: one primary ENI with a primary and a secondary
private IPv4, separate signer-free transport identities and state for relay B
and mirror, and an explicit outbound bind on *every* role-specific native TCP
transport. Do not assume a listener's address binds outbound traffic.
No AWS resources, OS routing, IAM, DNS or network policies were changed.

## Exact release observation

Verified checkout of B2 build input via its archive SHA-256
c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4
and internal FILES.sha256. Runtime Node 24.24.0, @libp2p/tcp 11.0.35.
`node_modules/@libp2p/tcp/src/tcp.ts` lines 119–125 uses constructor
`dialOpts` and per-call options in `multiaddrToNetConfig` before
`net.connect()`; `src/utils.ts` lines 34–38 preserves the extra options.
`src/index.ts` lines 94–114 intentionally exposes only a subset of socket
options; localAddress is not declared there. This is tested behavior of
the exact pinned JS release, not a stable upstream typed API commitment.

A real authenticated receiving libp2p endpoint on loopback observed the
correct two distinct sources with `tcp({dialOpts:{localAddress: exactIP}})`.
A comparison with only a listener set used the system-default source, not
its listening address. A source that was not assigned failed with
EADDRNOTAVAIL before any accepted connection. Locally verified on ephemeral
loopback only; no AWS validation implied.

## Production handoff, not a patch already applied

- Relay B, mirror receiver (outbound reserve), mirror borrower (outbound
  retrieval) and any role-specific direct control/seed follower must all use
  a fixed reviewed TCP source constructor, from the independently signed host
  plan. Do not pass user/network-provided dial options that can override the
  constructor default. Preserve the unchanged C1 Noise identity and
  receiver-side actual-source checks; do not loosen the gater.
- Stage both private addresses on the primary ENI and in the guest only after
  the separate exact approval. Keep per-address listener allowlists, distinct
  processes/identities/datastores, separate meters and account-level cutoff.
  Same-ENI role traffic on one guest may be delivered locally, so it does not
  count as cross-machine traffic and cannot rely on its security group alone
  for internal isolation. Other machines must witness expected observed
  per-role IPv4s after real permitted transport connection.
- If a documented Linux facility is required instead of pin-dependent
  libp2p behavior, use separate non-root UIDs with a host-enforced UID policy
  route selecting the expected preferred source and endpoint/interface for
  each role. A rule matching an already-selected source does not set a
  source by itself. Provide a persistent separately reviewed configuration,
  verify kernel route selection and observed authenticated peer socket source;
  fail closed on policy mismatch. This alternative was not tested or applied.
- Even with one ENI and secondary IPv4, still need exact authenticated new
  four-role release after wiring and test, actual private routes/deny rules,
  independent C$0 bounds, recorded teardown, and owner approval. The prior
  consolidated source ZIP remains unchanged and unsigned. No switch to live
  or public operation follows from this test.
