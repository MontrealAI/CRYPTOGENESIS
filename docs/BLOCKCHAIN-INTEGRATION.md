# Verify a blockchain’s public network identity

[Français](BLOCKCHAIN-INTEGRATION-FR.md) · [Public samples](../examples/blockchain-integration) · [Recorded reference replay](../evidence/blockchain-integration/reference-replay.json)

An archive or service can reconnect to the wrong network after a migration or restoration. This offline check answers one question for an operator: do the exported public genesis coordinates identify the selected mainnet? The tool emits a deterministic JSON receipt that records the genesis and SHA-256 of each export. An optional second export checks the restored configuration against the same anchor. A usable current tip, finality, custody and ownership each require their own evidence.

## Try the three public examples

Use Python 3.12 or later in the exact source checkout. The observer runs using the Python standard library and the package’s bounded JSON decoder. It needs neither an account nor network access. The `cryptogenesis.blockchain_integration` module is also available in a wheel built from this source. The examples below run from the checkout root.

```sh
python -m cryptogenesis.blockchain_integration bitcoin-mainnet examples/blockchain-integration/bitcoin-mainnet.json
python -m cryptogenesis.blockchain_integration ethereum-mainnet examples/blockchain-integration/ethereum-mainnet.json
python -m cryptogenesis.blockchain_integration solana-mainnet examples/blockchain-integration/solana-mainnet.json
python -m unittest -v tests.test_blockchain_integration
```

`matched_exports` is `1` for one successful check and `2` after a matching restore check. The command returns exit code `1` for missing, malformed, excessive, mismatched or out-of-profile data. Retain the exact source revision, the issuer of each captured export, capture time, each receipt and the organization’s separately obtained checkpoints. The receipt itself contains no operator signature or assertion about a live node. A local operator can sign it using their existing process.

## Prepare an operator export

Export just the fields in the corresponding sample and select the intended network on the command line. Use regular files of at most 8,192 bytes each. Keep signer and wallet records with their custodians. The tool reads files locally and requires no node credentials.

