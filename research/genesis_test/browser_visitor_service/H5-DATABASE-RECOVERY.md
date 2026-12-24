# Community 00001 · Native database recovery at H5

23 December 2026 Montréal. This completes the database comparison left open after the storage exercise. The original instances stayed stopped. No state was promoted or signed.

## Evidence

* Four independent restores from the stopped encrypted state disks reached a single isolated Ubuntu guest with encrypted root, private endpoint access only, no public address and no instance role.
* An external controller watchdog and a guest systemd poweroff timer were armed before attachment. The guest reported the active timer over EC2 console output. The guest was terminated during cleanup before either timer fired. These controls do not carry over to a launch window.
* The guest returned H5-OK in order for seat-c, seat-a, seat-b, seat-d and H5-COUNT 4. All four private SQLite snapshots passed integrity checks, exact Genesis and five certified block comparisons, checkpoint digest, binding consistency and empty pending checks. No future votes or active marker. No validator daemon ran.
* The independent native archive verification establishes the Block 5 supply of 10,000 TEST, original grant 100 and later wallet 84 after a 7 TEST payment plus 9 fee. This exercise compares bytes to that authenticated archive. It does not test key recovery, signing or public access.
* Manifest SHA-256 64fcaea0c0903153560e5dec122f89fa2bb4a8ca7d21141ae20b76bbc7a17d11. Guest template SHA-256 b8cf790954b4d2ebbd9c3adf46e55b7561ce1f0e4e87773de188317ad25fb93c.
* Closeout confirmed the guest terminated, boot volume absent, four temporary volumes and snapshots absent, four original state disks still attached, five original instances stopped and only SSH ingress in both existing groups. The active Free Plan remained unchanged. No durable cloned backup was retained.

## Reproduction

Use the stopped-disk acquisition and mapping procedure in H5-STORAGE-RECOVERY.md. Only perform a new recovery under separate operational authorization. The reference generator derives pins from the authenticated recovery archive under the pinned stock runtime. Its arguments are the baseline, a private work directory, the verified service directory containing recover_h5.py, an unused placeholder and the verified field import roots. Run from the private archive directory. Never publish the resulting map.

Use the exact guest template in this directory. In a trusted builder substitute @PINS@ with the Python repr of the decoded reference map, @DEVICES@ with repr of the ordered restored NVMe serial list (restore IDs stripped of hyphens), and @RUN@ with a unique alphanumeric run label. Launch only an approved clean Ubuntu 24.04 x86-64 guest, no credentials, no public IP or public ingress. Independently check the exact run and image, external watchdog and H5-ARMED signal before attaching only the listed clones. The script makes each block device read-only, mounts ext4 with journal replay disabled, and uses disposable /run SQLite copies for WAL processing. Collect only the status lines from the authenticated guest console. Require four unique seats and no holds. Terminate the recovery guest and reconcile temporary resources by manifest even on failure. Keep all private state and operational identifiers local.
