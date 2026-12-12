# Runtime and Storage · separate 250 stage

**HOLD before dispatch.** The [registered forecast](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7657463641) exceeds its 335,544,320-byte shared public content reservation. The initial draw still spans 160 epochs, a disjoint handoff at height 497, all 1,578 assigned application votes at heights 501–816 and retirement through 819. The forecast establishes zero live duties. The seven-identity control remains unscored.

| Model through height 816 | Projected bytes | Over reservation | First projected excess |
|---|---:|---:|---:|
| Original single transaction copy | 340,347,999 | 4,803,679 | 808 |
| Two transaction copies in candidate and native block | 350,142,216 | 14,597,896 | 792 |

The first row reproduces 7,095 distinct intent pairs plus 9,111 minimum consensus pairs at 20,397 bytes each and 9,794,217 projected transaction bytes. The second row varies just that last term using the observed manifest structure. Neither calculation includes all other manifest fields, alternate certificate subsets, page indexes or heights 817–819. These are projections for the pinned inputs. Neither measures an SSD limit.

## Reproduce without signers

Use Python 3.12+ and OpenSSL 3.5+ from this directory. Set FORECAST_ZIP to TEST-184-Scale-Preflight-and-Proof-Costs.zip and SMOKE_ZIP to the [seven archive](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48978220649/artifacts/16618525921). [The receipt](retention.json) includes input, build, wheel, tree and draw hashes. Process success means verification completed. Read the explicit HOLD disposition. No path authorizes launch.

```sh
python3 -B -m unittest test_retention
python3 -I -B retention.py "$FORECAST_ZIP" --smoke "$SMOKE_ZIP"
```

The control uses the pinned 1.1.0 wheel inside temporary storage. It verifies the historical resource and recovery observations, publishes each exported seal twice through the shared reservation and checks that the second publication adds no charge. It removes one last-height pair from the temporary pool, checks rejection of both absence and same-size substitution, then restores 20,397 bytes from the independently pinned ZIP. It reconstructs and verifies every exported certificate from genesis to height 47. This simulates a missing provider using a second source on one host. It provides no network or independent-site credit.

Only 47 of 115 historical manifests were exported. Their 21,090,498 pair bytes, 32,768 index bytes and 1,346,868 manifest bytes reconcile to 22,470,134. The original reported full inventory was 25,116,108. Allocated file blocks including SQLite are reported separately and vary by filesystem. A reversible candidate encoding saved 562,783 manifest bytes by storing an identical proposal body once and restoring the original canonical bytes and digest. It changes no runtime, wire protocol or admission threshold. Even the one-copy forecast already exceeds the reservation.

## Before any 250 campaign

Runtime owns a prospective bound covering all allowed certificate subsets, page indexes, manifests, terminal operations, both signature families and the full duty window. Storage owns the complete immutable inventory and byte-for-byte cold reconstruction from an alternate provider. Both must demonstrate the retained representation fits, exercise missing proof pages, and separately account for cache, physical allocation, writes, working space and recovery. If a different envelope is needed, register and qualify a new profile prospectively. Keep this failure.

The stopped-stage checker is available for offline rehearsal. It has no positive 250 receipt yet. Use the original stage-plan.json solely for its pinned limits. The 250 schedule comes from the signed-off forecast inputs. Supply a sealed copy of the complete shared pool including its reservation ledger, a stopped stage with native/ and raw profile files, and independently authenticated anchors. Do not derive anchors from a suspect export.

```sh
python3 -I -B retention.py "$FORECAST_ZIP" --smoke "$SMOKE_ZIP" \
  --stopped-250 "$STAGE/native" "$POOL" "$LIMITS" --anchors "$ANCHORS"
```

The anchors JSON requires expected_tip (full checkpoint), draw_sha256 (pre-start rotation-preflight.json), trace_sha256 (public-retention.json), manifests_sha256 (SHA-256 over binary manifest digests sorted by height then digest), and receipts_sha256 (SHA-256 over binary file digests in receipts() order). Preserve those commitments independently during collection. The checker replays the parent committee and duties, verifies each retained alternative against the same parent and reconciles each charged byte. It checks resource and recovery receipts as observations. Live custody, safe halt, physical isolation, independent observation and full pre-start retention proof still need qualification. A partial export cannot substitute for the complete retained set.
