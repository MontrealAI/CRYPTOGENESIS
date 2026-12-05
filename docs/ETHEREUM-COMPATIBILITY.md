# SOVEREIGN Ω · Ethereum compatibility 0.2

This candidate exposes a loopback, read-only adapter backed by a separately pinned native checkpoint. Verify the chain, block and state commitments from an authorized channel. The native history retains its original runtime specification, authorization, and fees. [Ethereum execution API](https://github.com/ethereum/execution-apis) · [EIP-1898 block selectors](https://eips.ethereum.org/EIPS/eip-1898)

On December 4, 2026 Ethereum mainnet runs Fusaka, whose execution-layer fork is Osaka, with subsequent blob-parameter changes. Glamsterdam remains in testnet qualification and has no announced mainnet activation date. [Fusaka deployment](https://ethereum.org/roadmap/fusaka/) · [Fusaka specification](https://eips.ethereum.org/EIPS/eip-7607) · [Glamsterdam status](https://ethereum.org/roadmap/glamsterdam/)

| Interface | Classification | Evidence and boundary |
| --- | --- | --- |
| Prague bare message semantics | **EXACT** within the tested subset | The native adapter matched 56 cases against an independent Prague engine. Geth verified 45 selected upstream state roots in a separate comparison. Native outer fees and authorization use their own rules. |
| Current production Fusaka execution | **UNSUPPORTED** in the admitted native profile | Upgrade admission and full applicable conformance have separate requirements. |
| Identity, code, storage, balances and native nonces | **ADAPTED** | Bounded JSON-RPC state reads at one native block. Exact height and projected-hash selectors describe the same state. Native account nonces cover native operations. |
| Read-only JSON-RPC batches | **ADAPTED** | A batch accepts up to 16 identified requests and reserves at most two isolated EVM reads. Each request uses the same certified checkpoint and retains its ID and result or error. The aggregate wire budget applies. |
| `eth_call` | **ADAPTED** | Bounded static zero-value reads with an enrolled native actor. The dispatcher obeys the historically admitted native execution profile, including certified time and the V5 storage tree. |
| `eth_getLogs` | **ADAPTED** | Ethereum-shaped logs and filters for the configured suffix of complete native certified blocks. Orders logs by native block and signed transaction position. |
| `sovereign_getNativeReceipt` | **EXTENDED** | Returns the original EVM action’s native receipt, full native chain/block identifiers and state root. Revalidation uses the native history. |
| `sovereign_getCheckpoint` and `sov_*` unit reads | **EXTENDED** | Supplies the full native checkpoint commitment and exact native and ERC-20 unit results. [Certified denomination readback](PRAGUE-CERTIFIED-TOKEN-UNITS.md) |
| Standard transaction receipts, estimates, fee history, WebSocket subscriptions, Ethereum trie proofs | **UNSUPPORTED** on this adapter | Native proofs and signed SDK paths have their own formats. |
| Classical signing as authority over protected native state | **INCOMPATIBLE** | The existing native signer independently enforces dual-PQ authentication. Raw Ethereum write methods are refused. |
| Cross-chain asset backing and custody | **UNSUPPORTED** | Independent external finality and explicitly authorized backing require separate qualification. |

For `eth_getLogs`, an omitted interval means `latest`, which here is the one certified terminal block. Numeric ranges are inclusive. The returned `blockHash` is the SHA-256 projection of the full native block commitment with domain `SOVEREIGN/native-block-rpc/v1` and a null separator. The `transactionHash` is the SHA-256 of the certified native transaction envelope. The optional `blockTimestamp` field uses the verified Unix timestamp from each log’s own native block. Untimed historical blocks continue to omit it. A result is bounded to 512 logs and 512 KiB. Missing or incomplete native intervals produce error `4444`. Use the complete native checkpoint history when auditing commitments. [Ethereum log fields](https://ethereum.github.io/execution-apis/api/methods/eth_getLogs/)

State queries serve one separately authenticated checkpoint. `latest`, its exact numeric height, `{blockNumber}`, and `{blockHash,requireCanonical}` read that same state. Its hash comes from `sovereign_getCheckpoint`. Earlier blocks in the retained suffix are available for event lookup. Native Osaka activation, full Ethereum transaction compatibility, standard receipts and trie proofs require separate qualification. [Isolated Osaka qualification](https://github.com/MontrealAI/CRYPTOGENESIS/pull/52)

For large read workloads, split batches at the request and execution limits. `eth_call` and `sov_convertTokenUnits` each reserve one isolated EVM read. `sov_getTokenBalanceUnits` reserves two. A batch that exceeds a limit returns error `-32005`. The adapter requires an explicit ID for each request. The ethers 6.15.0 qualification verifies concurrent metadata, balance, code, storage and ABI reads using its default HTTP batching. [Client qualification](../qualification/prague/toolchain/read.cjs)

```sh
python -m sovereign_compute.prague_rpc serve --genesis genesis.json --seals seals \
  --head retained-head.json --event-blocks 32 --port 8769
cast logs --rpc-url http://127.0.0.1:8769 --from-block 0x25 --to-block 0x2c --address "$CONTRACT"
python -m unittest -v tests.test_prague_certified_events tests.test_prague_checkpoint_selectors \
  tests.test_prague_rpc_units tests.test_prague_state_governance tests.test_universal_programmability
```

To independently read the original Manager at h123, extract the [R13 public evidence bundle](STATE-TRANSCENDENCE.md) and verify its archive checksums. Obtain the terminal pin SHA-256 from the separately published commitment. The driver replays the certified suffix and checks the exact h97 receipt, log topics, certified Unix time, the unchanged Manager code and the terminal token balance. Supplying the reviewed Foundry binary adds its HTTP log lookup.

```sh
python -m qualification.prague.r13_checkpoint_rpc --bundle PATH_TO_R13_BUNDLE \
  --terminal-pin-sha256 INDEPENDENT_TERMINAL_PIN_SHA256 \
  --cast PATH_TO_CAST --out checkpoint-rpc-readback.json
```

## Français

L’adaptateur local utilise un point de contrôle natif certifié. `eth_getLogs` accepte un intervalle borné ainsi que des filtres d’adresses et de sujets. Les identifiants de bloc et de transaction suivent une projection documentée des engagements natifs. La méthode `sovereign_getNativeReceipt` donne le reçu et les engagements d’origine. Les périodes incomplètes sont refusées. L’autorisation sur l’état natif utilise la signature postquantique dans le portefeuille natif. La qualification Fusaka complète et l’interopérabilité des actifs demeurent à établir.

Le champ `blockTimestamp` reprend l’heure Unix certifiée du bloc de chaque événement. Il reste absent pour les blocs historiques sans heure certifiée. Les sélecteurs numériques ou par empreinte donnent accès au même état vérifié. Le script ci-dessus permet de vérifier la continuité du gestionnaire d’origine au bloc 123 et de comparer chacun des trois événements du bloc 97 au reçu natif.

Un lot JSON-RPC accepte jusqu’à 16 requêtes identifiées qui consultent le même point de contrôle. Le budget commun réserve au maximum deux lectures EVM isolées. `eth_call` et `sov_convertTokenUnits` comptent pour une lecture chacun, et `sov_getTokenBalanceUnits` pour deux. Le dépassement d’une limite produit l’erreur `-32005`. La qualification avec ethers 6.15.0 vérifie les lectures concurrentes avec la configuration HTTP par défaut.
