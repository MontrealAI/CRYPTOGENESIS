# Compatibility and constitutional acceptance · 2026-12-27 Montréal

Scope is disposable execution on 942737e8d66f59c0d59931c3af306cfcb0e95866 with the accompanying qualification drivers. One operator holds temporary test identities. Each suite has its own genesis. All field rows remain OPEN until independently evidenced by the authorized controller. No permission for financial SOV, public writes or runtime activation follows from this report.

| Surface | Evidence and exact boundary |
|---|---|
| Prague message execution | 17 EthereumJS comparisons, 34 certified comparisons, 56 sparse comparisons. Overlapping sets. See qualification/prague/differential for exact inputs, gas, addressed code, return data, storage, logs, balances and status. No exhaustive opcode or precompile claim. |
| Ethereum state tests | 45 roots across nine members of EEST v4.5.0 archive 58afb92a0075a2cb7c4dec1281f7cb88b21b02afbedad096b580f3f8cc14c54c. Original envelope checks use ethereum-spec-evm. Native state roots and receipts have different formats. |
| [Fusaka / Osaka](https://eips.ethereum.org/EIPS/eip-7607) | Unsupported in the admitted Prague profile. [Isolated work](../../osaka_candidate/README.md) includes CLZ, P256VERIFY and ModExp changes. No consensus adoption, complete gas schedule, blob, networking or Engine API equivalence. Recheck [Glamsterdam](https://ethereum.org/roadmap/glamsterdam/) at field time. No coverage claimed. |
| Creation, execution, storage | Solidity 0.8.30, Vyper 0.4.3, CREATE, nested CREATE2 and duplicate refusal, virtual machine rollback, ABI scalar/dynamic reads, state proofs. Bounded resources including 2M message gas for these scenarios. No arbitrary block or unbounded state support. |
| Native WASM and Prague | universal_compute height 57, seven execution slices, 12 refusals, native escrow release of 29 units, PaymentSplitter 13 + 26. Independent replay, insufficient fuel/gas and duplicate payout refusals. WASM uses native interfaces. |
| Tokens and events | 19 combined operations and 11 ERC-1155 operations. Anvil 1.3.1 Prague exact aliases and signed EIP-1559 roles separately compare calldata, runtime, ordered logs, revert bytes, nonces and reads. Transfer amount 100, delegated 50, burn 25, remaining allowance 10. Supply 975 = 850 + 125 atomic units. NFT 7 belongs to Bob, approval cleared. ERC-1155 includes operator revocation and atomic batch rejection. No production URI hosting or marketplace certification. |
| Gas, nonce and settlement | Compare execution gas within differential vectors. Compare Ethereum gas cost against Anvil sender debit separately. Sovereign debits native quoted fees, consumes native nonces even on included reverts and checks conserved native supply. No EIP-1559 market or Ethereum transaction fee parity. |
| [RPC](../../../docs/ETHEREUM-COMPATIBILITY.md) and wallets | ethers 6.15.0 reads balances, metadata, code, storage and logs. Hardhat 2.26.3 and Cast 1.3.1 read ownerOf. Loopback checkpoint only. Native receipt lookup uses sovereign_getNativeReceipt. No standard receipt, fee history, estimate, WebSocket subscription, Ethereum proof or raw transaction submission. No general MetaMask, Hardhat deployment or Forge broadcast claim. |
| Authorization | Separate desktop Ethereum calldata handoff checks selected owner, chain, code, fees, two signature families and freshness. No classical signature can replace native authority in these paths. Ethereum signed transactions execute only in Anvil. |
| Isolation | Signed foreign chain, malformed envelope, repeated sender batch, expired replay rejected. Retrieval by original transaction ID survives cold replay. Concurrent independent writers, transport reply loss, reentrancy and crash recovery for these contracts still require dedicated qualification. |

## Constitutional field acceptance · Critères sur le réseau autorisé

Only the existing Mac Studio controller may execute through #184 and return redacted evidence in #188. Use authorized valueless TEST actors. Preserve LIGHT Block 5, the original unresolved 25 TEST request, all custody and monetary restrictions, C$0, STOP and cleanup. Do not resubmit or use that request. No fixed elapsed-time requirement. The Founder decides when qualification ends.

| Required evidence | Status |
|---|---|
| Pin operational chain, Genesis, executable, governance-approved runtime and dependency identities, quorum, independent head, account authority, cost and shutdown protections | OPEN |
| Fresh Solidity and Vyper creation, call, state update, event, rollback, WASM and escrow. Record native transaction IDs, certified heights, code and state commitments | OPEN |
| Fresh ERC-20 mint and transfer, delegated transfer and burn, ERC-721 mint and approved transfer, ERC-1155 batch. Check supply, final balances, ownership, URI and rejection cases | OPEN |
| Replay sequence using external pre/post pins. Verify original receipts, attest NODE restart, recover wallet on a separate client and independently recheck ownership and state without repeating any write | OPEN |
| Verify signing exclusivity, concurrent operations, reply loss and recovery, reentrancy controls, continuity, full current protection and Founder decision | OPEN |

Le contrôleur autorisé doit établir l’identité du réseau, l’admission du moteur et les protections avant toute opération. Publier dans #188 les preuves expurgées des déploiements, transferts, refus, certificats et soldes. Après redémarrage du NŒUD et récupération du portefeuille, vérifier à nouveau les reçus et la propriété sans renvoyer les transactions. Le Fondateur décide de la fin de la qualification. Aucune durée artificielle.
