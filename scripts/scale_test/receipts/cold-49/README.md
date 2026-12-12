# Two-site TEST recovery record for docket #184

**Live HOLD.** The records in this directory are disposable offline evidence. No site, host, custodian, deployment or independent witness has accepted the pilot here. The [existing intake](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7641861582) is the only authority for actual assignments. The [pilot disposition](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653286420) reports the redacted status. Never put private credentials, operator directories, hardware or location identifiers in Git or the docket.

## Evidence boundaries

* The [original offline PASS](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653128059) retains 66.102 and 66.353 seconds, 95 certificate identities and its own pins. Its temporary copies expired.
* `forecast.json` and `control.json` record a fresh signed 160-epoch control at `899b23b4a9f27cc98acc2fa4974c42ec26de43e6` with the same installed wheel as the original. The two new full public archives include 834 causal entries each. Each has an independent file hash and an extracted inventory hash in `request-{slot}.json`. The hashes identify the bytes held privately. Only the holder can grant access.
* The deployed worker would receive the preceding pool's reserve through h91, its own through h91, then foreign h92–418. The offline conversion in [offline_relay_backup.py](../../offline_relay_backup.py) selects those 509 records in that order from each validated fixture. All 420 local certified seals are identical. The full fixture was also restored and verified separately. `relay-request-{slot}.json` pins the exact repacked ZIP, source ZIP, extracted inventory, h415 tip and h420 checkpoint. A repack can have different ZIP metadata.
* All local cold trials use isolated processes and fresh stores on memory-backed scratch. No OS or device cold-cache claim is possible here. Withholding one local file route exercises the offline fallback only. The live fault requires a responding proof server to be stopped, its absence observed, and the local reconstruction to authenticate alternate providers. No physical link, independent recovery or live admission credit follows from these measurements.
* Keep both signature families. Each seal is reconstructed and checked against the exact preceding certified state. The native reader verifies the full signed history. The concurrent dependency reader independently checks the causal feed. The longer fixture has two verified substreams, with the shared reserve checked in both and cross-domain signer ownership reconciled. Each run starts with empty in-process verification state. Only the verified resolution index leaves the dependency reader. No precomputed state or persisted index enters the verifier.

## Reproduce a retained offline backup

Use the reviewed source and its matching isolated installation, provider and archive commitments. Verify the protected inputs against independent pins. Use a new output directory for each attempt. Below, `$REQUEST` is one of the committed request files and `$PIN` is its external raw SHA-256. The ZIP belongs to the corresponding request. Run from the repository root.

```bash
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$VERIFIED_PROVIDER"
"$PY" -I scripts/scale_test/cold_rehearsal.py "$REQUEST" "$PIN" "$ARCHIVE" "$NEW_DEST" \
  --offline-missing-copy "$WITHHELD_PRIMARY"
```

For a serial control add `--reference` on the same bytes. Neither offline switch is permitted on a live request. Read `outcome.json` and `timing.json`. Compare the complete chain, height, tip, state root, backup and outcome hashes. A partial report, missing ZIP, outage mismatch, invalid parent, missing phase, invalid family, or timing overrun holds the stage.

## Independent admission and verification

1. Codex Site validates the original protected bookings. Both sites bind the same run ID, overlap through recovery, and commit site and operator acceptance, local signer and journal custody, storage and host allocations. Include measured per-pool `backup_bytes` and an archive reserve sufficient for that copy. Budget the protected transfer drop, independent witness scratch, store, retained evidence and relay costs separately. Measure net spare resources after all existing commitments. Use zero incremental cost only.
2. Use [rehearsal.py](../../rehearsal.py) for the unchanged workload contract and additional `cold_protocol` from `live_contract()`. Pin `verification_until_ms` through the agreed replay window. The protected verifier commits `verified.domain_acceptances` in slot order, `witness_backup_route_accepted`, `backup_retention_sha256` and `measured_links_accepted`. The separate witness must also authenticate both actual chain IDs, membership and schedules before any worker starts.
3. Both site network operators supply the two actual directed `intersite` records for the protected route. Each contains `from_slot`, `to_slot`, ordered reservation fingerprints, `run_id`, `measured_at_ms`, authenticated `sample_sha256`, `physical_path_verified`, verified payload bytes, transfer time in microseconds and measured round-trip samples. The field names are `reservations`, `verified_bytes`, `transfer_us` and `rtt_us`. The checker derives goodput and latency percentiles. Only the authenticated intake can establish real network path, administration and cost. Check headroom with [federation_stage.py](../../federation_stage.py) `check` before dispatch.
4. Codex Runtime binds the exact source, tree, installed wheel and provider. Require full coverage of h100–415 in one witnessed outage, including all 98 performers. Preserve the existing quorum-loss, retirement, credential fencing, decision and conservation gates. The local archive and witness drop are distinct. After h420 the site publishes `pool-{slot}/public-backup.zip`, stops the first sorted active provider and releases `cold-request.json` after confirming the fault. Pin the request through the independent protected route.
5. On the separate witness host use the same isolated command with **neither offline switch**, the independently pinned live request and the remote read-only source. Never prefetch the archive. The monotonic timer starts before first source access. It includes transfer, extraction, inventory validation, native proof and dependency replay, store opening on the newly verified h415 base, h416–420 catch-up, close, reopen and durable outcome readback. The clock ends after an independent verifier has the matching durable outcome. Seals and feed durations overlap within `proof_verification`. Count that interval once. The hard limit is 30,000,000,000 ns, with no rounding down. Existing peer reconstruction also retains its separate 30-second threshold.
6. The witness records the actual observations using `provider_offline`, `fresh_isolated_process`, `remote_transfer`, `backup_available_until_ms` and the unmodified `outcome` and `timing` objects. Retain adverse evidence immediately. Only the independent holder can approve `message("cold-recovery", manifest, slot, observed)` for both domains. Return `{observed, approvals}` through `witness/cold-{slot}.json`. Capture the request and response under `native/`, and the witness's actual `received.zip` beside `native/` per slot. Pin these files in the protected capture. Keep the bytes available through the agreed window and preserve failures before retrying.
7. The independent holder runs `replay` on the full pinned capture, then supplies the separate dual-family `independent-replay.json`. Only matching `verify` output can credit this TEST stage. Use a new run ID and fresh capacity after any failure. No successor, release, public enrollment, monetary launch or 10,000-active credit is authorized here.

