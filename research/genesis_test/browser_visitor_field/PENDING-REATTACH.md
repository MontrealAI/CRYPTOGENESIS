# Disposable stock reattachment and signer-free pending-round preflight

**Not an operational wrapper. Not trust evidence for any actual round.** This
code creates nothing on an original store and has no production runner,
connection, signing, admission, deployment, or retry entry point. The physical
test case still needs independently authenticated existing-journal evidence
before any active operation. Preserve source intact and reconcile read-only.

## Exact stock boundary

Use the authenticated original #295 Ubuntu runtime and bundled interpreter
with -ISB, runtime manifest SHA
b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984.
The exact signed distribution still authenticates every runtime file. Relevant
unmodified source SHA-256 values:

| Stock source | SHA-256 |
|---|---|
| candidate/service.py | cd051da665979c78d3082a6af13cbdd4b6a0b4965adfb3b015931e9a18cc863e |
| candidate/web/port.py | d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658 |
| candidate/web/field.py | 7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19 |
| baseline/qualification/sustained_peer.py | 2c9761baa48f1edc2dd288402f0b07818c7e6ba31a183c73e743501d78c43de6 |
| baseline/qualification/round_transcript.py | 0a144d8a9d4cc73533c8a6de45e972315a2ca5825d27af0d643e366c423cdfba |
| baseline/qualification/distributed_peer.py | deff06be3ba13df4b5225567bf1eaf23419d78f3e5253284b3919a1f30169f1a |

The stock service is already capable of restoring an **active** round. With
externally authorized restore mode, original consumed identity, exact config,
continued signer fence and a valid current same-floor witness, restore checks
persisted H2 state and exact active height, requires the original nonempty next
round DB and singleton pending queue, and opens that same existing journal.
The sustained peer re-verifies its durable proposal, round floor, votes,
outbox, timeout, prevote and decision evidence. Poll and witness-backed Accept
can continue the existing round without an Admit. Stock does not establish a
production-ready recovery procedure merely because a file is nonempty: its
internal SQLite constructors would create missing tables or a missing anchor,
so a separate read-only check of the complete preexisting authority and schema
must pass before invoking it.

The existing H2 wrapper is intentionally clean-floor-only and rejects nonempty
queue, active marker and next round. Keep that behavior. A future separate
reviewed operational wrapper would use precise pending-only preflight, then
call the original restore on the original enrolled seat, never change native
code, retire a journal, admit an envelope, re-sign a grant, reset a lock or
recreate an original file. After stock restore it must require four exact
matching H2/state/pending-ID measurements under the existing live controls,
then relay only bounded authenticated native progress and exact witness
response. Preserve local seal/claim and classify interruption Unknown. A
retained decision or finality requires a separate exact certified-evidence
path, not this pending-only one; no re-admission in either path.

## Future mount-only observation requirements

Independently authenticate one-to-one seat → enrolled original host → original
encrypted state volume, enforce external exclusive quiescence and a kernel
read-only mount, and pin exact plan, proof and per-seat output hashes via
existing private transport. This gate is a library prototype callable as:

    result = preflight_mount(MOUNT, SEAT, REVIEWED_EXACT_ID_REFERENCE,
                            AUTHENTICATED_H2, PINNED_SQL_SNAPSHOT, PINNED_OWNER_CHECK)

This is not a shortcut for obtaining the references: reuse the same #303
stock loader, original public review, independently pinned H1/H2 seals,
retained witness policy/current floor, exact intended native ID and per-seat
bindings. Authenticate H2 with stock witness and replay routines before
calling the gate. Keep historical witness authentication at original issuance
distinct from a fresh live witness necessary for later stock restoration.
Use the existing proven WAL copy-only helper
9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70
for untouched frozen source DB/WAL/SHM, rebuilding scratch SHM only. Symlinks,
unverified device/ownership, missing or mismatching records stop the operation.
Do not open vote/approval/signer/vault files to take these observations.

For each original state directory inspect only:
- binding.json, consumed.json, floor.json and active.json (exact next height);
- existing original stock native ledger and pending DB, with sidecars preserved;
- existing original round-3 DB and its companions under the same fence. Query
  only the seven expected stock tables; require their original columns/PKs
  and exact canonical anchor for the given seat and H2 route. The active round
  must retain the one exact queued native ID, original occupied schema and
  canonical anchor. When present, stock public verification checks canonical
  candidate, proposal, vote, outbox, timeout and prevote proof bindings. An
  unknown state, uninitialized or missing journal, wrong seat/anchor, foreign
  queue or present decision/finality remains HOLD for this path.

Bind the observed private journal commitment and exact frozen original disk to
any later independently authorized reattachment without an intervening writer.
The gate reports only the seat label, pinned native ID/parent, binding, closed
category and bounded journal digest. It does not transmit raw journal bytes,
envelope, vote payloads, signer keys, addresses or secret material. Before any
actual use, an integrated operator wrapper, independently witnessed decision
boundary and authorized exact recovery need separate review. Never burn another
field window relying on unobserved journals. This packet is qualification of the
code path, not a service-start authorization.

