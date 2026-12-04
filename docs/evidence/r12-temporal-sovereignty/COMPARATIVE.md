# R12 comparative ledger

| Comparison | Decision | Inspectable result and scope |
|---|---|---|
| V3 v0.9.0 message lifecycle against Geth Prague | COMPARABLE | 62/62 state and outcome matches, 43/43 view matches. Gas 52/62 with zero beneficiary and 62/62 under matched access warming. |
| V4 Unix seconds and native height against Geth Prague | COMPARABLE | Three exact opcode outputs and 26 execution gas each. The Ethereum transaction separately charges 21,000 intrinsic gas. |
| V4 original-window v0.9.0 against Geth Prague | COMPARABLE | 43/43 application effects, 32/32 readbacks. Gas 36/43 in the zero-beneficiary comparison. |
| v1.20.2 V3 constructor against Geth Prague | COMPARABLE | Exact signed initcode, creation address, 24,477-byte deployed runtime, 5,513,453 execution gas and four ordered events. |
| V4 v1.20.2 with 300-second pause | COMPARABLE | 49/49 lifecycle effects and 37/37 readbacks. Gas 42/49 in the zero-beneficiary arm and 49/49 under matched access warming. The actual low cap failed and its exact charged fee remains in history. |
| V4 v1.20.2 through h92 | COMPARABLE | 87/88 exact application effects and gas, 74/74 readbacks. The single recorded difference is the original 96-slot capacity refusal. |
| Original v0.9.0 Anvil reference | COMPARABLE | Genuine signed isolated Ethereum test transactions refused D − 1 and D and settled D + 1 with no liabilities. The test clock was accelerated. |
| Native gas relative to Geth under zero-beneficiary semantics | INFERIOR | Deterministic 2,500 additional gas in affected calls. An access-warming control isolated the model difference and does not upgrade the original result. |
| Original-instance state growth beyond 96 populated slots | INFERIOR | The native h57 application reverted and left state unchanged. Exact equivalent Geth applied the same calldata using 216,363 gas, growing state from 95 to 101 populated slots. |
| Contract portability beyond tested profile and applications | NOT ESTABLISHED | Operator, bridge, complete Ethereum-fork, and broad application coverage remain unqualified. |
| Throughput, long-run latency, resilience and complete economic cost | NOT ESTABLISHED | Neither an equal-service network benchmark nor independently administered long-duration calendar qualification completed for R12. |
| Complete-system superiority | NOT ESTABLISHED | Scoped equivalent outcomes cannot clear mandatory research, release, or commissioning gates. |

The signed fixture data uses research clocks or a separately identified wall-clock arm. The comparisons do not compare physical mainnet settlement, decentralization, total cost, population capacity or commercial outcomes.
