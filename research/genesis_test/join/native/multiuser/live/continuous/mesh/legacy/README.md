# GENESIS LEGACY ∞ · Claim once. Verify anywhere.

**Private rehearsal • Valueless TEST • Essai privé sans valeur monétaire**

One synthetic historical participant, one new native account and one certified transfer after the recognition listener stops. The guide runs locally in English and French. A separate wallet process recovers the account. All roles share a Linux host and one administrator. The browser controls the exercise. Keys and the encrypted backup stay in the temporary local harness.

## Start here · Démarrage

Use a disposable Linux checkout with the [pinned NODE dependencies](../README.md#reproduce-from-the-pr-source), Node 24.24.0, Python 3.12.16, OpenSSL 3.5.10, libsodium, cryptography 50.0.0, Wasmtime 51.0.0, aiohttp 3.14.5 and Python Playwright 1.62.0. Browser binaries and the old website bundle are unnecessary for the automated replay. From this folder, prepare the parent mesh once. Its preparation script verifies the pinned upstream sources. An offline source directory can be supplied as its argument.

~~~sh
(cd .. && npm ci --ignore-scripts --no-audit --no-fund && node prepare.mjs)
. ./env.sh
python trial.py --web
~~~

Open the local link printed in the terminal. Choose **Claim 100 TEST**. After the portal closes, choose **Restore my wallet**. Compare the original 100 TEST to the later 107 TEST. Select **Send 5 TEST** within 60 seconds of the fresh witness response. The fee is 9 TEST. Expand both receipt IDs. Ctrl+C closes the guide and removes the temporary rehearsal directory. If interrupted or expired, start a separate rehearsal. There is no persistent wallet service. Never supply personal information, a real key or an existing account.

**En français** · Exécutez `python trial.py --web --fr` et ouvrez le lien local. Cliquez sur **Réclamer 100 TEST** puis sur **Restaurer mon portefeuille** après la fermeture du portail. Vérifiez le reçu de 100 TEST et le solde de 107 TEST. Dans les 60 secondes suivant la réponse des témoins, choisissez **Envoyer 5 TEST**. Après les frais de 9 TEST, le solde est de 93 TEST. Les deux reçus restent consultables jusqu’à la fermeture par Ctrl+C. Tout se déroule sur un seul ordinateur. N’utilisez aucune donnée personnelle.

## Replay before signing anything

The saved [result](evidence/result.json), [public graph](evidence/history.json.xz) and [witness response](evidence/head.json) refer to one disposable history. Verify this checkout and the root recorded independently in #188 first. Run the following commands from this directory. The audit disables signing, reconstructs the content-addressed store, replays each certified transition, checks the NODE observer, authenticates the recorded head **at issuance**, and verifies the two settlements and fee totals. Offline evidence can only prove past state.

~~~sh
. ./env.sh
sha256sum -c evidence/SHA256SUMS
python audit.py
python -m unittest -v test_archive
~~~

To run a new isolated exercise, use the following commands. Each starts a distinct disposable TEST fixture. No history is extended across runs. In each run all four blocks share the same Genesis. The existing 13- and 96-block NODE histories remain untouched.

~~~sh
python trial.py --evidence "$(mktemp -d)/run"
python test_guide.py
~~~

The optional --interactive terminal mode asks before each action. The HTTP test switches languages, follows the real guide and checks repeated and foreign-origin actions. Visual layout and physical browsers remain unqualified.

## What the test proves

| Stage | Required observation |
|---|---|
| Recognize | The fixture pins one random synthetic slot and historical verification key before wallet selection. Its holder signs the complete chain-bound registration. The new native wallet separately proves possession with both signature families. No historical identifier is sent to the ledger. |
| Claim | A slot maps to one deterministic account on this chain. SQLite serializes simultaneous submissions and commits the signed envelope before returning it. Two identical requests, a post-commit retry and a reopened database yield the same envelope. Another wallet is refused. Native replay and a fresh signed attempt to create that account again both fail. |
| Disconnect | Certify the sponsored registration in block 2. Shut down the HTTP recognition listener, confirm connection refused and discard the reservation database. The guide and native quorum remain online. Credit 7 TEST in block 3 to distinguish historical and current balances. |
| Restore | A new process validates an Argon2id / XChaCha20-Poly1305 backup saved before submission. It validates the private and public keys, checks pinned history and finds the unique sponsored account in replay. It receives no original receipt ID. |
| Verify | Two empty stores use the unchanged #200 mesh. A signed route fixture supplies a stopped peer and one surviving path. GossipSub hints never authorize state. Direct and Circuit Relay v2 retrieval each require 11 actual reads, zero cache hits and zero HTTPS successes. Both stores must agree. |
| Continue | A random challenge binds two fixture witnesses to the recovered head within 60 seconds. The native checkpoint must also be current. Recheck before signing. The restored wallet pays Bob on the original chain. A new relay-only reader replays block 4, the old receipt and the new payment. Final nonce 1, balance 93, fees across all four blocks 41, total 10,000 TEST. |

## Evidence limits and field acceptance

The historical roster, assigned slot, time, route authority, backup handoff, four validator objects and witness roles are controlled by one test harness. The unique account enforces one registration per assigned slot. It cannot detect a dishonest authority issuing two different slots to one person. There is no production eligibility oracle, multi-user allocation system or external identity service. The challenge proves agreement of the fixture witnesses at that instant. It cannot prove the absence of a withheld newer head elsewhere. The protected native rules are unchanged.

The guide is an ephemeral local controller, separate from the stopped recognition API. The simulated handoff passes a fresh random secret through a private process pipe. The returning client runs on the same filesystem. The NODE reader is restricted to loopback by design. Signed local descriptors are generated by the harness. Public bootstrap distribution, independent witness operation, physical host loss, device-to-device backup transport and browser custody are untested. A first three-seat smoke run stalled at height 4 with a fixed absent seat. No permanent three-seat liveness claim follows from the passing all-seat run.

For the field decision use [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7777103499). Commission separate private C$0 infrastructure with an authenticated discovery path, independent retained native proofs, surviving ingress and validator journals. Use a separately reviewed network transport. Leave the loopback restrictions intact. On device A claim once, capture the certified receipt and stop recognition. Prove loss before opening device B on another network. Recover with participant-controlled material only. Require automatic discovery, both proof paths, fresh certified account state and a new finalized payment on the same pinned prefix. Reject stale state, alternate wallets and duplicate claims. Record actual devices, independent administration, timestamps, public proof IDs and redacted path observations in #188. Repeat original-host power loss separately. No public operation or financial authority follows.

[Earlier development run](evidence/preliminary/result.json) has an independent synthetic history, a supplied receipt locator and no exported challenge. Its public graph is preserved separately for comparison. Only the main evidence directory supports the complete offline audit.
