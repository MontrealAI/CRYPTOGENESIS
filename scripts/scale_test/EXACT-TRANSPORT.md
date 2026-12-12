# Public TEST evidence transport for the exact single-host progression

[Dispatch record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7658119960) · [Storage handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7658518817)

No trigger, launch or admission authority. The in-flight 250 source is unchanged. Use only the one approved successor controller. Never use these helpers to convert an interrupted receipt into success. Keep each attempt in a separate directory, including holds and partial histories.

## Installed local evidence

The 20,000-item guard on a single protocol JSON object rejects a 2,048-role local observation and the 4,919-row public retention table. The transport branch keeps that guard for protocol objects. In an isolated TEST driver, after validating the plan, wrap the entire existing campaign including subset export as follows. Use the actual output directory, with the same absolute path passed to the campaign.

```python
from local_scale_evidence import local_records
from subset_evidence import capture_adapter

with local_records(native, n=n, epochs=epochs, terminal=terminal), capture_adapter():
    committee_rotation_campaign.main()
```

If the existing launcher calls `subset_evidence.launch()`, it already wraps the campaign in `capture_adapter()`. Use only `local_records` around that call. The wrapper scopes checks to the runtime sample and three local files in that directory. The codec and wallet modules used by the application, packets and signer are unchanged. Keep the controller's separate report handling for the original 4,096-block and 4 MiB local report guard. Test the combined path before admission. For new stages, use `RuntimeRows(trace_path, n)` in check_stage and the streaming schedule and resource readers here. A sample can have fewer peers during setup, outage or exit. The duty checks require the same full roster, stable processes, certified positions and matching committees throughout the registered window.

## When a transport constraint binds

Only pack the existing reviewed public output, never the private campaign workspace. The controller seals that tree with `ladder_index.py` first. Keep its SHA-256 in the authenticated handoff. Use the measured usable per-object payload after packaging overhead and allow disk for the stream, checksums, downloads, extracted tree, native subset restoration and replay. Set `PAYLOAD` to the verified value on the actual route. There is no limit on the aggregate size or number of parts in the helper.

```bash
set -euo pipefail
d=scripts/scale_test
"$py" -IB "$d/ladder_index.py" "$PUBLIC" "$INDEX"
"$py" -IB "$d/public_segments.py" pack "$PUBLIC" "$SEGMENTS" \
  --inventory "$INDEX" --payload-bytes "$PAYLOAD"
sha256sum "$SEGMENTS/transport.json"
```

Retain the printed root hash outside the transport. Keep every `data-*.bin`, `catalog-*.txt` and `transport.json`. Transport separately when a single archive would breach the provider limit. A single new ZIP containing every part can still exceed that limit. If the free platform cannot carry the full set, preserve the originals and record HOLD. The stream begins with the byte-exact index, followed by each indexed file in order. Any file, including the inventory, may cross part boundaries. Catalog pages contain one lowercase SHA-256 plus LF per data part, in order. The root binds all page bytes in order, the stream size, number of files, index hash, part size, part count and page count. Each page fits the selected payload. File contents are streamed. The file index itself is parsed in memory.

On a clean signer-free reader, collect the entire set in a new directory. Get `ROOT_PIN` and `INDEX` from the trusted original handoff. Restore to a new directory outside the source.

```bash
"$py" -IB "$d/public_segments.py" restore "$DOWNLOADED" "$RESTORED" \
  --inventory "$INDEX" --manifest "$ROOT_PIN"
"$py" -IB "$d/ladder_index.py" "$RESTORED" "$INDEX"
```

Require the controller's independent full replay on the restored tree, including the original host and schedule pins, all signed duties, subsets, recovery, settlement and terminal checks. The transport result always carries `qualification_credit=false`.

## Reproducible control

Use [historical artifact 16618525921](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48978220649/artifacts/16618525921) with SHA-256 `638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0`. Extract into a disposable public directory. The original archive contains 217 files. Add an index only to the disposable copy with `INDEX=$("$py" -IB "$d/ladder_index.py" "$PUBLIC")`. Pack and restore as above using a 1 MiB diagnostic payload and the matching installed interpreter and provider. This test uses a complete historical seven-role smoke receipt. It supplies no new live counts or qualification.

| Check | Expected value |
|---|---|
| Inventory SHA-256 | `0d334cb4faaa9d8b52b7f126cf22ab444bec398e4cdd6b2fbd50e6d096bb3383` |
| Stream | 32,078,772 bytes, 31 data parts, 1 catalog page |
| Root SHA-256 | `d33e5ce5f648ead995e8146502836c61aebd444f9a58460f6dbc107b39a3dfe6` |
| Verification stdout SHA-256 | `b9f3c75bb5fb0f9becf34215d4d7d166c96c6e45129edafb5c1d3867ff63b846` |
| Keyless replay | h47, 174 performed duties, 144 included duties, zero missing |
| Receipt SHA-256 | `445e2bc2cd56bc3a2589acae1a6c5a58e4415abde7485e5178a28d4675d28968` |

```bash
"$py" -IB "$d/receipt_bridge.py" "$RESTORED/smoke" --diagnostic 7 --paid-seven-v1 \
  --source 9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e \
  --tree 570e9654cee342a214a0eb1c9beb7fea059ccf9c > smoke-checked.json
cmp smoke-checked.json "$RESTORED/smoke/receipt-bridge.json"
python -B -m unittest tests.test_exact_local_evidence tests.test_exact_public_segments \
  tests.test_scale_stack_cost tests.test_scale_window_checks tests.test_subset_evidence \
  tests.test_public_retention_profile tests.test_shared_test_proof_layout tests.test_host_ladder \
  tests.test_successor_capacity tests.test_receipt_bridge
```
