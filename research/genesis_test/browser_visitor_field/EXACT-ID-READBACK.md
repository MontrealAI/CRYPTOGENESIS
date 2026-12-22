# Signer-free exact-ID reconciliation evidence (source/disposable only)

This tool does not launch a host, mount a volume, invoke a signer, open a peer
connection, import a wallet, access a vote key, send or replay a transaction,
or modify the inspected stores. It is not retry authority. Do not run it on
live or unverified stores. Independently verify each of the four original
host/volume bindings, stop the native service and establish its approved
exclusive, quiescent, read-only volume fence first. Transfer only these
key-free records via the existing authenticated private seat channels and
independently pin each exact record's SHA. A SHA alone does not authenticate a
host. Readback must not delay an authorized STOP.

## Inputs and provenance

Use the authenticated original Community TEST 00001 stock release (#295),
original approved review, authenticated historical stock-controller sources
and exact H2 floor. Supply the previously qualified WAL copy reader
reconcile.py SHA-256
9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70
The provided code calls only that file's exact copy-only sql_snapshot and
ownership helper. No reconcile writer is exposed through the CLI. SQLite
rebuilds SHM only in private scratch; original DB/WAL/SHM are not changed.
An unsafe snapshot, orphan SHM, rollback journal, mismatched binding or
unobserved next-round state cannot establish a positive finding.

PLAN (private) is pinned independently by exact byte SHA and contains exactly:

- schema: community-00001-exact-id-observation/1
- query_id: independently retained native transaction ID; not the gateway ID,
  peer queue digest, or browser request ID.
- h2_pins: same historical pins as r3: chain, genesis_digest,
  witness_policy_pin, h1_raw_sha256, h2_raw_sha256, h2_previous_txid and
  h2_retained_sha256.
- renewed_sha256: exact archived renewed H2 packet digest or null. The
  proof is checked historically at signed issuance; this is not permission
  to reactivate or to use an expired witness for live startup.
- h3: null or {seal_sha256,checkpoint_sha256}. Only independently retained
  exact H3 native seal and original bare stock witness bundle may be used.
  A local candidate without the authenticated witness stays unqualified.

STAGE contains h1-seal.json, h2-seal.json, retained.json, optionally
renewed.json, and with a qualified H3, h3-seal.json and h3-checkpoint.json.
Plan, review, proof and output artifacts stay private. No vault, signer or
approval marker path is required for the tool. Read-only local store input
uses binding, consumed, witness floor and active marker plus ledger/queue
database snapshots and non-content round markers.

## Existing authenticated operator flow

From each original authorized seat, with the volume already fenced and
mounted read-only, use the stock interpreter. MOUNT is the verified mount
whose root contains community-00001-live. Do not add new access to use this.

    "$KIT/python/bin/python3.12" -ISB exact_id_evidence.py observe \
      "$KIT" "$STOCK_CONTROLLER" "$WAL_SOURCE" "$REVIEW" "$STAGE" \
      "$PLAN" "$PLAN_SHA" "$MOUNT" "$SEAT"

The observe CLI enforces a real read-only mount and strict ownership; test
fixtures separately exercise the same readback logic with disposable copies.
Retain the four normalized output records under private mode 0600 at
READBACK_DIR/seat-a.json through READBACK_DIR/seat-d.json. Independently pin
the authenticated outputs in REPORT_PINS (exact seat → SHA map) and pin that
file itself. Compare:

    "$KIT/python/bin/python3.12" -ISB exact_id_evidence.py compare \
      "$KIT" "$STOCK_CONTROLLER" "$WAL_SOURCE" "$REVIEW" "$STAGE" \
      "$PLAN" "$PLAN_SHA" "$READBACK_DIR" "$REPORT_PINS" "$REPORT_PINS_SHA"

- Finalized: all four exact clean ledgers agree on the witnessed and
  independently replayed history containing the native ID; H3 requires the
  exact stock 3-of-4 native certificate, 2-of-3 witness, known original
  Genesis/config, durable known floor and no unobserved next round. Does not
  establish physical Safari or grant UI status.
- PendingOrPartial: exact queue observations or some independently known
  persisted history at the exact ID. Not certified finality, and not an
  instruction to apply or send anything.
- AbsentFromVerifiedStores: only the same authoritative certified H2 history
  on all four, matching known witness floor, empty queues and no unresolved
  or unobserved round/vote state. This is explicitly scoped to these four
  immutable observations, not proof of historical non-admission and never
  authorization to resend.
- Unknown, or HOLD with malformed/missing authoritative evidence: retain
  the original claim and sources. Keep it unknown; do not infer absence
  or make an attempted recovery write.

## Disposable reproduction

Use the authenticated original stock runtime, its pinned controller sources,
the disposable test_guarded_h2_round.py fixture and the exact WAL reader above:

    CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$KIT/candidate/lib/libcrypto.so.3" \
    CRYPTOGENESIS_LIBSODIUM="$KIT/candidate/lib/libsodium.so.23" \
    LD_LIBRARY_PATH="$KIT/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH="$KIT/candidate/baseline:$PWD:$DISPOSABLE_FIELD_SOURCE:$STOCK_CONTROLLER" \
    "$KIT/python/bin/python3.12" test_exact_id_evidence.py \
      "$DISPOSABLE_FIELD_SOURCE/test_guarded_h2_round.py" "$WAL_SOURCE"

The test exercises actual native stock replay and witness validation; four
disposable closed H2 readbacks; WAL-only pending rows while unchanged original
DB/WAL/SHM bytes are checked; orphan sidecar refusal; witnessed H3; partial
H3; an unwitnessed H3; unknown active/round state; and missing/divergent seat
refusal. A local test substitutes only the scratch directory for /run; pinned
copy reader logic and input bytes are unchanged. It does not qualify a new
physical mount, AWS execution, the unresolved real grant, or a reattempt.

### Runtime prerequisites and exact trust envelope

Use the original authenticated Ubuntu x86-64 build and its bundled Python
with -ISB, expected runtime b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984,
stock candidate runtime inventory and bundled libraries, frozen historical
controller sources, exact current reviewed H2 readback module and the exact
copy-only WAL helper above. The pinned review commits the original Genesis,
chain, witness policy and four seat bindings; the stock loader checks these.
The frozen-volume observer requires a local kernel read-only mount on the
approved original state device and the expected owner/mode. Its report digest
does not independently authenticate the provider volume or host. Verify the
one-to-one seat ↔ original host ↔ original state volume mapping out of band
through the opened authenticated controls; bind each complete report SHA to
its exact expected seat on the controller before comparing. Do not duplicate
a report, substitute a cloned volume, or mix captures from different runs.

Input inventory: signed public artifacts are the original review, native seals,
and retained/renewed witness proof bytes. The independently pinned private
request-ID plan and per-seat readback pins are operational metadata and never
posted. Beyond these and the verified source/runtime, the observer reads
only the original mounted role binding/consumed/floor markers, active marker
if present, role round names and file types (not round contents), and the
authoritative SQLite ledger and queue snapshots with required sidecars.
It does not need signed enrollment, any operating signer key, a vault
passphrase, dashboard access, private endpoints, an unlock, service start or
a transaction envelope input. Exact pending identity is derived in-memory
from the existing authoritative queue, never exported as raw wire.

Expired witness intervals are historical only: authenticate already certified
history at the signed statement's issuance time, not by making an old witness
live again. The issuance time must not be in the observer's future, and the
normal stock witness threshold, signature families, chain, prefix and state
checks are retained. An expired proof never grants a live restore/activation
window. Keep all observations and any signed grant; report only a redacted
verdict and exact private ID to authorized operators.

Exact successful disposable stdout SHA-256: fc51e61fa40ad18fe1e5100c32bb204b6f97fef1b95381480ac95289dae1b1b6
