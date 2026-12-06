# SOVEREIGN Ω bridge receipt and recovery evidence

[English](#english) · [Français](#français) · [Acceptance register](../../../qualification/sovereign_exchange/acceptance.json)

## English

### Historical Ethereum receipts

Two RPC endpoints agreed on 53 historical execution headers. The audit rebuilt the receipt tries from the observed blocks and retained inclusion paths for all 51 recorded official mints, one burn, 45 vault deposits and one administrative withdrawal. Every selected vault deposit matched an actual interim-token credit and the exact official mint under the six-to-eighteen-decimal conversion. The administrative withdrawal matched an interim-token debit of one whole unit. Six recorded official mints had no matching vault deposit in the observed issuance set. [Verified counts and exact amounts](ethereum-receipt-verification.json)

The verified recorded events yield 68,362,951.948693001000000001 official AGIALPHA after the burn. The recorded vault credits and withdrawal yield 68,363,013.627693 interim AGIALPHA in the vault, matching its previously observed balance. The historical record describes distinct economic claims. Complete deBridge backing, reserve eligibility and independent consensus finality remain open.

Use a source-proof environment with `qualification/sovereign_exchange/source-proof-linux-x86_64-cp312.lock.txt` and the pinned RC.12 runtime dependencies. Select the execution roots independently before use. The retained root set was corroborated by two RPC providers.

```sh
base=docs/evidence/market-ascension
gzip -dc "$base/ethereum-receipt-audit.json.gz" > ethereum-receipts.json
python -m qualification.sovereign_exchange.historical_receipt_audit verify \
  ethereum-receipts.json "$base/ethereum-receipt-anchors.json" \
  --pins-sha256 4359b5ef6f825bc1a9366038787ee784989d7bb52744cb6c15f03ab5b19fedf8
```

### Signed isolated bridge round trip

The experiment used stock Geth on a disposable developer chain and a four-validator RC.12 TEST history under one administration. It signed 11 source transactions and 19 native operations across 24 native certificates. A native holder received a claim after a proven source lock, redeemed it, and recovered the original TEST asset. A second source lock was cancelled and refunded. The source process stopped with both payout claims pending. Keyless replay recovered both native entitlements before the source resumed and released the exact amounts. Terminal escrow and bridge liabilities were zero, the original source holder recovered the full starting TEST balance, and native monetary supply reconciled.

The experiment exercised refusal of absent and duplicate deposits, unauthorized actions, nonrepresentable amounts, issue after cancellation, and duplicate or altered release evidence. The source fixture restricts the origin asset to its own TEST token. A local native attester consumes verified source evidence and a distinct source signer controls payouts. Production custody and independent source-finality verification require separate qualification.

The hosted workflow authenticates the installed RC.12 wheel, source engine, compiler and upstream package. Separate environments produce and replay both histories. The workflow preserves the attested bundle and the pin-refusal control. [Qualification workflow](../../../.github/workflows/sovereign-bridge-test.yml)

The first hosted attempt stopped because the qualification overlay included a later governance helper absent from RC.12. The corrected workflow stages only the bridge and Geth qualification code and uses the live admission rules shipped in the wheel. An earlier local attempt passed the system allocation envelope to Geth where it expected the allocation map. The corrected native admission and Geth genesis both passed in the isolated producer. [First hosted run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47699432845)

### Public TEST operation

Public bidirectional Solana and Ethereum TEST routes, canonical AGIALPHA admission and the integrated public market remain open. RC.12 is the frozen controlled launch candidate. Site commissioning uses the existing owner readiness policy and the actual operator docket. Financial activation is a separate owner decision. [RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [Commissioning docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

## Français

Les preuves d’inclusion couvrent les 51 émissions et la destruction consignées, ainsi que 45 dépôts et un retrait administratif du coffre, dans 53 blocs Ethereum. Les crédits du jeton intérimaire concordent avec les émissions officielles associées selon la conversion à 6 et 18 décimales. Les racines d’exécution concordent entre deux fournisseurs RPC. La finalité consensuelle indépendante et la couverture intégrale de deBridge restent à établir.

L’essai isolé a exécuté un rachat et un remboursement entre Geth et la RC.12. Le rejeu sans clé a retrouvé les deux créances avant les paiements à la source. Les soldes du coffre et les obligations du pont sont revenus à zéro. L’essai couvre 11 transactions sources signées, 19 opérations natives et 24 certificats natifs. Les parcours publics sur Solana et Ethereum et l’autorisation financière restent des étapes distinctes.
