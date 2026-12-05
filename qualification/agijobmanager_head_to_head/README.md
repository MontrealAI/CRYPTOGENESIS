# AGIJobManager v1.20.2 head-to-head qualification

**Verdict for unchanged portability in this fixture: Geth Prague succeeded and the SOVEREIGN Ω V5 constructor refused. The complete matched economic and security comparison remains open.**

The [prospectively committed workload](https://github.com/MontrealAI/CRYPTOGENESIS/commit/71e831d08a4970f67d57a14afee6ff91f7624ba2) binds the immutable [AGIJobManager v1.20.2 release](https://github.com/MontrealAI/AGIJobManager/releases/tag/v1.20.2), compilation settings, roles, balances, deadlines, operations and acceptance gates. The compiler rebuilt the unchanged Manager template with Solidity 0.8.37, Shanghai output, via IR, 40 optimizer runs and the release's explicit Yul sequence. The [build receipt](evidence/build.json) includes all library links and the token immutables. Geth matched all 24,477 runtime bytes against this template after applying the actual links and token address.

| Gate | SOVEREIGN Ω V5 | Geth v1.17.11, local Prague |
| --- | --- | --- |
| Unmodified Manager construction | Dual-PQ-signed refusal at certified height 15. `InvalidParameters()`, 503,874 execution gas and 531,635 TEST fee. No persistent application effects. | Deployed with 6,002,118 gas. |
| Fund, assign, submit, review, accept and settle | Blocked by the application constructor. | 100,000,001 mock micro-units settled after three votes and explicit employer acceptance. Four adverse transactions refused. |
| Cancellation | Blocked by the application constructor. | One mock micro-unit returned and the canceled Job deleted per the release. |
| Fresh restoration | Keyless verification from genesis rebuilt all 15 certificates and the refusal. | Empty database imported 46 signed blocks and reproduced every receipt, terminal state and ownership readback. |

The Manager admitted the isolated Geth development chain ID 1337. The native chain retained its independent numeric identity `1235972242977711357`. A valid six-decimal mock token and all required libraries deployed first. The native Manager's certified receipt returns the release's `InvalidParameters()` selector. The refusal changed no application accounts or logs. The original contract admits only 1, 11155111, 1337 and 31337, with additional token restrictions on mainnet and Sepolia. The native lane used the exact V5 source checked in as [PR #67](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67). Administration was shared for the lab roles on both chains. Geth ran without a production consensus or independent peer service. Native replay independently checked signatures and state in a keyless process, with the retained terminal pin as the trust anchor.

### Retained adverse attempts

- At the default Geth development fork configuration, which enables Bogotá, the unchanged Manager at the same eight-million transaction gas reservation failed with `contract creation code storage out of gas`. The receipt consumed all 8,000,000 gas. The separate Prague run used a new genesis and matched the native execution fork. No result from the default-fork history is incorporated into the Prague success. [Receipt](evidence/geth-bogota-refusal-receipt.json) · [Trace](evidence/geth-bogota-refusal-trace.json)
- The first native runner attempt exceeded the V5 creation reservation with a 9,000,000-gas proposal. It stopped before an application transaction. The second runner incorrectly treated a committed mock deployment as a failure because it expected the worker outcome string at the top receipt level. Fresh execution with the eight-million allowed reservation and the correct receipt field produced the certified candidate above.
- The first Prague runner lacked a bounded retry for Geth's transient transaction indexing response. It stopped after the first dev funding transaction. A fresh run polled through that response and retained every tested refusal. The initial export invocation with the `--dev` flag was refused by Geth. Exporting the existing database with its pinned genesis and without the dev flag recovered the same public signed chain, without rerunning or replacing the settled workload.

### Economic readback

Geth returned all posted bonds. The three reviewers received 2,666,666 mock micro-units each, the agent received 52,000,003, and the two designated fee recipients received 30,000,000 and 10,000,000. The employer retained the completion NFT. Terminal escrow, agent bonds, validator bonds, dispute bonds and reserved claims were all zero. The two Jobs conserved the exact mock supply. The original one-day challenge and seven-day review values remained intact. This test covers the explicit employer acceptance path and the premature automatic finalization refusal. It grants no credit for a completed physical waiting period. The existing real-clock campaign was outside the test.

### Cost and reproducibility

The [machine-readable comparison](evidence/comparison.json) records observed gas, fees, certificate bytes, sealed-chain bytes, execution and replay time, and the open gates. TEST and developer wei are separate valueless denominations. The native and Ethereum recovery times represent different histories and operating assumptions. They cannot establish a security-equivalent operating-cost winner. Infrastructure, peer service, human operation and external verification are unpriced.

From the repository root, the following checks verify the retained archives against the fixed byte digests.

```sh
suite="$PWD/qualification/agijobmanager_head_to_head"
(cd "$suite/evidence" && sha256sum -c SHA256SUMS)
```

For the native replay, use a fresh checkout at `598302b4f7b965f8a4efb46e7ffeb2928da7e932`, Python 3.12+, OpenSSL 3.5+, the repository's pinned Prague, Wasm and witness requirement files, and `eth-abi==5.2.0`. Use a new temporary directory and provide the retained checkpoint through a separate trusted channel for independent adjudication. The repository supplies the published checkpoint as a reproducibility reference.

```sh
native_read=$(mktemp -d)
tar -C "$native_read" -xzf "$suite/evidence/native-public-history.tar.gz"
tx=$(jq -r '.transactions[-1].transaction' "$suite/evidence/native-unchanged-execution.json")
PYTHONPATH=. python "$suite/native_unchanged.py" restore "$native_read" "$native_read/head.json" "$tx"
```

To rebuild the exact unchanged artifacts, clone the pinned release, obtain the hashed Linux compiler from the official Solidity binaries and install the locked OpenZeppelin 4.9.6 and ethers 6.17.0 packages. Create a fresh lab directory with `bin/geth` pinned to the hash in [freeze.json](freeze.json) and `deps/node_modules` for those npm packages. Run the build script with `--app`, `--compiler`, `--modules "$lab/deps/node_modules"` and `--output "$lab/build"`. To reproduce on a new Geth chain, run `bash "$suite/geth_lab.sh" "$lab"`. To independently reimport the retained result instead, copy `geth-prague-genesis.json`, `geth-prague-blocks.rlp` and `geth-prague-execution.json` from the evidence directory into the lab as `geth-genesis.json`, `geth-blocks.rlp` and `geth-results.json`, then run `bash "$suite/geth_lab.sh" "$lab" restore`. The restore command refuses an existing result database.

The next executable native gate requires explicit approval of the exact isolated sovereign chain and mock-token allowlist change. A second prospective run must verify that the adapted difference is confined to the constructor policy and preserve the unchanged-portability failure. A security-equivalent economic comparison additionally requires independently administered peers on both sides, measured full service costs, and the same funded and settled Jobs on both networks.

## Français

Avec le contrat v1.20.2 d'origine, Geth Prague a exécuté le paiement et remboursé une micro-unité. Le constructeur a refusé sur la chaîne native V5, car son identifiant indépendant ne figure pas dans la liste du contrat. La restauration a reproduit 46 reçus sur Geth et vérifié 15 certificats natifs. L'échec de déploiement du profil Geth par défaut est également conservé. Les deux essais étaient sans valeur et sous administration commune. Le verdict global, le coût complet et l'adaptation native nécessitent leurs propres preuves.

### Verify the economic history step by step

A second verifier reads the restored Geth chain at every block. It checks signed callers and exact ABI inputs for all 28 post-deployment transactions, including the four refusal controls. It confirms the expected token movements, each role balance, supply and all five liability balances after each action. It checks the assignment, review and challenge settings and the employer's completion NFT. Across all 46 blocks it reconciles the nine affected wei balances, including 1,448,791,148,950,425 wei of base-fee burns and 447,327,543,385,544 wei of proposer tips. These are valueless fixture amounts. See the [receipt](evidence/geth-prague-economic-history.json) and [refusal controls](evidence/geth-prague-economic-controls.json).

To reproduce this stronger readback as part of restoration, pass the independently retained terminal block hash as the third argument to `geth_lab.sh`.

```sh
bash "$suite/geth_lab.sh" "$lab" restore "$trusted_terminal_block_hash"
```

The checker refuses a substituted terminal block or swapped reviewer addresses. It uses the frozen workload and the exact installed Geth archive. This experiment keeps the chain ID and single-host scope of the original fixture.

**Français.** Le vérificateur rapproche chaque appel, transfert, solde, caution et frais à partir des blocs réimportés. Il refuse une tête substituée ou des évaluateurs permutés. Les frais en wei du réseau d'essai n'ont aucune valeur commerciale.
