# Portable wallet · Qualification record

17 December 2026 · Private TEST only · One managed Debian host · C$0 incremental spend

## Continuity exercise

Pinned Chromium 158.0.8127.0, fresh isolated browser contexts, 390 and 1,120 CSS pixel viewports. Three guest accounts each received 100 TEST. All three turn requests preceded the first submission and arrived within 9.888 ms. A fourth grant was refused without another block. A wallet with 100 TEST permitted 91 plus the fee of 9 and refused 92. The 11-block lab used the earlier assembly in src/previous and a separately pinned trust.json. Its room-bound application digest is e15d4ec6c50d611997a99832cfaa7aa5ecc8ca67af3632f7fe07b1b15e698be5.

| Blocks | Certified result |
| --- | --- |
| 1–4 | Activation and three TEST grants |
| 5–8 | Four transfers with rotating proposer absences |
| 9 | Two voters could not advance block 8. Intake closed, pending ID remained visible and the current balance disappeared. The same ID settled once after recovery. |
| 10 | Seat E replaced D. The primary UI and direct gateway were stopped. With the relay stopped too, the alternate UI verified block 7 using Helia alone in 16.279 seconds. |
| 11 | After encrypted restoration across origins, the same wallet paid 11 TEST plus 9 via the surviving relay. Its historical balance became 64. |

All nine repeated submissions returned the known request ID. The first three wallets ended with historical balances of 69, 67 and 64. Bob received 46 TEST and ended at 146. Fees totalled 96 and the ledger conserved 10,000 TEST. The independent signer-disabled native verifier reconciled the graph, transaction IDs, authority changes, checkpoints and balances. A cold Helia replay rejected an incorrect transaction, tip and chain. After stopping the signers, fresh browser sessions verified receipts at 2, 7 and 11. Timings were 12.757, 15.836 and 20.784 seconds. See observations.json, cold.json and trial-ledger.json under evidence.

The observer received 11 announcements and read 18 objects directly and 28 through a relay. The transport reported 12 dial errors and 10 failed reads during route changes. These are single-host observations. The shared admission service, internal transport, loopback trust and host remained required for new payments.

## Review boundaries and failed attempts

The first assembly failed to open the explorer due to an offline/live JavaScript name collision. Strict scoping fixed it. An early trial selected a hidden receipt anchor instead of the invitation. The test now selects the exact invitation route. One partial participant trial issued a grant before the next wallet released its turn without a recorded submission. That run was stopped. The precise reason was not recorded. The subsequent participant protocol waits for the latest certified height before taking a turn and checks pending state before using the existing Resume or Refresh button. No automatic replacement payment is generated.

The standalone browser checks disabled networking, replayed the archive in English and French and refused a changed ML-DSA-65 prevote signature. The checker refused a one-byte file modification. QR decoding used jsQR against canvas pixels, without a phone camera. The browser tests used headless Chromium. No Safari, Firefox, Edge, physical mobile or independent-machine result is claimed. The Debian environment lacked a Firefox binary and could not start a display for WebKitGTK. No browser certificate bypass was used. The disposable room certificate was trusted only in the laboratory home.

## Repeated introduction exercises

The final template built twice to SHA-256 3cca02a026256623e0f83dd753cf2e00d8e8dfe22fe4b803d096c83a082a5716 before inserting a lab pin and public descriptor. The deployment files are different for every disposable room. The published engineering branch contains source only.

An early browser renderer crashed at join during overlapping tests. A later run reached the second wallet but an OpenSSL subprocess timed out in the temporary seat fixture. Two introduced wallets then each received 100 TEST on an isolated history. Their transfer was refused by the fixture's scripted sequence, which requires three grants before the first transfer. That history was abandoned. The revised sequence starts with a grant to the introducer. In the next run three grants were certified before a renderer crashed during payment. A turn was released without a recorded submission. The underlying reason for the crashes remains unresolved. These are real reliability limits. Do not infer continuous availability from any single successful run.

The application mirrors were two local Helia stores. A process reconstructed the second copy from the first after reopening it. The browser downloaded the reassembled file through local HTTPS. No claim of cross-machine Bitswap retrieval, public peer discovery or organizational independence is made.

## Six-block exchange in the distributed review file

The enclosed wallet is the replica from the six-block run in evidence/peer.json.xz. It is 33,166,039 bytes. Both Helia stores independently reopened their 128 raw blocks and reconstructed the bytes with index CID bafkreibo5jmyzekxfrd6n6zjkozz4m3m2uwonco2pc7pk2fsuuo7dhlzhm. The file uses its original eleven-block sample when opened offline. SOVEREIGN-TEST-Peer-Receipts.html instead embeds the recorded six-block exchange.

After the first wallet received 100 TEST, the original site and direct gateway stopped and the serving source was removed. A second wallet followed the first wallet's generated link. The first browser context closed. A third wallet followed the second wallet's generated link. Both received 100 TEST via the remaining relay. No manual peer selection was used. The trial ran on one machine. The shared gateway admission service and quorum stayed online.

| Height | Transfer | Fee | Final balance of sender | Final balance of recipient |
| --- | --- | --- | --- | --- |
| 5 | Second to third, 7 TEST | 9 | 84 | 107 |
| 6 | Third to second, 11 TEST | 9 | 87 | 95 |

Both senders and the first recipient displayed the expected receipt. For block 6 the returning recipient showed 95 but the receipt assertion failed. The original helper waited for any visible receipt link. A previously visible link could satisfy that condition immediately. The log did not identify what the page displayed, so the cause is uncertain. The revised helper waits for the selected ID, completion and verified status. The transaction was not resubmitted.

An independent local verification process with signing disabled replayed all six blocks twice and reconciled both transaction IDs, the profile, native proofs, genesis, receipts, final tip and all 10,000 TEST. Fees totalled 60 TEST, including 42 in grant fees. With the signer stopped, fresh offline Chromium verified all six event IDs against that report, including both payments. See peer-ledger.json, peer-trace.txt, peer-network.jsonl and peer-browser.json under evidence. No external human verification is claimed.

## Final retry

A new room with the stricter exact ID wait completed both introductions, certified all three grants and certified the first payment. The sender passed the new receipt assertion. Chromium reported a crash in the third participant's renderer before it could refresh. The trial stopped. See retry-trace.txt. Live receipt display on both sides in a clean full rerun is still open. Browser crashes and a receipt race must be investigated before public use. The two exported payment proofs remain independently replayable.
