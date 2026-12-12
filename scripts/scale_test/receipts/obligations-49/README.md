# 2 × 49 TEST · Witness commitment to the four funded outputs

**Live HOLD.** This read-only check adds an explicit two-domain funding record to the [existing h415 procedure](../site-49/README.md). No changes to the pinned installation, either signature family, or the 30,000,000,000 ns limit. Only the existing protected intake can authenticate capacity, authority and physical observations. No service control, signing, booking or promotion takes place in this tool.

## Independently reproducible offline control

[Slot 0 proof delayed](delayed-0.json) · [Slot 1 proof delayed](delayed-1.json) · [Control status](status.json)

On separate keyless verification storage, use the two holder-retained relay ZIPs identified in the [plan](../site-49/plan.json). Keep this supplementary folder and its adjacent `site-49` folder in their reviewed tree. Run from the separate clean [3346777 checkout](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3346777e9098f6996fee3c616f2a1728adaec4e0) with the matching installed wheel and provider. The public redacted records alone cannot restore the private archives.

```bash
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$VERIFIED_PROVIDER"
for delayed in 0 1
do
  "$PY" -I -B "$CHECKS/obligations.py" --wheel "$WHEEL" --delayed "$delayed" \
    --temp-parent "$PRIVATE_SCRATCH" --output "$NEW_RESULTS/delayed-$delayed.json" \
    "$RELAY_0" "$RELAY_1" || exit 1
  cmp "$CHECKS/delayed-$delayed.json" "$NEW_RESULTS/delayed-$delayed.json" || exit 1
done
```

Each pass checks 420 public consensus seals on each history, including native certificates under both signing families. Both passes use the same retained histories. Only the order of proof delivery changes. Each h91 reservation funds one 17 TEST settlement and one separate 3 TEST refund. The h415 cut binds both chain IDs, tips, roots, the registry, funding blocks, four entitlement identifiers and directions. Public records use digests for the identifiers and underlying records.

| Certified cut | Spendable TEST | Application escrow | In transit | Observation |
| --- | ---: | ---: | ---: | --- |
| 415 / 415 | 1,960 | 0 | 40 | Four pending outputs |
| 415 / 416 | 1,960 | 0 | 40 | One local history advances, all four pending |
| 416 / 418 or 418 / 416 | 1,977 | 0 | 23 | Two pending, one claim, one cancellation |
| 418 / 418 | 1,994 | 0 | 6 | Two claims, two cancellations |
| 420 / 420 | 2,000 | 0 | 0 | Two settlements and two refunds |

The 418 / 418 comparison uses the retained h418 head from each source. A later local closure does not change that earlier certified cut. Each delayed-proof experiment first presents the settlement block before the corresponding claim has been verified, then the refund block before the corresponding cancellation. Both must fail for the precise missing-checkpoint reason and leave the certified state unchanged. The verifier then accepts the identical block after the required source receipt arrives. It separately re-presents all eight accepted decision and closure blocks. These repeated-block refusals are distinct from the original live worker requirement to reject a fresh duplicate action. No outage time, new duty, site, independent signature or launch credit follows from this exercise.

## Protected live use

Use only the already authorized TEST verification host outside the failed site. Do not stage either archive on the cold receiver. Pre-fault verification uses witness-held public histories separate from the recovery reader and its caches. Physical costs and evidence must be covered by existing noncompeting allocations. An initial capacity reservation does not book the disruptive fault.

Use `witness_cut.py ACTION --directory CAPTURE --admission ADMISSION --pin ADMISSION_SHA256 --wheel WHEEL --output NEW_FILE` with the same installed interpreter and working directory. Supply the admission pin independently. All steps retain the existing native and supplemental checks. The helper produces no witness signatures.

1. **route** runs before booking the outage. After the actual physical route preflight, the independent holder signs the original `route-preflight` observation with an added `surviving_route` object. [route_receipt](witness_cut.py) checks its exact fields, including provider, backup storage, outside clock, receiver reservation, verified bytes, direct transfer, source read, RTT samples and distinct evidence references. The network and backup holders must confirm that the failed site is unnecessary for storage, retrieval and timing. Verify both domain policies, full clock and retained bytes through the original verifier. Stop on absence, mismatch, stale evidence or an overrun. Preserve the failed directory. Only the authorized holders may book a fault after approval.
2. **freeze** runs on both public histories at the closed h415 duty barrier, before h416 and any imported settlement proof. Write its output as `CAPTURE/funded-cut.json`. Include its `funded_cut_sha256` and the surviving `route_receipt_sha256` in the original signed site-loss arm. Include the holder-approved `outage_order` with `authorization_sha256`, `test_only`, `failed_slot`, `route_preflight_sha256` and `booked_ms`. Its booking time must follow authenticated physical approval outside clock uncertainty. The independently pinned live ZIP is the actual site-cut backup. Never substitute a retained fixture.
3. **armed** checks the signed target, route and order and reconstructs the still-open obligations before the authorized fault. A match does not schedule or initiate an outage. On a genuine event the independent outside observer starts the original monotonic clock at confirmed loss. Preserve the original dispatch, remote access, transfer, restore, proof verification, store opening, catch-up and durable receipt readback. No part of that work consumes the pre-fault replay result. Require actual healthy finality during complete site loss, no affected finality, unchanged custody, same-parent return and no early remote closure.
4. **reconcile** runs after recovery and all certified h420 terminal actions. It reproduces the funding cut before checking each matched closure. Have the independent holder bind `funded_cut_sha256` and `obligation_replay_sha256` from the reviewed result at the top level of the original `site-disposition` observation alongside the existing live fields. Keep every adverse result and any signed HOLD.
5. **verify** adds `--capture-pin CAPTURE_SHA256`. The witness verifies the native capture, both domains, actual outage, signed disposition, keyless restore, original provider trials, roster duties and the funding and closure commitments. The external observer alone can attest independence. Keep holder records, keys, journals, addresses and machine details private. Publish only the redacted receipt in the [existing disposition](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653286420).

Do not advance 196 or 392 without independent predecessor evidence and the next stage's own capacity. No effect on the 10,000-active TEST requirement, any release decision or financial activation.
