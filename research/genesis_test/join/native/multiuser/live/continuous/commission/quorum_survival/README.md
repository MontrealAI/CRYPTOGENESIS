# TEST • fresh payments after a publisher, a gateway and a voter exit

**Private loopback lab only.** This is a regression test for the first independent-machine trial. It cannot establish physical independence, authorize an outage or upgrade an existing network.

**Essai privé sur une seule machine.** Le navigateur ouvre une copie après la fermeture de l’éditeur initial. Les trois validateurs restants doivent certifier deux nouveaux paiements. Aucun droit d’interrompre un service, de diffuser des clés ou de modifier le réseau existant.

## Procedure

Use an isolated Linux account and a disposable checkout. Start in this directory with a dedicated Python 3.12 environment, OpenSSL 3.5, Node.js 24, Chromium, Playwright, aiohttp and cryptography. The tested versions were OpenSSL 3.5.10, Node 24.24.0, Chromium 158.0.8127.0, Playwright 1.62.0, aiohttp 3.14.5, cryptography 50.0.0 and wasmtime 51.0.0. Allow loopback ports 8873, 8875, 8891 and 8892. Set CHROMIUM to the trusted local executable. Install npm dependencies from an available cache or permitted registry. No cloud service is needed.

~~~bash
set -euo pipefail
source ./env.sh
npm ci --no-audit --no-fund
bash prepare.sh
python browser_check.py
out=$(mktemp -d)
python -u run.py --disposable-test "$out/proofs" | tee "$out/run.log"
python replay.py "$out/proofs"
python -u missed_turn.py --disposable-test "$out/missed"
~~~

The launcher creates a new output directory only. No existing chain, key, journal or endpoint can be supplied. Scratch validator journals and TLS keys are disposable. Do not put output in a live store. Inspect the traces before distribution. A nonzero exit, incomplete proof set or absent final PASS is a failure. Each run has a new chain ID. Never combine evidence from different runs.

## Required observations

1. Four native TEST seats certify thirty transfers. The fourth seat is a separate process and keeps its signing material. The harness loads the existing JOIN port, access middleware and native ledger. No change to consensus, guest policy, or privileged roles.
2. Two disposable processes serve the same ten assets. The harness compares a manifest of SHA-256 digests before startup. It stops the original process, deletes its staged directory and opens a clean Chromium context on the second origin. The second publisher also exits once the client has loaded. The harness supplies the trust root. This is a test client, not the complete bilingual release.
3. Chromium verifies the prefix, generates its account keys and authorizes registration. A grants 100 TEST at 31. The wallet pays 7 plus 9 at 32. The test closes A's listener after certification and before responding. A failed HTTPS request must leave the wallet's expected ID intact. The single-use admission turn protects against transport retries.
4. Close A's database, terminate the fourth validator child, then read the identical payment from B's own database. Verify its settlement in the browser. The payment must appear exactly once. After this outage sign two fresh transfers of 5 and 1 plus 9 each through B. Verify balances 84, 70 and 60 and the original receipt after further progress. Reject an altered receipt.
5. Replay the native seals and checkpoint chain, all 34 transaction IDs and the 10,000 TEST total. Confirm the last two blocks have no fourth-seat prevotes, precommits or application votes. The script ends at 34 by design. It tests two scheduled surviving proposers, not an absent leader's subsequent turn or indefinite operation.

The fast browser check exercises the packaged Python/JavaScript JSON boundary before prefill. The separate five-block missed-turn test stops seat D after block three, waits for the actual governed timeout, checks three signed timeout votes and the next proposer in round one, and verifies continued settlement at five. It uses native fixture transfers, a different chain and no browser. Neither test uses the standing guest. Do not merge their histories.

With [#219](https://github.com/MontrealAI/CRYPTOGENESIS/pull/219) present alongside this directory, optionally run `python archive_check.py "$out/proofs"` to test a cold archive lookup after two more blocks. The test uses its own generated pins. It cannot authorize a live balance.

## Field boundary

The gateways have distinct SQLite indexes but one event loop, admission lock, signing simulation and synchronous publication path. Browser traffic uses a pretrusted lab TLS identity and a short-lived signed directory. The browser uses native rules through Pyodide. It expects one outstanding payment on a quiet chain. Reload recovery, unrelated concurrent transfers, directory renewal, public trust bootstrap, independently hosted routing, quorum placement and actual host loss require separate proof.

Use [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7814181586) for redacted assignments and [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) for evidence. A field trial requires a designated disposable publisher, accepted independent machines and operators, a separate participant network, authenticated software and chain pins, C$0 limits, an approved outage and a witnessed restore window. Confirm an authorized quorum can survive before any interruption. Never target the existing Ubuntu guest, Pages, protected Mac or signing journals. Public read access and TEST writes require separate decisions.

After approved publisher loss, record a fresh participant opening the surviving authenticated app without cache or coaching. Separately, for an approved full host loss, retain the last verified checkpoint and pending IDs, witness the host going offline and remaining offline, then choose a fresh payment challenge. Verify a newly signed transaction in a later certified descendant, surviving voter identities, unique settlement, fees, balances and an independently retrieved older receipt. Capture the independent witness record. A history alone cannot prove when a physical machine stopped. If quorum or authority is missing, preserve read-only access and stop the write trial.
