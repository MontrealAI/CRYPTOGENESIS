# Persistent pending-only remote control (TEST, no field authority)

The original #310 Cohort still authenticates the retained and current H2
witnesses, exact scope/runtime and replay. #312 remains responsible for
physical fence checks, exact mount transitions and unchanged original state
recheck. This module adds the synchronous control plane and independent pin
delivery contract. It does not start SSH or select any cloud target.

## Integration boundaries

- The sole AWS controller first verifies exact four existing instances and
  STOP/cleanup independently. No gateway start or browser operation is needed.
  Reuse the already verified per-seat EICE fingerprint, original encrypted
  volume mapping and private mount bootstrap. Do not take fingerprint or volume
  authority from the guest's self-description.
- Warm all four original fenced RO mounts, private fixed bootstrap, and
  exact runtime before obtaining the newly authenticated same-floor Ubuntu
  checkpoint. Obtain H2 witness just in time; the `stop` in the exact scope
  must be before the current witness's native expiry and no later than the
  independently verified AWS cutoff. Retained historical proof is not authority
  to resume. No new timer or witness validity extension.
- From the fixed private bootstrap call
  `serve_authenticated_stdio(bridge, scope, scope_pin, claim_root,
  operator_pin_dir, control_frame_bytes, check_window)`.
  The reviewed `bridge` is #312's PendingMountBridge, with #308 RO attestor,
  continuous provider/guest lease, and exact #304 strict stock client opener.
  Stage exact source dependencies, measured interpreter and bounded control
  frame size before the window. Derive the tested frame buffer from the stock
  budgets and JSON escape expansion; never weaken #304's bound or native decoder.
- For each pre-opened persistent authenticated SSH transport, create
  `Frames(read_fd, write_fd, max_frame=control_frame_bytes, stop=scope["stop"])`
  and a `RemoteSeat(seat, scope, scope_pin, frames, close_transport)`. Give
  those four seats to #310 `Cohort`, then call:
  `execute(cohort, original_roster, independently_deliver_and_pin_four_reports,
  exact_H3_witness_callback)`. The independent commitment callback pins the
  complete exact current report digest, and through the measured operator
  staging mechanism writes the same canonical LF-terminated
  `{"reports":...,"run":...,"scope":...}` to each guest's private
  `pending-operator-barrier.json` at mode 0600. The guest stdin handler cannot
  modify that file; the trusted writing mechanism is outside this source.
- All four RO reports are collected, privately pinned and PREPARE acknowledged
  before #310 re-reads all four. #310's controller claim is retained before
  the first ATTACH. Every guest keeps its own fsynced O_EXCL claim before
  attempting writable transition. #312 then immediately rechecks the same
  device and journal before RW. Only after all four attach confirmations may
  #310 send native Restore; native restore is one use per channel.

## Errors, evidence and stop

There is no Admit or resend operation. Lost response, reader deadline, bad
binding, stale/future witness, incomplete or changed reports, already decided
state, signer-stop or unmount uncertainty are HOLD. Never start a second guest
or delete a claim after an ambiguous response. Close every bounded channel;
on failure the external STOP envelope still requires readback on all original
hosts. Do not revert native writes or swap originals. Preserve any witnessed
H3 candidate and its receipts, even if the operation cannot establish all four.
A finished result requires stock 3/4, authenticated history 2/3, exact prior
ID once, and the four durable matching receipts with cleared original pending.
Nothing in this module turns a prior RO report into write authority.

The remaining Founder approval is **one private pending-only H2→H3 recovery
window** on the four exact existing validator hosts, permitting their original
disks to become writable after the complete cohort barrier, original validator
signing for the already-pending exact grant, and a fresh H2 plus conditional H3
witness. No resubmission, new payment, public opening, gateway, additional
instances or spend. Require STOP at the exact independently verified cutoff.
The diagnostic-only authorization does not cover this action.

## Evidence

Four independent disposable Linux guest processes completed this control
protocol over dedicated OS stdio pipes and mocked mount/native endpoints.
Three additional tests refused a late missing PREPARE (no attach at any seat),
partial or changed pin (no guest claim), and transport ambiguity (no replay).
The separate exact native #310 fixture tested four real stock subprocesses,
with #304, for one recovered H3. This newer network protocol has not yet been
qualified with those stock subprocesses behind actual guest SSH/stdio or with
the field EICE provider fence; it is not a full ready-to-activate release.
Do not infer a writable-original demonstration from the #313 diagnostic.

    python -B -m unittest -v test_pending_remote

Use the same exact pinned stock import paths as #310. The source harness for
the four OS pipe test stubs the canonical digest dependency for transport only;
it does not issue, validate or manipulate cryptographic signatures.
