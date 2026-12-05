# 🌌♾️ CIVILIZATION Ω — Settlement Frontier
**PASS_MODEL_ONLY.** Companion to the original Population Atlas and its extension, not a replacement. No change to native protocol, signing, custody or financial authority. Prospective parameters: [settlement_frontier_plan.json](../qualification/settlement_frontier_plan.json), frozen at `f1c755df0a54ed21f3a11102e8b4696c65470322`.

## Executed results

| Metric | Result |
|---|---:|
| Population horizons | 19 |
| Seven-day matched workload runs | 684 |
| Thirty-day matched workload runs | 180 |
| Zero-cross analytical controls | 57 |
| Flow and capacity assertions | 44,446,002 |
| Exhaustive frame-fit reference comparisons | 49,248 |
| Explicit participant trials | 24 |
| Explicit simulated intents | 19,998,000 |
| Individual state and escrow field comparisons | 119,988,000 |
| Explicit adverse controls | 170,981 |
| Matched workload runs with refusals | 486 |
| Additional runs with growing outstanding work | 226 |
| Complete report (JSON) | 354,656 bytes |

The comparison tests 19 populations from 1,000 through 100 trillion, using 50% at 10, 80% at 100 and 99% at 1,000 intents/s; slower participants offer one per minute. The four-region ring uses identical endpoint service, provision and link resources for all three encodings. Each source charges one local service unit for outgoing admission and each destination charges one for executing a received request. The request and return acknowledgment share one 100 Mbit/s budget per paired source/destination domain. Acknowledgments have priority. Both legs incur the rounded one-way vacuum delay. Workload scenarios include correlated 30 AU outages and permanent partition, with finite outstanding reservations and no timeout-only refunds. The model checks all outstanding stages, explicitly distinguishes executed effects from acknowledged effects, and preserves overload, refusal and pending counts.

## Hypothetical encoding profiles (bytes)

| Profile | Max items per frame | Request item | Ack item | Header per frame |
|---|---:|---:|---:|---:|
| Individual | 1 | 512 | 128 | 24,576 |
| Batched | 256 | 512 | 128 | 24,576 |
| Compact-batch control | 1,024 | 128 | 32 | 4,096 |

These are **assumed** transport formats, not measured wire sizes or cryptographic designs. The compact control is a deliberately strong competing encoding, not a SOVEREIGN-only capability. Ethereum rollups and other systems already use batching; neither the individual profile nor the compact control represents a measured Ethereum network. Different encodings have no demonstrated equivalent cryptographic security. No compression, signature aggregation or proof-system security is inferred from these byte counts. No native deployment claims follow from the modeled performance differences.

### 100T, 80% at 100 intents/s, 30-day horizon

| Profile | Condition | All intents completed/acknowledged | Remote intents acknowledged | Refused (all) |
|---|---|---:|---:|---:|
| individual | normal | 99.3513% | 35.1340% | 0.3709% |
| individual | burst | 99.1861% | 35.0240% | 0.5366% |
| individual | correlated30au | 90.1247% | 3.4070% | 9.5984% |
| individual | permanent | 99.2009% | 20.0906% | 0.5213% |
| batched | normal | 99.9995% | 99.9537% | 0.0000% |
| batched | burst | 99.8332% | 99.7320% | 0.1663% |
| batched | correlated30au | 99.5341% | 97.5010% | 0.3505% |
| batched | permanent | 99.6001% | 60.0093% | 0.2885% |
| compact-batch-control | normal | 99.9995% | 99.9537% | 0.0000% |
| compact-batch-control | burst | 99.8332% | 99.7320% | 0.1663% |
| compact-batch-control | correlated30au | 99.5225% | 97.3849% | 0.3621% |
| compact-batch-control | permanent | 99.6001% | 60.0093% | 0.2885% |

Percentages include the local completions and separately acknowledged remote effects. Large local traffic can conceal severe remote failure. The full report retains exact counts and explicitly classifies finite-horizon queue growth. Neither high completion nor a model invariant PASS is a service-level or liveness guarantee. The model uses pooled regions, optimistic batching within 10-minute ticks, no proof-generation cost, no topology-level congestion beyond ring edges, no retry traffic and hypothetical service rates. All are limitations; measuring actual native and competitor performance is a separate gate.

## More complete small-population experiments

At 1K, 10K, 100K and 1M, run all combinations of three seeds and 10%/50% cross-domain shares. Each participant has an individually materialized toy balance and nonce and offers one intent in each of three epochs. All primary debits/reservations occur before credits, so the individual reference and grouped-credit implementation have identical ordering. The grouped arm retains per-obligation escrow and disposition states; the individual-credit reference never calls the grouped settlement routine. Each epoch compares every balance, nonce and all issued escrow and disposition fields. Directed controls reject repeated primary intents, contradictory decisions, offline settlement, wrong disposition, duplicate terminal effects and timeout-only refunds. Every trial retains both successful and refused operations, outstanding escrow and exact conservation. Authorization is modeled, not signed. Repeated trials are alternative synthetic cases, not unique real users. This tests a limited synchronous local accounting semantics plus delayed closure, not a native netting protocol or proof of individual security.

## Reproduce

Node 22+, no dependencies:
```sh
node --max-old-space-size=128 qualification/settlement_frontier.mjs --verify docs/evidence/settlement-frontier/results.json
```
Exact integer source functions were executed in a JavaScript development sandbox; the proposed hosted job independently runs the same CLI against the committed report. Large figures are decimal strings. The 1 MiB report bound and maximum explicit population are local experimental budgets, not protocol limits. All report rows, including adverse results, are retained. No GPU, native history archives or per-user allocation beyond 1M required.

## Français

Modèles comparatifs de transport et de règlement pour 19 populations, de mille à cent mille milliards de participants logiques. Les trois encodages sont hypothétiques; ils ne constituent pas une mesure d'Ethereum ou une preuve de sécurité cryptographique équivalente. Les essais individuels jusqu'à un million de participants comparent les soldes, nonces, réserves et décisions après chaque époque. Les refus et les effets en attente restent visibles, notamment sous les partitions et la saturation. Aucun débit natif, aucune autorité financière et aucune supériorité globale ne sont établis par ces simulations.
