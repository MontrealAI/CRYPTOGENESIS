# Two disjoint diagnostic-only commands

**Review only.** Neither command starts a validator, loads a signer,
submits a transaction, creates Genesis, starts a gateway, or authorizes
AWS. Use an exact reviewed source checkout and separately authorized
diagnostic envelope.

## Scratch ext4 kernel check

Already-privileged authorized diagnostic supervisor only (no privilege
changes by the program), with no arguments to the Python runner:

    /usr/bin/unshare --mount --propagation private -- /usr/bin/python3 -ISB /absolute/reviewed/source/scratch_mount_diagnostic.py

This program creates its own private scratch backing inode, proves its
exclusive association with the exact kernel loop and keeps its descriptor,
rules out preexisting configured block device collisions, then formats
**only** the exact scratch descriptor. Marker write and fsync happen only
inside that scratch filesystem. Verify RO→RW→normal unmount→RO recovery and
exact loop detach. HOLD means do not guess at cleanup or loosen the fence.
Actual kernel/device/cleanup behavior remains unqualified until this command
passes in the authorized diagnostic environment.

## Original journals: mount-only, all four

Use the previously approved-style authenticated EICE and original seat to
host to encrypted volume readback. Hold the exact source quiescent and
mount each original ext4 volume strictly ro,noload,nosuid,nodev,noexec,
using the existing diagnostic driver. No recovery or RW mount on originals.

    "$KIT/python/bin/python3.12" -ISB pending_observer.py \
      "$KIT" "$STOCK_CONTROLLER_DIR" "$PINNED_WAL_SOURCE" \
      "$REVIEW" "$SEALED_STAGE" "$PLAN" "$PLAN_SHA256" "$EXACT_RO_MOUNT" "$SEAT"

Use the exact pinned #303 plan/file contract, corrected stock H2 loader and
#308 preflight module; the CLI calls stock H1/H2 replay and original
pending-round observation. No operational private signer or vault material
is needed. It verifies the per-seat report and read-only/no-recovery mount
state before and after. The supervisor independently authenticates the
exact original volume and one-to-one seat binding before invocation.
Retain only bounded reports via private authenticated transport. Confirm
normal read-only unmount and exact STOP/ingress cleanup. Any missing,
unknown, diverging, or retained-finality evidence stops this pending-only
track. Neither diagnostic licenses a new submission or writable recovery.

## Offline checks

    /usr/bin/python3 -B -m unittest -v test_scratch_mount_diagnostic
    /usr/bin/python3 -B -m py_compile scratch_mount_diagnostic.py pending_observer.py

Unit tests mock identity/cleanup paths and reject arbitrary input. They do not
exercise EICE, AWS, real mounts, or original volumes. Use disposable source
for all testing; production debugging is out of this packet.
