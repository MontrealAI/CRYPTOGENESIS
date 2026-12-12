# Complete shared proof retention for the single-host TEST ladder

[Controller coordination](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7658119960) · [Storage handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7658133062)

This optional adapter exports the **additional** public evidence alongside the selected seals. It grants no validator, quorum, admission or progression credit. It changes no installed package, protocol rule, duty, signer, journal or reservation. Only the single authorized controller dispatches.

## Integration on the actual host

Pin both scripts before startup. In the existing campaign process wrap the call to the installed `qualification.committee_rotation_campaign.run` or `.main` with `with subset_evidence.capture_adapter():`. Alternatively use the isolated wrapper as the campaign entry. In the profiler, replace the argument vector `["-m", "qualification.committee_rotation_campaign"]` with `["-B", absolute_path_to_subset_evidence_py]` for this entry only. Preserve the existing profiler module label, stdout capture, command flags and upstream gates. Keep the same isolated interpreter and application package. No separate run.

The adapter delegates to the original retention audit after worker shutdown, then exports only objects in its shared public content inventory while that pool is still available. No private directories, key stores, journals, SQLite databases or raw operator state are exported. Copies of the signing pairs, ordered page indexes and every manifest are SHA-256 checked. The manifest binds the exact public retention record, genesis, ordered object lengths and hashes, total bytes and each numbered segment. The default segment target of 64 MiB is a transport size. The stream can contain any number of segments and cross object boundaries. The stage's own measured reservation governs the aggregate.

Allow an additional copy of the logical shared pool for the exported data, plus inventory and filesystem overhead. Allow scratch for the restored pool and rebuilt index on replay, accounting for other concurrently retained archives. Preserve `native/proof-subsets/` **outside any single-seal filter**. Keep this evidence separate from signer material. Retain the manifest SHA-256 alongside the controller’s stage and artifact digests. Transport all segments and the rest of the selected native archive. Compare the downloaded digest with the independent original before replay.

## Independent verification

Use a clean installed wheel on the verified checkout and the pinned provider. Run from the repository root in addition to the original stage verifier. The native directory must contain genesis, report, public retention, seals and proof-subsets. Use a fresh scratch directory for TMPDIR.

```bash
"$py" -IB scripts/scale_test/subset_replay.py "$native" "$manifest_sha256"
```

Require success, complete true and the registered terminal checkpoint. This restores the exact content, reconstructs page order, remeasures every inventory and height and verifies every subset from the certified parent against the same checkpoint using native signature checks. For an equivalent export in the native public-pool layout, `subset_replay.verify_pool(native, pool)` performs the subset and inventory checks directly on the authenticated pool. This supplements the exact build, approved plan, raw signed duties, lifecycle, economic reconciliation and resource checks.

An interrupted history is never eligible. Preserve its partial files. When a complete retention inventory of the interrupted prefix exists and its original record is marked incomplete, add `--interrupted-prefix` for a diagnostic readback against the runtime samples. The ordinary verifier rejects such input. There is no resume, stitching or conversion to a pass.

Run `python -B -m unittest tests.test_subset_evidence tests.test_public_retention_profile tests.test_shared_test_proof_layout` to check the storage adapter. Readback on signed native histories is separate.

## Reproduce the transport controls

These are optional read-only checks of the adapter. The control script is separate from the dispatched workflow. Use the same isolated Python, wheel, and provider as the [host plan](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7658119960). Each invocation uses an empty temporary directory. It discards its copy of the public pool before restoration, checks the original certified checkpoints, then changes one byte of a disposable segment and requires rejection.

For the completed-history path, use the [signed historical smoke archive](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48978220649/artifacts/16618525921) directly. The script checks the original ZIP hash before reading. This test derives a new, disposable pool using only the 47 existing selected seals. No other subset from that old run can be inferred. The original archive and its measurements remain unchanged.

For the two interrupted nine-runtime exercises, extract each ZIP separately and supply its own native directory. The script checks the pinned manifest, requires normal verification to reject the interruption and tests resegmentation of all captured subsets at 1 MiB. No operator, key, journal or network connection is needed.

```bash
"$py" -IB scripts/scale_test/subset_controls.py receipt-smoke-48978220649.zip
"$py" -IB scripts/scale_test/subset_controls.py h33/native
"$py" -IB scripts/scale_test/subset_controls.py h30/native
```

| Input | Segments | Manifests | Different from selected | SHA-256 of stdout including LF |
|---|---:|---:|---:|---|
| h47 selected seals | 22 | 47 | 0 | `eb532ce76bc7a8a86b0fd6b602040acf3a4d1b9dbe6b2befe7c1ae0f5c1d12ff` |
| h33 interrupted | 17 | 98 | 33 | `93863d1001514c21f6e9ae764eb65aa221332daa9075ead4f96010f97112a49b` |
| h30 interrupted | 15 | 91 | 32 | `24d4fcfe2fca75d9786d0928c580ece67558eb9bdf5603347c9ebcafdda206c9` |

`qualification_credit` must be false for all three. The ladder requires the actual producer archive with every retained subset and the complete independent stage verification.