| Network | Read-only native source | What is checked |
|---|---|---|
| Bitcoin | Obtain the height-zero hash using Bitcoin Core `getblockhash 0`. Export the hex output of `getblockheader <hash> false`, with integer `height` zero. | The program double-hashes the 80 header bytes with SHA-256, reverses to displayed hash order and compares with the mainnet genesis in Bitcoin Core. [Bitcoin Core source](https://github.com/bitcoin/bitcoin/blob/d0f6d9953a15d7c7111d46dcb76ab2bb18e5dee3/src/kernel/chainparams.cpp) · [RPC documentation](https://developer.bitcoin.org/reference/rpc/getblockheader.html) |
| Ethereum | Export `eth_chainId` and the `number`, `hash` and `parentHash` fields of `eth_getBlockByNumber("0x0", false)`. Use the conventional JSON-RPC hex quantities (`"0x1"`, `"0x0"`). | Chain ID 1, block 0, zero parent, and the 32-byte block hash pinned by Geth. This matches reported public header fields. Full RLP/Keccak header reconstruction belongs to the execution client. [Geth source](https://github.com/ethereum/go-ethereum/blob/b9f3a3d964ed3d31e710ec7dd66da9181477ecb2/params/config.go) · [Execution APIs](https://github.com/ethereum/execution-apis) |
| Solana | Export the complete Base58 `result` of `getGenesisHash`. | The value must decode to 32 bytes and equal the mainnet genesis reported in the pinned Solana documentation. The shorter CAIP network identifier has its own payment-protocol meaning. [Solana RPC](https://solana.com/docs/rpc/http/getgenesishash) · [Full versus abbreviated ID](https://github.com/solana-foundation/solana-com/blob/8141920bcea59263c7efcdee1950cd27d1815c69/apps/docs/content/docs/en/payments/agentic-payments/x402/index.mdx) |

After an authorized restore, take a separate public export from the restored node. Use the same expected network as before.

```sh
python -m cryptogenesis.blockchain_integration ethereum-mainnet before.json --restored after.json
```

Two exports can share a genesis and still describe stale, divergent or dishonest endpoints. A fork can deliberately reuse a genesis and chain ID. Verify the client release and active fork, actual finalized or sufficiently deep checkpoints, archive continuity, and locally applicable authority before admitting the service. A failed identity check is a reason to hold the restore for diagnosis. Preserve the original bytes and compare against independently held client configuration.

## What each ecosystem controls

| Ecosystem | Core dependencies, authority and recovery | Post-quantum and incumbent comparison |
|---|---|---|
| Bitcoin | UTXO spending follows the output’s script. Common paths depend on secp256k1 ECDSA or BIP 340 Schnorr. Bitcoin nodes independently validate block and script rules and choose the valid chain with most accumulated proof of work. Custodians retain their signing policy, and restoring a wallet requires its own retained material and a validated chain. | BIP 360 proposes a Merkle-root payment output through a soft fork. BIP 361 is an informational draft on migration and legacy signatures. Neither proposal changes a node’s current rules merely through publication. Core’s native genesis and chainwork checks remain the authoritative operational tools. The portable receipt helps compare independently archived exports across tools. [BIP 340](https://bips.dev/340/) · [BIP 360](https://bips.dev/360/) · [BIP 361](https://bips.dev/361/) · [Core validation](https://bitcoin.org/en/bitcoin-core/features/validation) |
| Ethereum | Externally owned accounts use secp256k1, while smart accounts can add separate authorization policies. Proof-of-stake validators use BLS, and blob data uses KZG commitments. Operators coordinate execution and consensus clients, separately obtained finalized checkpoints and validator slashing-protection history. | The EF roadmap tracks distinct work on account signatures, consensus signatures and data commitments. An execution genesis match supplies no conclusion about current consensus or a smart account’s recovery rules. Use native client checks and the validator’s supported slashing-protection exchange on migration. [EF research](https://pq.ethereum.org/) · [Ethereum finality and weak subjectivity](https://ethereum.org/developers/docs/consensus-mechanisms/pos/weak-subjectivity/) · [EIP-3076](https://eips.ethereum.org/EIPS/eip-3076) |
| Solana | Ordinary transaction authorization relies on Ed25519. Accounts and programs can have distinct authority and upgrade arrangements. Validator consensus and commitment levels determine whether an observed slot is processed, confirmed or finalized. For recovery obtain the intended cluster genesis, independently retained snapshot/slot and the feature set of the deployed validator release. | Solana ecosystem researchers have proposed changes for custody and validator consensus, including Anza’s Quantumglow. Record the actual client, feature activation and authorizing governance before calling a proposal deployed. Native cluster identity and finalized-slot checks give the closest operational comparison. [Solana confirmation](https://solana.com/developers/docs/core/transactions/confirmation) · [Anza research](https://www.anza.xyz/blog/securing-solana-against-a-powerful-quantum-adversary) · [Quantumglow](https://www.anza.xyz/blog/quantumglow-will-solana%E2%80%99s-performance-survive-quantum-computing) |

## Reference comparison and adoption

On 3 December 2026 the three packaged samples matched independently reconstructed public fields. For Bitcoin the observed 80-byte header came from the public genesis block, and Core’s recorded timestamp, nonce, bits, version, parent and Merkle root reconstructed the same bytes. For Ethereum the public Blockscout block-zero fields matched Geth’s mainnet pin and chain ID. For Solana a published example RPC reply matched the separately documented full mainnet hash in a second Solana Foundation document and the independently pinned Anza Solana SDK. All source URLs and full-file digests are in the provenance record. [Provenance and reproduction](../examples/blockchain-integration/PROVENANCE.md)

The conventional comparisons agreed on all three networks. For a single chain with a trusted node, a direct native genesis check already solves the identity question. A reproducible benefit of this tool is a common local receipt format for a heterogeneous restore review. Operational savings, speed superiority, formal client conformance and outside deployments have no field evidence in this trial. The eight regression tests cover all three matches, formatting-preserving restores, wrong network, wrong chain ID or genesis coordinates, changed Bitcoin header, abbreviated Solana ID, malformed or excessive input, and named pipes on supported systems.

The locally built wheel also passed all three restore comparisons from a fresh isolated Python environment outside the source checkout. The wrong-network restore exited with code 1, and the installed reference tool reproduced the recorded bytes. [Installed package evidence](../evidence/blockchain-integration/installed-consumption.json)

Before recommending ecosystem adoption, obtain an operator-authorized test export and current checkpoint, run the native client and the offline comparison side by side, record divergence, ownership/continuity limits, time and effort, and request independent review. A native client defect belongs in its project’s issue or disclosure process. Proposed protocol changes follow Bitcoin’s BIP 3 discussion, Ethereum’s EIP 1 process, or Solana’s SIMD 0001 process. [Bitcoin BIP 3](https://bips.dev/3/) · [Ethereum EIP 1](https://eips.ethereum.org/EIPS/eip-1) · [Solana SIMD 0001](https://github.com/solana-foundation/solana-improvement-documents/blob/84d9b495da43121f6b140e7663e90006f0f15abb/proposals/0001-simd-process.md)

### Upstream documentation correction

On 3 December 2026 we reported a mismatch in the Solana devnet RPC reference. The four example clients queried devnet, while the sample response contained a different genesis. A read-only call to the documented endpoint at 16:16 UTC returned the full hash recorded for `ClusterType::Devnet` in the Solana SDK. The report includes the one-line documentation correction. Issue 2579 was open for maintainer review at inspection. The Bitcoin and Ethereum reference comparisons exposed no comparable discrepancy. Adoption, deployment and any later maintainer decision require their own records. [Solana documentation issue 2579](https://github.com/solana-foundation/solana-com/issues/2579) · [Pinned SDK](https://github.com/anza-xyz/solana-sdk/blob/916c242ffb0dd7318de6ff6b8996bf13aceb50ae/cluster-type/src/lib.rs#L49-L52)
