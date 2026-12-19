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
npm ci --offline --no-fund --no-audit
bash prep.sh
python -u run.py > live.log 2>&1
python segments.py
python replay.py
python cold.py
~~~

Stage checks all 114 inputs before writing a fresh directory. The reader subset comes from the same tree as the TEST kit. The support folder includes the lab's observer adapters, NODE access helper and Python environment setup from the 34-block qualification. The root retention lock and operator module are required for Helia. Never deploy the test harness. Its --wait option pauses before browser initialization during development. Use a new directory after each run.

## Expected observations

- One disposable history. Heights 1–30 use native signed transfers. An original Chromium context loads the verifier, the application listener closes and its source map is cleared. A funds the first wallet at 31 and shuts down after certification at 32, before returning the response. Require actual refusal of connections to both original listeners.
- A new French-locale browser context starts with empty storage on the other origin. It discovers B, checks the block-32 transaction, receives 100 TEST at 33 and transfers 3 plus fee 9 at 34. The original account still has its pending ID.
- The first wallet verifies height 32 before a deliberate read interruption. It resumes through 34 and clears pending only after matching its own verified transaction. Transfers at 35 and 36 leave it with 60 TEST. Both contexts check the same final tip. Require 36 unique IDs, one inclusion of the interrupted payment, no pending admission and 10,000 TEST conserved. Recheck block 32 and reject a changed receipt.
- Cold delivery uses Helia, a separate browser and B alone. The browser verifies freshness from block 30, so use a fresh trial within the witness window. The Python replay checks historical evidence independently of current freshness. For the packaged replay, run only segments.py and replay.py on fresh copies of the supplied history.json and result.json in the staged live folder.

## Limits

The feed advertises up to eight recent CIDs. Treat them as hints. The browser checks each object against its CID and the native chain. Missing or older pending evidence keeps payment blocked. The in-memory cache supports interrupted reads within one page. It cannot replace persistent recovery or indexed catch-up for longer gaps. Application copies, validators and admission share a host. The simulation of the second read interruption is explicit. The listener closures and browser transactions are real. The flow is driven by Playwright. No public origin, independent witness, unattended installation or actual phone has been qualified here.

The existing installation and controlled outage approvals remain with [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184). See [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) for measurements.

**Essai privé uniquement.** Deux portefeuilles ont utilisé la même chaîne TEST locale après la fermeture du site initial et de la passerelle A. Les validateurs et les deux passerelles partageaient une machine. Aucun accès public ni changement de la chaîne installée.
