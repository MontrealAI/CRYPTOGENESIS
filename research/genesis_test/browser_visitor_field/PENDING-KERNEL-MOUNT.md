# Pending-only Linux mount callback (review only)

**No live execution or authorization.** Reuses the design in #311 and the stock
coordinator in #310; this package supplies Linux argv/readback and a guest bridge,
not a provider lease, SSH server, deployment entry point, or authenticated release.

The trusted supervisor must authenticate scope, kit, current H2 witness, AWS
identity and seat-to-volume mapping using the already independently pinned host
fingerprint. It must hold an exclusive provider/guest-device fence before
building MountSession and until stock stops and unmount readback passes; all
potential writers must be excluded, including other Linux namespaces, through
that interval. Use a private mount namespace, pin the canonical block node
(including its Linux device number and provider serial separately), and use a
private empty mount point. Do not remount ext4 ro,noload as writable. The adapter
instead checks the internal journal/clean state, unmounts normally, rechecks the
same block descriptor and the filesystem, then mounts fresh. Recheck that the
actual approved diagnostic mount flags match this source before field use.
A busy/unknown unmount is HOLD/STOP, never lazy/forced unmount or a release of
the device fence. Mount failure may require read-only operator reconciliation;
never infer that the filesystem was not modified from an ambiguous exit.

Use #308's signer-free readback in the guest attestor. Read and compare live seat
reports over pinned independent SSH channels, with the expected four-report
digest delivered over the authenticated operator path and never taken from a
guest response. After #310's durable no-reopen claim and current-witness check,
each guest bridge repeats four-report schema and local source checks. Its
fixed-stock opener must create only the stock pending process behind the exact
#304 decoder; never use a generic shell/opener or forward arbitrary byte
streams. The supervisor retains the token and never relaunches a consumed
scope. Do not expose the test adapter or configure an Admit operation. Existing
#310 handles 3/4 stock finality, fresh 2/3 history witness, and four receipts.
Complete EICE and independent four-SSH coordinator integration remain open:
the bridge is an in-process executable contract, not field transport proof.

## Tests (qualified stock Python/source tree)

From this directory, use the pinned stock Python plus native package and
qualification source paths used by #310:

    python -B -m unittest -v test_pending_kernel_mount test_pending_mount_bridge

This turn ran nine unit tests in a source harness with mocked kernel, process,
and transport callbacks and a stand-in for the existing canonical report
digest helper. The exact #310 stock and decoder behavioral evidence is
separate; do not promote these mocks to live qualification.

## Smallest diagnostic-only field verification

In one separately authorized, pre-armed exact-host diagnostic window, conduct
two **disjoint** checks. No original disk writable mount, no stock signer,
no transactions, no witness renewal, no gateway start:

1. On one equivalent validator host, with the original state device excluded
   explicitly, use a freshly created sparse file on scratch/root storage (not
   the original validator data mount). In a private mount namespace, map that
   file to a temporary loop device, record the loop’s backing file and distinct
   major:minor, and format **only that newly created scratch device** as ext4
   with its internal journal. Run MountSession on this device under an
   independent cooperating lease and pinned scratch identity. The only callback
   after RW verifies a scratch marker and fsyncs it; no native process. Observe
   empty → ro,noload → empty → rw → empty from mountinfo and verify the marker
   from a subsequent scratch RO read. Confirm normal unmount and detach only
   the exact temporary loop. Never attempt an original RW mount in this window.
2. Use the previously authorized-style read-only path on each of the four
   original volumes, keeping all signers inactive. Authenticate each EICE host
   and original volume mapping independently, verify read-only mount options
   and the #308 copy-only SQLite DB/WAL handling, and collect only the sanitized
   four current attestations covering the H2 anchor, exact queued ID, validator
   and peer binding, native round marker, digest and HOLD reason if any.
   Treat missing evidence, divergent or stale reports, orphan WAL/SHM, changed
   source or anomalous ext4 state as HOLD. Normal unmount and independent
   exact-host STOP readback are required. Do not “fix” an original journal.

Only the scratch kernel test can qualify this mount adapter's actual commands;
only the second check can establish what currently exists in the original
journals. Neither qualifies written original-state recovery or authorizes it.
