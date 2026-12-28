# Migration evidence · TEST

Runtime baseline [#399](https://github.com/MontrealAI/CRYPTOGENESIS/pull/399). The development harness creates fresh native keys, an isolated admission pool and quorum certificates under one operator. Each result is scoped to its own genesis. A matching address on another chain has no evidentiary value. See the [RPC boundary](README.md#rpc) and [existing token and execution matrix](../assets/MATRIX.md).

| Program | Source and changes | Deployment and interaction | Verified outcome |
|---|---|---|---|
| Journal | Original MIT Solidity 0.8.30 example | Forge create with unlocked RPC account, Cast send, local browser bridge | Event and historical read 0 → 17. Browser run checks a second event 17 → 23. |
| ERC20PresetFixedSupply | Unmodified OpenZeppelin Contracts 4.9.6 MIT preset, deprecated upstream. Imports.sol only imports the original file. No wrapper or library edits. | Hardhat 2.26.3 compiles with pinned solc-js, uses remote accounts and the native provider. ethers builds constructor data. viem sends the transfer. | 1,000 units issued, 125 transferred, 875 retained. Two Transfer logs. On-chain runtime checked against the artifact. |
| Variance | Unchanged project sample, MIT Vyper 0.4.3. Uses the existing checked-in creation and runtime bytes. | ethers 6.15.0 factory and provider, web3.js 4.16.0 request manager | record(7,13,9) persists 54. No event. |
| Other assets and escrow | [Previous fixtures](../assets/README.md) and [universal replay](../../universal_compute.py) | Separate native histories | ERC-721 and ERC-1155, approvals and escrow are outside this write lab. No claim that every developer tool deployed them. |

The application change is in the provider and deployment script. Hardhat and ethers send explicit JSON-RPC objects with the native nonce and a bounded gas budget. viem and web3.js use their request APIs. No local secp256k1 account, automatic nonce manager or public blockchain fallback is involved. Foundry uses its unlocked-node interface, with a disposable native wallet behind the endpoint. Hardhat compares local and installed code. This does not publish source verification to an external explorer.

## Gas and transaction comparison

Reproduce with qualify.sh. reference.json records each native ID and separate Anvil hash. Anvil 1.3.1 runs in Prague mode with the same alias, creation bytes, arguments, nonce and zero value. The reference runner checks runtime code, status, ordered logs, addresses, final balances, supply and state. It uses impersonated TEST aliases for bytewise comparison. The [earlier journeys](../erc1155/README.md) also exercise separately signed Ethereum reference transactions. These quantities have different accounting boundaries. Native fees in this fixture reserve a 2,000,000 gas budget and charge native overhead. Ethereum transaction gas includes transaction-level costs.

| Action | Native execution gas | Native fee, atomic TEST | Anvil total gas | Logs |
|---|---:|---:|---:|---:|
| Journal deployment | 47097 | 2000265 | 104259 | 0 |
| Record 17 | 24015 | 2000003 | 45219 | 1 |
| ERC-20 deployment | 594640 | 2003732 | 704562 | 1 |
| Transfer 125 | 29810 | 2000003 | 51298 | 1 |
| Vyper deployment | 25442 | 2000197 | 81380 | 0 |
| Store 54 | 22434 | 2000003 | 43918 | 0 |
| Browser record 23, lost reply recovered | 6915 | 2000003 | 28119 | 1 |

## Authorization and fork limits

- Native dual-family approval binds the complete native chain ID, owner, policy version, nonce, destination and code commitment or creation bytes, calldata, value, runtime, budget, fee and next-height expiry. The wallet checks the independent head. The gateway queues a signed envelope. Quorum verification and state proofs determine the result.
- An application using ecrecover, EIP-712 signatures, ERC-2612 permits or an ECDSA-controlled ERC-1271 account retains its classical trust assumptions. A contract can accept a relayed signature even when a native owner did not authorize the underlying token movement. Do not use Ethereum signatures to authorize protected native accounts. Where compatible, replace permit with a directly authorized native approve call. An ERC-1271 or smart account needs its own reviewed verification mechanism. No general ERC-4337 bundler, paymaster or Safe compatibility is claimed.
- Prague is the admitted fixture profile. [Fusaka](https://eips.ethereum.org/EIPS/eip-7607) / Osaka remains an [isolated candidate](../../osaka_candidate/README.md). Its 13 comparisons and four controls do not change native governance. No complete opcode, state-test, precompile, transaction-type, gas-market or subsequent fork equivalence. No Ethereum consensus, blob service, Ethereum trie proof or Ethereum transaction hash.
- The [two-owner account](accounts/README.md) adds a specific multisignature, concurrency and nested guard test. No general MetaMask, WalletConnect, Remix, subscription, smart-account, multisignature, reentrancy or multi-operator certification. A lost response on an in-memory serial adapter differs from durable crash recovery. A browser test bridge is not a browser extension.

## Field gate · Validation opérationnelle

Only the authorized controller may adopt a qualified runtime and run the [field matrix](../assets/MATRIX.md) on the authorized Constitutional network. Add the seven client actions from this lab using approved TEST identities and independent witnesses. Verify the full chain, installed revision, native seals, receipt commitments, bytecode, logs and state across NODE restart, host replacement and separate wallet recovery. Record each transaction once. Do not run the disposable signer on any retained network.

Seul le contrôleur autorisé peut exécuter ces essais sur le réseau constitutionnel. Vérifier les identités, la version installée, les certificats natifs, les reçus et la propriété après redémarrage, remplacement du NŒUD et récupération du portefeuille. Ne jamais utiliser le signataire temporaire sur le réseau conservé. Aucune ouverture publique ni activation monétaire ne découle des essais locaux.
