# Public fixture provenance / Provenance des données publiques

The fact samples are normalized public metadata. The reference run read the following exact SHA-256 inputs. The repository carries the small extracted facts and reference receipt. Upstream software and documentation retain their original licences. The public data were inspected on 3 December 2026.

Les exemples contiennent des métadonnées publiques normalisées. Les cinq fichiers sources figés ci-dessous permettent un rejeu indépendant. La date d’inspection est le 3 décembre 2026.

| Filename for replay / Fichier du rejeu | Upstream and full SHA-256 / Source et empreinte intégrale |
|---|---|
| `bitcoin-chainparams.cpp` | Bitcoin Core v30.0, commit `d0f6d9953a15d7c7111d46dcb76ab2bb18e5dee3`. SHA-256 `e646ed7e7e8d829851c723d72f10be63ed88d42b978cfe14598c7e25173df79f`. [Source](https://raw.githubusercontent.com/bitcoin/bitcoin/d0f6d9953a15d7c7111d46dcb76ab2bb18e5dee3/src/kernel/chainparams.cpp) |
| `geth-config.go` | Geth v1.16.7, commit `b9f3a3d964ed3d31e710ec7dd66da9181477ecb2`. SHA-256 `063732301b371a1d4a1af6fa7ad0da78c0a1747f642e510a2b07ca59aa3a47b9`. [Source](https://raw.githubusercontent.com/ethereum/go-ethereum/b9f3a3d964ed3d31e710ec7dd66da9181477ecb2/params/config.go) |
| `solana-network.mdx` | Solana Foundation docs, source commit `8141920bcea59263c7efcdee1950cd27d1815c69`, RPC example. SHA-256 `805ca822db6153700eef61726299b0acacea5fd56919a9beb1ef332925674edf`. [Source](https://raw.githubusercontent.com/solana-foundation/solana-com/8141920bcea59263c7efcdee1950cd27d1815c69/apps/docs/content/snippets/rpc/surfpool/network.mdx) |
| `solana-x402.mdx` | Same Solana Foundation revision, full genesis and truncated CAIP reference. SHA-256 `496a977bf94596e3249c599715360c3fbbbd4cdd362f6a3741e522a407fc8cf0`. [Source](https://raw.githubusercontent.com/solana-foundation/solana-com/8141920bcea59263c7efcdee1950cd27d1815c69/apps/docs/content/docs/en/payments/agentic-payments/x402/index.mdx) |
| `solana-sdk-cluster-type.rs` | Solana SDK `ClusterType::MainnetBeta`, commit `916c242ffb0dd7318de6ff6b8996bf13aceb50ae`. SHA-256 `3335c69416249afe62a50514e93fce68d65e7dbda598c0b50079ebf133e1b535`. [Source](https://raw.githubusercontent.com/anza-xyz/solana-sdk/916c242ffb0dd7318de6ff6b8996bf13aceb50ae/cluster-type/src/lib.rs) |

The Bitcoin fixture was observed from the public genesis header. Its received 160 ASCII hex bytes had SHA-256 `67991e515cf93949369ff472bba7fd07686e8587dc877149e5a25019609285fb`. The Ethereum sample uses the public block-zero `height`, `hash` and `parent_hash` returned by Blockscout with the chain identifier from Geth. The complete 1,142-byte Blockscout response observed at inspection had SHA-256 `4f10b7d471294ee9ab59c9d2482e9dc2a14fe613d8f1e5fdd3256d42a7d53274`. Explorer representations may change independently of the historical header. The pinned reference replay reconstructs the relevant fields without calling either explorer. [Bitcoin genesis](https://blockstream.info/api/block/000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f/header) · [Ethereum block zero](https://eth.blockscout.com/api/v2/blocks/0)

Download the five linked, pinned files under the names in the table into an operator-selected `upstream` directory. They are public files, carry no authority over the node and need no credentials. Then run offline from the checkout root. Téléchargez les cinq sources désignées par leur révision et leur empreinte dans un dossier `upstream`. Depuis la racine du dépôt, exécutez le rejeu hors ligne.

```sh
python -m qualification.blockchain_integration_baseline upstream examples/blockchain-integration > rebuilt.json
cmp rebuilt.json evidence/blockchain-integration/reference-replay.json
```

The conventional method reconstructs the Bitcoin header from Core’s published fields, reads Geth’s mainnet settings and compares Solana’s SDK anchor with the two documentation statements. A changed upstream file is rejected before parsing. It does not require any SOV network service. La méthode conventionnelle reconstruit l’en-tête Bitcoin, extrait les coordonnées principales de Geth et compare la valeur de référence du SDK Solana aux deux mentions documentaires. Les octets des sources sont vérifiés avant l’analyse.
