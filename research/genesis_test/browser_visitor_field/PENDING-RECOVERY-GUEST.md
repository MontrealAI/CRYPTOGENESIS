# Fixed pending-only original guest entrypoint (TEST source)

**Stage on the existing guest root/boot filesystem only, with the original
data volume unmounted or mounted strictly RO for authorized observation.
No sudoers, IAM, authorized_keys, SSH server or protected releases are changed
by these files.** Do not invoke it as a generic remote shell. The provider
still must independently verify exact hosts/EICE, permissions and STOP.

Via the previously authorized privileged staging channel, install the exact
launcher named `/opt/sovereign/pending-recovery-guest` and the hash-pinned
source dependencies under `/opt/sovereign/pending-field`; stage the previously
authenticated inactive #295 kit under `/opt/sovereign/pending-kit` (pin all
1,448 paths and manifest; no repackage or resign). Source is pinned externally
before the exact guest command is enabled. The mounted original state path must
not contain the code, kit, control files, locks, scratch, witness deliveries or
durable claims. Use the original already-approved privilege/resume route to
invoke the fixed launcher; if that route cannot run this launcher with mount
rights, hold rather than adding users/keys/sudo rules. The exact no-argument launcher invokes existing non-interactive privilege through a new process-private mount namespace; it does not change system mount propagation or permissions. Launcher syntax was checked, not executed. Preserve the exact
provider one-writer fence in addition to the local held `flock`; its durable
claims belong on the root filesystem. This package does not provision or
grant activation authority.

## Private inputs and staged-file order

Use `/run/sovereign-pending` and its `operator` directory private mode 0700
under the existing measured controller/guest owner. `bootstrap.json` is mode
0600, no symlinks, with exact tested keys:

- `seat, run, identity, runtime, stop, frame_bytes, provider_plan_sha`:
  #317 authorized digest-only plan and one seat's physical identity; the
  outer stop is the explicit external cut, not an extension of the shorter
  native witness expiry. Frame capacity is the measured #316/#318 transport
  bound without changing #304's exact outer native decoder.
- `kit, claim_root, lock_root, prerequisites, controller_source, source_pins,
  wal, strict304, observation_sha, review_sha, approval_sha`: authenticated
  original stock kit and code-only dependencies. The controller source
  directory contains exactly its independently hashed files including
  `reconcile_guest.py, commission.py, field_driver.py`. The #313 observation
  plan is pinned and contains the **one actually persisted H2 floor** as
  `retained.json`, no alternate checkpoint and no certified H3. It names
  exact H1/H2 seals and intended pending ID; also stage stock `review.zip`.
  The reconciler WAL file and #304 decoder match their existing exact pins.
- `node, volume, root_volume, mount`: verified original whole-NVMe state
  device and distinct original root/boot volume; one private empty mount
  point. This host needs the independently verified root and state serials
  one-to-one. The launcher refuses non-NVMe/partition fallback, root alias,
  unknown IDs or changed state. AWS EBS original mapping is independently
  verified by #318, not by this local serial assertion alone.

During warm-up the guest verifies immutable stock source and journal evidence
under #312 RO mount/lease and emits one framed RO readiness event. No signer
starts. On that same authenticated SSH pipe, it waits for the independently
authorized operator delivery **outside the stdin protocol**:

1. atomically stage mode-0600 `authority.json` with exact external #317 decision
   `{plan_sha,run,not_before,expires,decision,approval}`; use already
   independently verified Founder approval and existing authenticated private
   delivery. The guest checks exact plan, time and ACTION. This is not a copy
   of old stock native approval. The prior read-only diagnostic is insufficient.
2. Stage mode-0600 `scope.json` (exact canonical native pending cohort scope
   with current deadline) and `owner-h2.json` (exact already independently
   authenticated **bare** native stock checkpoint envelope; Ubuntu delivers
   it over the authenticated private courier only after all four guests
   are RO-ready). The guest independently replays original H1/H2 and verifies
   a fresh 2-of-3 same-floor renewal before #314 may arm.
3. Stage the mode-0600 `owner-scope-ready.json` marker **last**, containing
   `{run,scope_sha,owner_proof_sha,authority_sha}` (raw exact file hashes).
   Any pre-marker stdin input, missing, malformed, expired or foreign scope,
   stale witness, changed exact native queue/round or missing lease is HOLD.
4. Existing #314 independently pinned `pending-operator-barrier.json` is
   delivered only after the controller reads the exact four current reports.
   The same guest/stdio process retains its original RO device through the
   cohort barrier and immediate recheck before allowing #312 RW.

The historical stock `approval.json` is **only original native provenance**.
The adapter verifies already-existing exact restore bytes after the new
scope/witness/lease/barrier, then hands their digest to the original stock
entry point as required by the unchanged runtime. It never writes, replaces
or synthesizes that file, derives no current operating authority from it,
does not load a vote key in preflight, and exposes no Admit or transaction
resend path. If expected stock restore provenance does not match the untouched
original, HOLD and report; do not repair original files. On uncertain guest
cleanup it retains its lease while alive until external STOP/cutoff.

Five disposable pseudo-data tests passed: same-bootstrap/same-pipe RO-to-armed
handoff, changed journal refusal before RO ready, stale/wrong scope refusal
before attach, premarker stdin refusal, and separate exact external authority
plus witness hashes. No mounts, native signing, guest deployment, EICE or
original files in these five tests. Separate #316 remains actual stock over
four local SSH sessions.

    python3 -B -m unittest -v test_pending_recovery_guest

Source SHA a468efc86d69693095fb0e3857ed8ab6a505badae867bb92947a85973134ef94;
test SHA 2f428d5e6b23827248ec2ba08a8e4cfc1fd55013f2512af3087dda3144011dcd.

### Match the outer staging cutoff to the approved decision

Before starting the cohort, derive the outer deadline from the exact authenticated Founder decision and verify that **all four** install envelopes use `case.stop == authority.expires == plan.latest_stop`. Do not subtract a cleanup or handoff margin from this field: the guest checks exact equality when it receives the owner scope, not during read-only boot. A 120-second mismatch let all four seats report read-only readiness and let the coordinator verify the Block 2 witnesses, but the guests could not accept the next handoff.

Keep the independent AWS STOP schedule unchanged. The native working scope may end earlier: `scope.stop = min(native.guest_stop, checkpoint.valid_until - 1)`, with `native.guest_stop <= authority.expires`. This preserves the witness expiry and any real operational reserve without changing the Founder decision or the guest's authorization checks. Validate both relationships before generating the boot archive, and again against each sealed install manifest before activation. Never extend an issued decision or reuse a consumed authority. Reconcile the saved transaction and original validator journals read-only before permitting any further writes.

See [field evidence and deadline comparison](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7930622400). The regression uses disposable data; it does not report native Block 3 certification or authorize another field run.