## Disposable reproduction

Run in a private scratch directory, with the authenticated stock runtime and
exact stock-controller files and the #303 observer and corrected H2 reader
beside this fixture. STRICT_304 is the exact public guarded_h2_round.py from
#304 commit 3ff26c2a1242f39b647ed22eb8302201b22d2c0f, SHA-256
6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05.
The stock test imports its exact strict outer poll decoder and still verifies
inner native frames through the unchanged stock codec and H2 anchor:

    "$KIT/python/bin/python3.12" -ISB test_pending_reattach.py \
      "$KIT" "$STOCK_CONTROLLER" "$WAL_SOURCE" "$STRICT_304"

The no-network fixture generates disposable identities, operates four exact
bundled stock stdio processes, certifies H2, performs the original four local
admissions for one exact grant, completes a polling sweep before finality, and
SIGKILLs only those disposable processes. It does not retain controller
frames after the interruption. The replay path changes no approval or original
round journal before restarting stock, and it uses a fresh witness renewal of
the same H2 floor. The fixture verifies original round inodes and prior
durable vote/outbox rows are preserved, no second Admit is issued, and one
native 3-of-4 + witness 2-of-3 H3 is accepted into all four stores, exact queues
are cleared, and native supply remains 10,000 TEST.

Separate negative disposable frozen copies refuse missing/uninitialized or
wrong-anchor journal, mismatched exact queue including a valid foreign ID,
missing active marker, and already-decided state. The metadata/DB/sidecars of
the fixture originals remain byte-identical through that observation. Only
test scratch for the exact WAL reader is relocated from /run. This does not
exercise actual volume mounts, operational signer custody, Safari, AWS, or the
state of any operating network. No output means a failed proof, not authority
to retry.

Successful disposable stdout SHA-256: a2c19d2feed3d78fe57bee2405a35cb741b91dd78f2b7d90045ebd298aa44e81
The exact stock DDL/columns/primary-key checks are included in this passing
version; the comparison streams bounded-shape rows without imposing a
smaller round-number cutoff than the authorized native rules.


## Remaining operational candidate checklist (not implemented by this fixture)

1. Build a distinct pending-only coordinator and guest mode from the reviewed
   guarded launcher. Make the command set mechanically closed to restore,
   measure, bounded poll and exact witnessed accept. Do not reuse offer_exact,
   grant courier, browser grant/UI, wallet unlock, signer enrollment or any
   Admit action. Reuse #304's outer poll decoder and stock native inner
   validation; do not loosen other message decoders.
2. Pin one current recovery-only decision and verified emergency STOP controls
   externally. Independently confirm the original four seat/host/volume
   identities and require four authenticated positive pending-journal evidence
   records, bound to this exact decision, H2 floor, prior native query ID and
   original seat. Neither the previous Unknown summaries nor an unobserved
   next round pass. Partial/missing/mismatched records remain HOLD.
3. While the original volumes are quiescent under an exclusive fence, mount
   each read-only and run the preflight with the exact hash-bound stock
   components. Keep the same custody/device binding continuously held all the
   way to writable activation. Immediately before enabling writable state
   and opening stock stdio, repeat the positive proof on each same device and
   compare all four fresh commitments; refuse any changed bytes or handoff
   gap. A viable guest launcher must implement a two-phase barrier across four
   seats and keep per-seat fences through its read-only-to-writable transition.
   Existing clean-H2 bootstrap deliberately does not implement that path.
4. Validate the original runtime, exact H1/H2, and fresh same-floor witness
   under the approved live cutoff. Expired signatures remain historical
   evidence only. Use the stock consumed seat/binding from the verified
   authority; do not create or repair an absent journal. Stock may update
   the floor for an authenticated renewal and write its genuine native
   progress, but must never be used to reseed original state. Preserve the
   original prior claim and existing journal. Before the first poll, require
   four stock measurements reporting exact H2 and the one known pending native
   ID using the allowed original restore operation.
5. Relay only authenticated stock progress. Retained finality/decision or
   conflicting candidate/ledger states must follow separately reviewed
   witnessed/certified-evidence recovery, not active reattachment. Persist
   the exact validated H3 native seal as soon as observed; no second start
   or submitting old bytes on an ambiguous exit. Witnesses authenticate that
   same H3, not another grant. Verify native 3-of-4, witness 2-of-3 and the
   four durable exact receipts including cleared original queue and same tip;
   keep both seal and records even if a later publication step fails.
6. Reproduce the integrated narrow guest+controller packaging and its forked
   error cases on four disposable stock processes before calling it ready.
   This packet tests the isolated protocol and the independent read-only
   predicate, not the production EICE/SSH fence handoff, actual source
   identity/readback, live witness freshness, or approval/STOP enforcement.
   Those remain genuine blockers to an operational recovery proposal.
