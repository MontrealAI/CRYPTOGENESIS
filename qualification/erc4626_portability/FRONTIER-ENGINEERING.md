# Frontier Acceleration Ω

[Industrial comparisons](https://github.com/MontrealAI/CRYPTOGENESIS/issues/72) · [Contract qualification](https://github.com/MontrealAI/CRYPTOGENESIS/issues/75) · [Exact value accounting](https://github.com/MontrealAI/CRYPTOGENESIS/issues/82)

This inventory records upstream status on December 5, 2026, Montréal time. Release status, local reference results and proposed native changes have different evidence.

[Machine-readable inventory](frontier-inventory.json)

| Upstream | Available evidence | SOVEREIGN qualification |
| --- | --- | --- |
| Ethereum Fusaka | Mainnet upgrade. Osaka is the execution component. PeerDAS addresses data availability. [Ethereum roadmap](https://ethereum.org/roadmap/fusaka/) | The isolated Osaka message qualification merged through [#52](https://github.com/MontrealAI/CRYPTOGENESIS/pull/52). An Osaka message match is a narrower claim than native fork admission or data-availability compatibility. |
| Ethereum Glamsterdam | Sepolia testnet. Hoodi is scheduled for December 15. Mainnet date remains unset. Block-level access lists and proposer/builder separation are in the planned scope. [Protocol announcement](https://blog.ethereum.org/2026/12/01/glamsterdam-hoodi-reschedule) | Compare deterministic access-set discovery with authenticated native reads and conflict-aware scheduling. Qualification against a specific testnet configuration is open. |
| Ethereum Hegotá | Planning phase. FOCIL and frame transactions are scheduled in the current proposed scope. [Ethereum roadmap](https://ethereum.org/roadmap/hegota/) | Compare inclusion and account-defined authorization with the native mandate and post-quantum policies when exact fixtures are available. |
| Foundry and REVM | Anvil 1.10.1 is pinned here to commit `7c15a1dd0ca75f2b4d6d7961ac55aacbe5cf6378` and its verified Linux executable. [Foundry dependency lock](https://github.com/foundry-rs/foundry/blob/7c15a1dd0ca75f2b4d6d7961ac55aacbe5cf6378/Cargo.lock) | Run the same signed transactions and readouts under Prague with the local Anvil reference. Preserve the original EELS outcomes and Geth gas baseline. Governed native admission requires a deterministic authenticated account and slot interface, resource bounds, refusal parity, certified replay and fallback. |
| Solana Agave | Declared transaction account sets and an upstream scheduling implementation. [Transaction format](https://solana.com/developers/docs/core/transactions/transaction-structure) · [Agave scheduler](https://github.com/anza-xyz/agave/blob/master/unified-scheduler-pool/src/lib.rs) | Use reference workloads that distinguish disjoint accounts from shared hot state. Admit parallel work only when ordered outcomes, fees and recovery still match. |
| Aptos Block-STM | A speculative executor with deterministic commit order and conflict re-execution. [Aptos execution](https://aptos.guide/network/blockchain/execution) | Compare speculative and declared-access approaches under the same ordered workload, including abort work, proof construction and storage costs. |
| Sui object execution | Object-version dependencies allow parallel execution for independent inputs. Shared-object contention remains measurable. [Transaction lifecycle](https://docs.sui.io/develop/transactions/transaction-lifecycle) | Test productive assets, vaults and funded jobs with separate and contended ownership domains. Retain comparable finality definitions. |

The current evidence starts with the existing ERC-4626 contract and certified history. Reuse of execution work must preserve source and profile commitments, fresh request isolation, verified state inputs and exact economic effects. The release candidate and the operational topology have their own acceptance records.

The adverse comparison exposed a candidate for the next experiment. Retain a fresh worker's isolation while sharing only interpreter startup. Separate broker and fixture measurements exposed the exchange cost. Reusing the existing Linux supervisor avoided rebuilding the execution engine. Exact replay and the stock verifier preserved a recovery path. The source identifier check forced a new source-bound trial when the original fixture identifier was carried over. The surviving evidence now supplies a stronger baseline for the next candidate.

Test an authenticated incremental-state backend against the supervised baseline and optimized external references. Use the same contract outcomes, native authorization, certified replay and resource budgets. Compare measured wall time and CPU, peak and proportional resident memory, storage growth, restart, recovery and measured operational costs. Reuse the benchmark as a recurring qualification case only after its cost, reproducibility and value to later integration are established.

## Français

Fusaka est en production. Le résultat Osaka de SOVEREIGN couvre un ensemble isolé de messages. Glamsterdam est en qualification sur les réseaux d’essai. Hegotá est en préparation. Les travaux de concurrence distinguent les listes d’accès d’Agave, l’exécution spéculative de Block-STM et les dépendances entre objets de Sui.

Les essais locaux utilisent Anvil et Geth sur Prague avec les mêmes obligations que le scénario ERC-4626. L’admission d’un nouveau moteur natif nécessite des lectures d’état authentifiées, des coûts déterministes, des refus identiques et le rejeu de l’historique certifié.
