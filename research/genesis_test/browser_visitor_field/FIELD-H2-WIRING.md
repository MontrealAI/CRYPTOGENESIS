# H2/H3/H4 guarded restore loader (source-only deployment contract)

No activation is performed by this staging code. Use only the authentic
Founder-approved one-grant, one-payment private run on the original chain. Pin
all code and evidence independently. Separately read back the already-approved
five-host shutdown and cleanup schedule before channel bootstrap. No new
listener, keys, instances, plan, or public opening.

## Declarative package

- **Stock runtime:** authenticated #295 Ubuntu x86-64 validator kit and its
  bundled Python, stock candidate/guard.py, candidate/service.py,
  candidate/runtime.json, candidate/web/{port.py,field.py}, candidate/baseline,
  and candidate/lib/{libcrypto.so.3,libssl.so.3,libsodium.so.23}. Verify the full
  original inventory with the merged #296 procedure. Neither libs nor 770 stock
  modules are changed. The stock disabled check is safe without peers:
  bundled Python with -ISB, candidate/service.py, runtime digest, then
  check disabled. It returns authority:false. This proves runtime inventory/
  compatibility only, not current disks, channels or network liveness.
- **Coordinator local source:** original field_driver.py, commission.py and reconcile_guest.py
  from the independently pinned private archive; new prepare_observed_h2.py,
  h2_restore_readback.py, guarded_h2_round.py and private_h2_h4_run.py, alongside
  the already reviewed private signed-grant courier/coordinator modules.
  Use stock Python with bundled libraries. For offline preparation load the
  authenticated installed stock modules using the original
  reconcile_guest.load_stock check (entry imports only), and read the
  authenticated review with field_driver.read_review. No stock signer starts.
- **Per-seat guest package public files and dependencies:** place reviewed
  seat_resume_h2.py bytes at the **staged** basename seat_resume.py, h2_restore_readback.py,
  original guest-resume.sh, inspect_store.py, reconcile.py (its read-only
  sql_snapshot), reconcile_guest.py, field_driver.py and its original commission.py import. Preserve the old
  original seat_resume.py and every historic source outside this new stage.
  Add exact independently verified review.zip, h1-seal.json, h2-seal.json,
  the later retained H2 checkpoint, current same-floor renewed H2 checkpoint,
  and plan.json. deps.sha hashes every byte in the per-seat archive.
- **Established channel source:** retain exact original bootstrap-restore-seats-r4.sh
  and cloud-resume-channel.sh matching historical package pins. The cloud
  channel verifies guest-resume.sh by hash and passes seat / existing host /
  volume / guest cutoff / manifest pins via the existing authenticated EICE
  SSH master. The unchanged guest script mounts ro,noload for verify, rw for
  serve, and invokes the staged basename seat_resume.py in both modes. It
  therefore selects the **new H2 verifier** uploaded in this run’s exact deps.sha,
  not the historical path. Scope private known-host material, EICE, infrastructure
  identity and actual device parameters to the prior authorized channel.
  Do not reuse the old coordinate-native-only/run_resume_field/resume_inlet
  entrypoints: their H1 floor and the prior H2 payment are hardcoded.

## Private inputs and finite sequence

1. Read current authentic H1/H2 cert bytes and their independently retained
   native commitments, original review, chain/Genesis/witness-policy pins,
   exact previous H2 transaction ID, old and renewed H2 byte pins. Field
   operator supplies the actual authorized decision reference and independently
   verified JSON SHA. Provide private existing per-seat target map
   (instance/volume/port), existing envelope bounds, and real guest/AWS cutoff
   epochs under the outer authority. The signed H2 witness must outlive its
   active guest timer. Respect the original boot wrapper’s tested per-guest/
   channel timing protections; do not treat the two-hour outer authority as an
   extra wait, use a fresh same-floor witness if necessary.
2. Invoke prepare_observed_h2.stage with the verified stock context,
   review manifest/roster/profile and exact byte/dependency pins. It creates
   restore-bootstrap.json (includes AWS outer stop and pinned per-seat
   preflight hashes), restore-decision.json (exact private SHA-pinned Pipe
   args), four per-seat guest directories and channel records. It never
   executes an argv. The existing authorized shell bootstrap separately
   checks its authentic STOP readback and activates only the previously
   approved, already-running access paths.
3. Hold one ExitStack for all four guarded_stdio_seats, exact native H2 ledger,
   and the operator's witness exchange. Read ro preflight independently; the
   new H2 guest code compares original retained floor plus exact certified
   H1/H2 bytes, rejects active/future state and pending operations, reads
   SQLite with unchanged prior WAL-aware immutable/copy procedure, and never
   reads a vote key during verify. GuardedRound.restore_h2 opens the existing
   enrolled stock serve pipes only after the four checks. Each stock seat loads
   its own local existing validator role; never move a key to coordinator.
4. For one claimed grant use GuardedRound.offer_exact once with exact native
   visitor ID and H2 ledger. It records the claim before four stock admits,
   and polls only authenticated stock frames thereafter. The local Ubuntu
   process independently replays and witnesses the exact H3 native seal;
   certify via accept_witnessed, keep the returned H3 native ledger and witness
   predecessor in memory, then do the same once for the browser-signed
   visitor→Alice payment at H4. The two local witness roles never sign a
   sponsor/payment intent. The previous Ubuntu H1/H2 one-use launch script
   must not be invoked unchanged; use reviewed stock witness functions with
   actual next-height proof and separately verified public native metadata.
5. At both next heights accept_witnessed verifies three native signers, two
   witness parts on the exact seal/transaction, four identical stock
   acceptance/inclusion receipts and post-accept per-seat measure for exact
   identity, height, tip, state and empty pending queue. Store and compare those
   four authenticated readbacks with the independently replayed chain state.
   Old inspect_store.py observe/compare is frozen H2-only and is not an H4
   observer. Exact H4 browser receipt and STOP/cleanup remain required.
6. An ambiguous admission/accept is a read-only reconciliation by exact ID and
   reserved stage. Neither this adapter nor its caller resends or restarts a
   partly used stage. Release all four stdio pipes once, preserve native readbacks,
   then use the independent exact-five STOP and cleanup mechanism and verify it.

## Reproduction

From a private fixture directory, after authenticating stock #295, stage
h2_restore_readback.py, seat_resume_h2.py, guarded_h2_round.py,
prepare_observed_h2.py, and both tests. Supply the exact old reconcile.py as
a source dependency there. Run its pinned interpreter with the bundled library
path, and PYTHONPATH equal to the kit candidate/baseline plus the reviewed
source directories, on test_h2_restore_readback.py and test_guarded_h2_round.py.
No real AWS, operating chain, credentials, live disks or sockets are touched by these
targeted tests; separate stock loopback integration covers actual local pipes.
