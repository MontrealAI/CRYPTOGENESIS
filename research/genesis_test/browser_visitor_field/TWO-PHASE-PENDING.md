# Pending-only two-phase reference wrapper (disposable qualification)

This source-only candidate deliberately has **no production entrypoint,
network listener, mount command, AWS request, Admit operation or resend path**.
Kernel mounting and the cross-host field control plane are not qualified here.
The separate read-only journal gate and the immutable four-seat stock fixture
remain the foundation. Do not use prior unobserved-round readbacks or this
packet as authorization for a real recovery window.

## Reference protocol

- An independently authenticated exact recovery-only scope pins original stock
  runtime, four distinct original device/seat bindings, original certified H2
  tip, exact prior pending native ID, same-floor retained and renewed witness,
  and existing approved live cutoff. Reauthenticate original H2 and the
  fresh, unexpired same-floor proof through stock checks. Two valid witnesses
  are required, not an old historical proof.
- Each trusted local guest adapter holds a cooperating exclusive per-device
  lock while reading a frozen readonly original. Verify actual original
  device identity, quiescence, existing round schema/anchor, exact pending
  queue and no preexisting decision/finality. The readback capability sees no
  signer, approval file or vault. The barrier is an independently pinned exact
  four-report commitment under the scope; an incomplete or mismatched barrier
  cannot start writable transitions.
- The device lock remains held across each immediate readonly recheck,
  independently pinned report comparison, controlled readonly-to-writable
  transition, stock process lifetime and close. The source code verifies the
  *observed* device/mode on both sides through the supplied trusted adapter.
  A lock path changed/replaced, report changed, or old/missing witness stops.
  The exclusive one-use attach claim is stored before the first transition;
  interruption never permits a second attach attempt. No Restore RPC is sent
  until all four transitions and immediate checks are complete.
- The narrow stock channel accepts only Restore, Measure, Poll, Accept. After
  restore, all four measurements must prove original identity/runtime/profile,
  H2 tip/state, and the exact singleton pending ID. It relays no intent,
  offers no Admit and uses #304's exact strict outer stdout poll parser;
  inner native frame stays on original codec, bounds and H2 anchor.
- Stock native 3-of-4 and independent witness 2-of-3 must confirm the existing
  pending transaction at H3. A witnessed candidate can be retained before
  all acknowledgments, explicitly **not finalized on four stores** until
  each stock receipt and post-accept durable measurement matches H3 and its
  cleared original queue. The final four-receipt manifest is written only
  afterward. Mismatches, missing ACKs, conflicting or already-decided journal
  evidence, and any interrupted attach or finish remain HOLD, not authority
  to retry. The native stock feature set is unchanged.

## Disposable test

Reuse the authenticated original #295 stock runtime/interpreter, exact pinned
stock-controller root, validated copy-only WAL function and #304 poll decoder
identified in PENDING-REATTACH.md. Place this module and test beside the #308
pending journal gate and #303 exact-ID observer and H2 readback dependencies.
No real state input, host identity, key, vault, endpoint, signer enrollment or
owner interaction is required by the test.

    "$KIT/python/bin/python3.12" -ISB test_two_phase_pending.py \
      "$KIT" "$STOCK_CONTROLLER" "$WAL_SOURCE" "$STRICT_304"

Successful exact disposable stdout SHA-256:
3d046f41c3af555f627920820f6bd78f7c6be478a912a30d809caa13711757de

The test uses real flock exclusivity in private scratch, simulated device-mode
callbacks, and four independent unchanged stock processes for replay, native
cold resume, strict large stdout poll, native certificate, witness, and durable
H3 receipts. Negative tests cover a competing device lease, incomplete
authenticated barrier, changed journal report immediately before its own
transition, expired witness, forbidden Admit, missing/wrong native journal and
foreign queue. It does not create an endpoint. Temporary disposable signing
keys are never included in the artifact.

## Not yet qualified for a live commissioning decision

Provide and audit a small actual guest adapter that holds the proven original
device lease and independently verified host/provider/custody fence, proves
quiescence and exclusive binding, performs the real kernel read-only to
writable transition on the same pinned device, and terminates cleanly behind
the existing verified STOP and cleanup systems. A local advisory flock alone
does not fence another host or a non-cooperating writer. Qualify the
authenticated current four-report cross-host barrier and handoff, with
bounds tied to the approved actual window, before relying on it. The
reference callable receives the expected scope/report pins from that trusted
external channel, not from the producer of the readback bytes. It does not
itself supply provider authorization or freshness of the host maps.

Actual original round journals must still receive a positive read-only
predecision result and immediate same-device recheck, with old claims
preserved. If a journal is missing, different, already decided, not frozen,
or not positively qualified, do not invoke this path. A separate owner
decision, safe live cutoffs, witness availability and full native/host receipt
review are not provided by this disposable test.
