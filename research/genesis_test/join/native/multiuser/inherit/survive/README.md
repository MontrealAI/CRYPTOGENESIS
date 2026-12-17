# JOIN-1 · Recover a TEST wallet after losing one route

**Private laboratory only. Field trial and community opening on hold.** No invitation or live chain is included. Never fund these accounts with anything of value. The lab generates a separate disposable history per trial. Keep the predecessor [19-block evidence](../evidence/registry/comparison.json) intact.

**Essai privé seulement.** Aucun accès à un réseau permanent. N’utilisez que des TEST sans valeur. Ne communiquez jamais votre sauvegarde, votre phrase secrète ou votre code. Si une opération est incertaine, vérifiez son identifiant sans la renvoyer.

## What ran

| Evidence | Result | Boundary |
| --- | --- | --- |
| [First route test](evidence/partition.json) | One seat excluded. Two Helia stores. Both payments verified. | Controller transported the validator frames. |
| [Panel test](evidence/mesh.json) | The four validator panels, sponsor and three witness panels used browser workers. A, C and D signed h3. The original route refused IPFS and WebSocket traffic. D stayed at h3. A, B and C signed h4. | Separate loopback relay and store processes on one Linux computer. Same controller. No real power interruption. |
| [96-block Chromium](evidence/chromium.json) and [WebKit](evidence/webkit.json) | Fresh, interrupted, resumed and extending native verification. The h5 settlement still matched after replacements at h43 and h79. | Native fixture producers, browser readers. No phone timing. |
| [Chromium execution](evidence/chromium-comparison.json) and [WebKit execution](evidence/webkit-comparison.json) | 52 identical comparisons on the pinned h19 archive. Same execution receipts and projected state digests or same refusals. | Separate developer kit. The conditional program in the limit field remains unsupported. |

The [wallet file map](evidence/build.json) hashes to `48c2e672e1123a2d07d1a8dc34f3332f32a63d4386f17e8c3f294974a3fd0e2c` using SHA-256 of Python json.dumps(files,sort_keys=True). In the panel test, the first transfer cost 7 + 9 TEST. An encrypted v2 file restored the same address, certified block, tip, head, 84 TEST and nonce 1. A new verifier reread the original CID with HTTP caching disabled. The new transfer cost 5 + 9, leaving 70 and nonce 2. The two proof records are in the proofs array. Two fresh, keyless contexts verified them again. Only the surviving route took the second submission. Its round message counter rose from 36 to 77 and it served 66 raw reads. The failed route remained at 26. The first and second manifest closures contained 11 and 14 references respectively. The old manifest itself is retained separately.

The browser panels use the original native web/role.html, role.js, network.js and worker. The supervisor gives them a public roster and replaces only the pinHistory I/O callback with a loopback writer that requires matching witness histories. Direct peers are off for this relay test. The operator panels issue votes and attestations over WebSocket. The supervisor is still needed to start the exercise, provision app files and index the resulting proofs. It has no authority to power off a computer. Neither the writer nor the fixture relay is a deployable public service. No persistent signer or exclusive cross-host recovery is established.

## Reproduction

Follow the [parent setup](../README.md) to restore the pinned web assets, native OpenSSL and Python environment. From this directory use Python 3.12.16, Wasmtime 51.0.0, Playwright browsers matching the evidence, Node 24.24.0 and empty work directories. The dependencies for route.mjs can live in a disposable directory. This example assumes the checkout root and Chromium executable are already selected.

```sh
export PYTHONPATH="$(git rev-parse --show-toplevel):$PWD/../../../web"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
cp route.mjs "$tmp/"
npm install --prefix "$tmp" --no-audit --no-fund --ignore-scripts --no-save helia@7.2.1 blockstore-fs@4.0.1 datastore-fs@12.0.1 multiformats@14.0.8 ws@8.23.2
export ROUTE="$tmp/route.mjs"
python check.py
python test_preflight.py
python rehearsal.py "$tmp/panels.json" --mesh
python rehearsal.py "$tmp/controller.json"
python history_fixture.py "$tmp/long" 96
python history_test.py "$tmp/long" chromium "$tmp/chromium.json"
python history_test.py "$tmp/long" webkit "$tmp/webkit.json"
JOIN_REGISTRY=1 python ../recover.py "$tmp/archive"
python compare.py "$tmp/archive/trial.json" "$tmp"
```

Keep assertions enabled. A new fixture creates unrelated signers. For an exact replay of the recorded long run, use the retained 96-block TEST archive instead of regenerating it. Its SHA-256 is `d9702688f872720c384622dfe90e693cb571f016dadf7eaf34b3cc3158587929`. The archive contains index.json and 385 CID-checked public blocks, including every prefix manifest. Extract to a new writable directory. The test adds one deliberately mismatched proof manifest there. Browser versions, timing and traffic can vary. The JSON evidence is an observation, never a substitute for the raw history or for signatures.

## Verification boundaries and failed trials

