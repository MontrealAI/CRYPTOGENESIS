# SOVEREIGN Ω · Ethereum compatibility 0.1

This candidate exposes a loopback, read-only adapter backed by a separately pinned native checkpoint. Verify the chain, block and state commitments from an authorized channel. The capability profile records the supported behavior and the corresponding tests. [Ethereum execution API](https://ethereum.github.io/execution-apis/api/methods/eth_getLogs/) · [Comparative qualification](SOVEREIGN-SUPERIORITY.md)

| Interface | Classification | Evidence and boundary |
| --- | --- | --- |
| Prague bare message semantics | **EXACT** within the tested subset | The native adapter matched 56 cases against an independent Prague engine. Geth verified 45 selected upstream state roots in a separate comparison. Native outer fees and authorization use their own rules. |
| Current production Fusaka execution | **UNSUPPORTED** in the admitted native profile | Upgrade admission and full applicable conformance have separate requirements. |
| Identity, code, storage, balances and native nonces | **ADAPTED** | Existing bounded block-pinned JSON-RPC state reads. Chain and account aliases are native. |
| `eth_call` through Foundry and Hardhat | **ADAPTED** | Typical static zero-value reads with an enrolled native actor. The Foundry and Hardhat journey uses the same verified checkpoint. |
| `eth_getLogs` | **ADAPTED** | Ethereum-shaped logs and filters for the configured suffix of complete native certified blocks. Orders logs by native block and signed transaction position. |
| `sovereign_getNativeReceipt` | **EXTENDED** | Returns the original EVM action’s native receipt, full native chain/block identifiers and state root. Revalidation uses the native history. |
| Standard transaction receipts, estimates, fee history, subscriptions, Ethereum trie proofs | **UNSUPPORTED** on this adapter | Existing native proof and signed SDK paths have separate documented semantics. |
| Classical signing as authority over protected native state | **INCOMPATIBLE** | The existing native signer independently enforces dual-PQ authentication. Raw Ethereum write methods are refused. |
| Cross-chain asset backing and custody | **UNSUPPORTED** | Independent external finality and explicitly authorized backing require separate qualification. |

For `eth_getLogs`, an omitted interval means `latest`, which here is the one certified terminal block. Numeric ranges are inclusive. The returned `blockHash` is the SHA-256 projection of the full native block commitment with domain `SOVEREIGN/native-block-rpc/v1` and a null separator. The `transactionHash` is the SHA-256 of the certified native transaction envelope. `blockTimestamp` is omitted. Only `latest`, numeric intervals, and projected single-block hashes are admitted. A result is bounded to 512 logs and 512 KiB. Missing or incomplete native intervals produce error `4444`. Use the complete native checkpoint history when auditing commitments.

```sh
python -m sovereign_compute.prague_rpc serve --genesis genesis.json --seals seals \
  --head retained-head.json --event-blocks 32 --port 8769
cast logs --rpc-url http://127.0.0.1:8769 --from-block 0x25 --to-block 0x2c --address "$CONTRACT"
python -m unittest -v tests.test_prague_certified_events tests.test_universal_programmability
```

## Français

L’adaptateur local utilise un point de contrôle natif certifié. `eth_getLogs` accepte un intervalle borné ainsi que des filtres d’adresses et de sujets. Les identifiants de bloc et de transaction suivent une projection documentée des engagements natifs. La méthode `sovereign_getNativeReceipt` donne le reçu et les engagements d’origine. Les périodes incomplètes sont refusées. L’autorisation sur l’état natif utilise la signature postquantique dans le portefeuille natif. La qualification Fusaka complète et l’interopérabilité des actifs demeurent à établir.
