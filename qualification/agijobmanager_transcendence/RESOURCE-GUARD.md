# Local funded-Job load resource check

Record one Linux boot commitment and one absolute monotonic deadline at campaign start. Reuse both when resuming on the same host. A boot change requires a separately reconciled run decision. Freeze reserve sizes and batch estimates using the scope of the intended workload. The guard checks the actual batch filesystem. Put temporary files there as well, or check the temporary filesystem separately before proceeding.

Use the check after verifying the previous batch's certified receipts and before submitting the next batch. The time estimate covers completion and reconciliation of the whole next batch. A refusal leaves the existing ledger and evidence untouched. The last verified checkpoint identifies the point from which to reconcile a later continuation. Preserve both accepted and refused checks outside the load directory where practicable.

```sh
# Once per campaign; persist both values with the campaign inputs.
BOOT_RECORD=$(sha256sum /proc/sys/kernel/random/boot_id)
BOOT_SHA256=${BOOT_RECORD%% *}
DEADLINE_NS=$(python -c 'import sys, time; print(time.monotonic_ns() + int(sys.argv[1]) * 10**9)' "$WALL_SECONDS")

# Before each batch, after reconciling the last checkpoint.
python -m qualification.agijobmanager_transcendence.resource_guard "$CAMPAIGN_STORE" \
  --deadline-ns "$DEADLINE_NS" --boot-sha256 "$BOOT_SHA256" \
  --minimum-free-bytes "$FREE_BYTES_FLOOR" --minimum-free-inodes "$FREE_INODES_FLOOR" \
  --next-batch-bytes "$NEXT_BYTES" --next-batch-inodes "$NEXT_INODES" \
  --next-batch-ns "$NEXT_TIME_NS" --checkpoint "$LAST_VERIFIED_CHECKPOINT" \
  --receipt "$NEW_RESOURCE_RECEIPT"
```

Exit `0` means that the observed headroom meets the supplied reserves. Exit `2` records a resource refusal. Exit `1` means the environment or receipt could not be verified. Continue a batch only on exit `0`. The receipt path must be new. The command emits the observed decision to stdout before attempting to retain an optional receipt so the invoking supervisor can preserve it if that write fails.

The check is observational. Concurrent writers may consume free space after sampling, and longer-than-estimated work can cross the time budget. Enforce hard service bounds with the site's applicable process, storage and workload controls. The command never kills work already in flight, authenticates a checkpoint on behalf of the caller, or claims durable deployment, physical elapsed service, or any funded-Job milestone.
