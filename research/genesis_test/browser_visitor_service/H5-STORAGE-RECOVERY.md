# Community 00001 · isolated H5 storage recovery

23 December 2026 Montréal. Private storage exercise only. No live authority.

1. From the authorized operator console verify the same account, active Free Plan and coverage. Match the four known stopped validator hosts to their unique attached encrypted state devices. Exclude the gateway and every root volume.
2. For each state volume create one private standard EBS snapshot with a unique run tag. Require completed status, matching source ID, capacity and KMS key, no create-volume permissions, and nonzero snapshot data.
3. Restore one encrypted gp3 volume per snapshot in the same zone using a deterministic client token. On interrupted response reconcile using the run tag and snapshot ID before any creation. Require a bijection, no original IDs, zero attachments, available status and matching capacity and KMS key.
4. Read DescribeVolumeStatus independently for those exact four IDs. Require health ok and default initialization 100 percent for all. Keep the sorted private source/snapshot/restore/size mapping and health report under operator custody.
5. For an application recovery exercise use a separately isolated recovery environment with verified independent STOP, no validator process or signing authority and no public ingress. Independently bind the copied disk to the correct original seat and verify the mounted filesystem is read-only without journal replay. Never pass a copy as an original or relax the live boot fence. Use the authenticated stock runtime and field dependencies, the exact retained H5 proof archive, and the pinned WAL reader. Call inspect_h5.verify_restored with the private state directory, seat, archive, WAL reader and independently pinned seat binding. Require all four database histories, empty pending queues, no future votes and exact checkpoint. Any mismatch holds. No live start or fresh authority follows from this check alone.
6. For temporary cleanup verify original disks still intact and stopped, match the private manifest, remove only the detached restores, wait for inventory convergence, then remove only their temporary snapshots. Recheck inventories and original attachments. Preserve all original disks and historical receipts.

## Observed

Steps 1–4 and 6 passed. Four private encrypted snapshots, four 12 GiB isolated restores, all fully initialized and healthy. Temporary resources remaining zero. Five hosts stopped. No public listener. Private manifest SHA-256 97d13d2ce0629b8c4ba000918f9074917887828e0b948ce856196fdfbd599fcb.

Step 5 remains unqualified. The new reader reached the writable mount refusal with the actual pinned archive and WAL source. No clone was mounted, no stored database was compared and no separate durable validator backup was retained. The archive is historical evidence only.