## Interpreting the measurements

The [offline timings](measurements.json) preserve the slower cases, rejected optimizations and interruptions. All qualified statements below refer only to local application proof caches, new native stores and local file access. Local transfer time has no intersite bandwidth meaning.

| Reader on identical relay ZIPs | Slot 0 (s) | Slot 1 (s) |
| --- | ---: | ---: |
| Serial reference | 46.215 | 46.446 |
| Concurrent history verification | 30.563 | 29.764 |
| Concurrent verification plus next-seal decode | 28.144 | 29.171 |
| Confirmation, identical outcome hashes | 28.948 | 28.311 |

Decoding the next seal begins inside the measured interval. The reader compares the decoded anchor to the certified parent's canonical anchor before native verification. It never accepts a proposed state snapshot. The whole optimization includes overlapping native seal checks with full causal history replay. CPU scheduling and temporary filesystem performance varied, so these observations do not isolate the effect of decoding alone. Keep all slower results.

Even these local times leave little room for a remote transfer. Subtract each run's transfer phase from its elapsed time. With the slower non-transfer result for each slot and no additional delay, the witness would have 1.360 and 2.029 seconds to receive 371,831,592 and 371,553,818 bytes respectively. This implies about 2.19 and 1.47 Gbit/s of delivered payload on that route if all other costs repeat. Site and witness hardware can change these costs. Measure each actual path before admission. No new protocol limit follows from the estimate.

The separate 100-validator first archive 16621748121 (SHA-256 `feeffd1c88553009940c623f130739bce1181811302b9f2c00fe2e8fcea4a539`) passed a read-only ZIP integrity check. Its verified-local-stage.json SHA-256 is `b0584c85a11dbad5643ad5f678a69f98cb937fec0c97bad1f59d7486a95875e1`. Its 6,775,377,920-byte workspace peak agrees with the sampled profile. Preserve the higher historical 6,789,894,144-byte adverse observation plus 268,435,456 free bytes and measured host-specific support. The 8.870-second cold measurement on that distinct workload cannot qualify this rehearsal.

## Separate offline count comparison

The [predeclared addendum](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653286420) adds B and C to the 4 × 49 and 8 × 49 diagnostics. The first 8 × 49 C terminated before settlement and is excluded. The [interruption record](adverse.json) retains its plan commitment and partial public progress. Its complete rerun used a fresh disposable history and the identical plan hash. Each independent diagnostic case used a single CPU, fresh fixture identities and 24 epochs per pool, with 218 signed duties per pool. Keep the existing 160-epoch, 1,578-duty pilot workload unchanged.

Use a separate checkout at `31d49d87a15d02700529bea559ac0c620670683b` for the [original diagnostic](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653251710). With its original installed wheel, run this command from the pilot checkout to combine the pinned archive with [the four new cases](comparison.json). It checks the original inputs, every terminal history, voting and settlement receipt, then produces the comparable windows, grouped metrics and contrasts.

```bash
"$BENCH_PY" -I scripts/scale_test/repeat_count_comparison.py "$BENCH_CHECKOUT" \
  scripts/scale_test/receipts/cold-49/comparison.json "$NEW_COMPARISON_DIR"
```

| 49 members per pool | Median campaign CPU (s) | Median workspace (MB) | Mixed 1/s windows with backlog | Median closed/s at 2/s | Median closed/s at 4/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 pools | 159.340 | 209.10 | 0/3 | 1.5 | 1.0 |
| 4 pools | 301.573 | 396.40 | 1/3 | 1.5 | 1.0 |
| 8 pools | 586.308 | 769.95 | 0/3 | 1.5 | 1.0 |

The [63 windows](windows.csv) offered 360 payments. Of the 320 completed within their windows, 186 were local and 134 cross-pool. All 40 late payments finished in drain. All 18 windows at 2 and 4 mixed offers/s had backlog. The 4 × 49 C mixed window at 1/s finished its eighth payment 339 ms late. Count it only in drain. Adding pools produced no median gain on the two faster sweeps with one serial verifier. The [grouped statistics](summary.csv) and [matched contrasts](contrasts.csv) cannot rank actual concurrent sites. The 42 histories include 9,156 diagnostic fixture duties. None count toward the live pilot.
