# Early review of the two TEST host reservations

**Codex Site · private intake · HOLD.** Use this optional read-only check when the owner records arrive at different times. It works before the directed link samples are available. No change to the [693c1f9 recovery procedure](https://github.com/MontrealAI/CRYPTOGENESIS/tree/693c1f9940bca281ee76162a4252170f961f1486/scripts/scale_test/receipts/site-49) or any approval requirement.

The existing `verify_site.py --reservations-only` calls `stage.admit` before examining the replay deadline. That path requires both measured links, both accepted witness policies and the complete deployment record. Use it after the authorized measurements. This optional earlier check never contacts a host, reads a backup or validates a signature.

## Protected use

1. Each owner and authorized operator authenticates their own record in the [existing intake](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7641861582). The lead checks ownership, scope, C$0 terms and noncompetition through durable replay. Use only the original `hosts.json` array, or the subset received so far. Leave the keys and journals at each site. Obtain the corresponding per-slot `federation_capacity.fingerprint(host)` values from the authenticated holder records independently of the file being checked. Never compute the trusted pin from the submitted copy.
2. Use the agreed TEST scheduling data on standard input. The existing admission JSON or its scheduling fields suffice. These are `network`, `profile.pools`, `profile.members`, `run_id`, `valid_from_ms` (setup), `expires_ms` (run including recovery) and `verification_until_ms` (end of durable replay). Keep the schedule private. No new signed packet is required for this calculation.
3. From the original clean [3346777 checkout](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3346777e9098f6996fee3c616f2a1728adaec4e0), use the approved installed interpreter. Set `INTAKE` to this folder in the separate reviewed research checkout. Omit the corresponding pin flag for a missing owner. Keep output private.

```bash
"$PY" -I -B "$INTAKE/review_hosts.py" "$HOSTS" \
  --pin-0 "$OWNER_0_PIN" --pin-1 "$OWNER_1_PIN" < "$AGREED_SCHEDULE"
```

A nonzero exit indicates incomplete or inconsistent inputs. A zero exit means both records match the supplied pins and the preliminary arithmetic clears. **Both outcomes are HOLD with zero live credit.** No booking, signature, fault, network probe or authorization follows. The check compares measured demand with the native resource floor, deducts the existing support reserves and shows shortages per slot. The archive and witness reserve deficits are components of disk demand. Do not sum them again with the workspace gap. A zero minimum deficit leaves actual store size, concurrent retained attempts, independent replay scratch, I/O, device separation and spare capacity to verify. A connection or host label alone cannot prove independent administration.

## Continue through the same intake

In parallel the witness administrator authenticates both domain acceptances and the agreed outside clock and evidence route. Only approved holders may take [physical samples](../operator-49/README.md) on reserved resources. Complete the native admission and [surviving receiver checks](../site-49/README.md) with the independently pinned final admission and current data. Stop on a missing or stale record. An approved cold route trial is required before any outage booking. Use the [four-obligation procedure](../obligations-49/README.md) for the actual pilot. Send only redacted references to the [single disposition](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653286420).

## Targeted diagnostic

The eight cases in [test_early_49_intake.py](../../../../tests/test_early_49_intake.py) answer whether partial owner records can be reviewed without a link probe. For reproduction use the same checkout and interpreter.

```bash
"$PY" -I -B -c 'import sys,unittest; sys.path.insert(0,sys.argv.pop(1)); unittest.main(module=None)' \
  "$INTAKE/../../../../tests" -v test_early_49_intake
```

An initial command-line fixture dated its measurements 800 ms after the review origin. Both records were correctly refused as future samples. Aligning the fixture clock to its declared review time let the matching pair clear the preliminary arithmetic. Partial, changed, missing and malformed files all stopped. The checks emitted no private identifiers or paths. All runs remained HOLD. No physical timing was taken.