- The wallet starts from the session-pinned first checkpoint. A returning live worker authenticates the same manifest prefix with a rolling digest before advancing. Reloading a page replays from genesis and checks the saved anchor. Each step authenticates witnesses at issuance, executes the native seal, independently commits a fork, verifies the tip and state, and recomputes all settlement digests. Live signing also requires a fresh checkpoint. The new encrypted backup commits to the restored account and checkpoint and requires a separate cold read of its most recent outgoing transfer when present in the 32-entry activity window. Legacy backups have no equivalent checkpoint guarantee. The existing lookup-only rule survives a pending payment. Never infer that an older backup records every intent.
- The payment path no longer calls the old 40-block reader. Cold replay read 53,563,596 raw bytes in 290 requests. Chromium took 38.292 s and WebKit 35.871 s. The 64→96 extension took 97 requests. The largest observed triple was 805,612 bytes. Sampled Pyodide linear memory was 36,306,944 bytes every 16 heights. This is not total process memory. One manifest and each individual block are limited to 1 MiB. Ledger state, duplicate-ID tracking, the manifest and operator history still grow. Full cold replay remains linear. A transport interruption after h46 resumed in the same worker. A process loss requires replay. Wrong receipt, changed prefix and rollback were refused.
- The first history test started early at h78 and failed the second replacement assertion. The runner now waits for a complete input by refusing fewer than 96 rows. The initial build copy also looked for a nonexistent CSS override. It now keeps the verified baseline stylesheet.
- In the first panel trial, the three surviving validators certified h4 but the fixture writer treated the aggregate document as a single native message. Both publishing witnesses halted at the 2 MiB encoder limit. The test timed out and failed. The writer now compares deterministic JSON hashes outside the protocol. Native message limits are unchanged. The subsequent run used fresh disposable roles. WebKit reported failed fetches on the deliberately unavailable first route during fallback.
- In [the initial comparison](evidence/precision.json) the large rotation result changed from 288230376151711744 to 288230376151711740 during JS export. The projected state digest matched. Index 37 refers to the original 48-case run. The file retains that query and mismatch. The new differential interface carries inputs and outputs as JSON text across JS, preserving the worker’s integers. This fixes the comparison interface only.
- The browser decoder accepts the bounded straight-line shape described in the parent, extended with i64 unary counts, sign extension, arithmetic, division, remainder, bitwise operations, shifts and rotations. Division traps revert. The original 54-byte clz migration returned 60, used 3 fuel and quoted 62 TEST. The 62-byte conditional example returned 0 natively with 5 fuel and fee 70. The browser abstained. The extra cases are unsigned simulations with projected state and native fee quotes. They do not certify those transactions. Never install this partial runtime in the payment kit or convert abstention into a consensus result.

## Protected operating sequence

Use [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7752763177) for coordination and [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7753015166) for redacted measurements. No contacts, endpoint coordinates, recovery material, private links or grants of authority belong in either issue.

1. Obtain private written approval from the actual operator covering the precise disposable TEST host, affected services, separate preflight and participant intervals, C$0 capacity and power-off and recovery responsibilities. Identify all inherited dependencies. Keep the original host out of the surviving HTTPS entry, relay, proof source, index writer, grant service, three seats and both configured approvers. Confirm exclusive signer custody. Keep custody journals private.
2. Independently verify app and operator bytes, public roster, genesis, chain, policy, head and validity period. Deploy only the allowlisted participant files and proof reader at their approved locations. Never serve this source tree or the laboratory role pages to participants. A mutable origin remains a trust dependency. Use a separately authorized writer and prove both copies by reading every raw block back. No field writer has been accepted.
3. Use `python preflight.py /private/path/plan.json` only for an approved HTTPS entry. The local input layout is demonstrated in test_preflight.py. Use authenticated pins, origin dependency IDs, trusted absolute times in milliseconds and the digest of the actual session. All indirect dependencies must be included. It checks 24 file responses each for the participant and proof paths, matching session and chain pins, declared placement and remaining time. It cannot authenticate a booking or prove actual independence. Run a separate hosted payment and recovery preflight. Complete the entire checklist before giving out a fresh, full-length invitation.
4. Mac — Create wallet, Get TEST, Send, Verify. Retain the receipt link and a new private encrypted backup after finality. Record the chain, transaction, balance, nonce and checkpoint. Confirm the file is accessible privately on the phone. Check both storage copies. Wait for the operator’s explicit authorization before power-off.
5. Witness the actual outage, including relay and proof routes. Keep it in effect. On cellular with Wi-Fi off, use the same entry in fresh iPhone Safari. Restore and compare all recorded fields. Read the original CID from the surviving IPFS provider. Send one new payment and verify both receipts in fresh readers. Measure elapsed time and bytes including app downloads separately from proof payloads. Retain finality and isolation evidence. Disagreement, duplicate custody, stale authority or lost quorum means stop. Never reset or blindly retry.
6. Keep permanent admission closed. Full-shutdown recovery with fencing, independent operator continuity, long-term capacity at C$0, stable receipt routing and broader execution qualification require separate evidence.
