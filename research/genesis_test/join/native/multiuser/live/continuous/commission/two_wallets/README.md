# Two wallets after application and gateway shutdown

Private TEST only. One machine, four fresh validator seats, three approvals per observed browser transaction. Two loopback gateways share a process, SQLite index and admission service. Two application origins use immutable in-memory copies of the same ten files. Their hashes are checked by the experiment. This supplies local first-use trust. It cannot establish independent distribution authority. No operational journal, wallet, endpoint or chain is an input.

## Reproduce

Use a full checkout of this branch. Start here with REPO set to its absolute root, an isolated Python 3.12 environment, Node 24.24.0, OpenSSL 3.5.10, Playwright 1.62.0, aiohttp 3.14.5, cryptography 50.0.0 and wasmtime 51.0.0. Set CHROMIUM to an approved executable. The recorded Debian 13 amd64 run used 158.0.8127.0. Use prefilled npm caches for both lockfiles. The local browser trusts the generated disposable TLS public key. Use a disposable private environment where ports 8873, 8875, 8891 and 8892 on IPv4 loopback are free.

~~~bash
set -eu
umask 077
node check-window.mjs
D=$(mktemp -d)
python -I -B stage.py "$REPO" "$D/rehearsal"
cd "$D/rehearsal"
source env.sh
npm ci --ignore-scripts --offline --no-fund --no-audit
cd live
python - < "$REPO/research/genesis_test/join/native/multiuser/live/continuous/commission/two_wallets/check-pages.py"
npm ci --ignore-scripts --offline --no-fund --no-audit
bash prep.sh
python -u run.py > live.log 2>&1
python segments.py
python replay.py
python cold.py
~~~

Stage checks all 116 inputs before writing a fresh directory. The reader subset comes from the same tree as the TEST kit. The support folder includes the lab's observer adapters, NODE access helper and Python environment setup from the 34-block qualification. The root retention lock and operator module are required for Helia. Never deploy the test harness. Use a new directory after each run.

## Expected observations

- One disposable history. Heights 1–30 use native signed transfers. An original Chromium context loads the verifier, the application listener closes and its source map is cleared. A funds the first wallet at 31 and shuts down after certification at 32, before returning the response. Require actual refusal of connections to both original listeners.
- A new French-locale browser context starts with empty storage on the other origin. It discovers B, checks the block-32 transaction, receives 100 TEST at 33 and transfers 3 plus fee 9 at 34. The original account still has its pending ID.
- The first wallet verifies height 32 before a deliberate read interruption. It resumes through 34 and clears pending only after matching its own verified transaction. Transfers at 35 and 36 leave it with 60 TEST. Both contexts check the same final tip. Require 36 unique IDs, one inclusion of the interrupted payment, no pending admission and 10,000 TEST conserved. Recheck block 32 and reject a changed receipt.
- Cold delivery uses Helia, a separate browser and B alone. The browser verifies freshness from block 30, so use a fresh trial within the witness window. The Python replay checks historical evidence independently of current freshness. For the packaged replay, run only segments.py and replay.py on fresh copies of the supplied history.json and result.json in the staged live folder.

## Limits

The feed advertises up to eight recent CIDs. Treat them as hints. The browser checks each object against its CID and the native chain. Missing or older pending evidence keeps payment blocked. The in-memory cache supports interrupted reads within one page. It cannot replace persistent recovery or indexed catch-up for longer gaps. Application copies, validators and admission share a host. The simulation of the second read interruption is explicit. The listener closures and browser transactions are real. The flow is driven by Playwright. No public origin, independent witness, unattended installation or actual phone has been qualified here.

The existing installation and controlled outage approvals remain with [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184). See [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) for measurements.

**Essai privé uniquement.** Deux portefeuilles ont utilisé la même chaîne TEST locale après la fermeture du site initial et de la passerelle A. Les validateurs et les deux passerelles partageaient une machine. Aucun accès public ni changement de la chaîne installée.

## Preserved-chain rehearsal

Run `python -I -B bundle.py /new/path/TEST-UNSIGNED.zip` here and follow [START-HERE](START-HERE.md) in the extracted source kit. The source-only ZIP always uses the reviewed lockfiles. No signing state is an input. Deployment remains subject to the separate [custodian procedure](../bridge/CUTOVER.md).

A four-seat fixture closes its ledger handles at eight with intake absent, replays both archives from their certified floor, compares the entire native state and an early receipt, and reopens the same files under a local writer lock. The fixture has no open Jobs. This is an in-process restart with a retained floor, not a reboot, binary migration, distributed lease or proof of recovery from host loss. The three-seat packaged path runs separately in the isolated workflow.

One SQLite pending ID fences both listeners until both proof stores and the published index agree. Recovery here covers a lost ACK after publication. An ambiguous earlier interruption stays closed pending operator reconciliation. No inbox or signer state is recreated. Each grant is 100 TEST, at most two, sponsor floor 1,000 after cost of 114. Transfers remain independent. Cursors return at most eight references. Each proof is at most 1 MiB. The wallet fetches missing pages and retains its pending match across page boundaries. The directory is local, fixed for this session. The history and browser verifier still grow with chain length. Capacity checks include separate 128 MiB proof database quotas and a 128 MiB free-space threshold. This is no guarantee of total disk or wire costs.
