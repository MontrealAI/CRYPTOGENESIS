# 🌌♾️ CIVILIZATION Ω — Population Atlas

**PASS_MODEL_ONLY — executed deterministic research, not native capacity qualification.** This companion to PR #41 intentionally changes the model: 19 population horizons, four unequal regional resource pools with ring traffic, explicit destination execution, request and acknowledgment pipelines, bounded outstanding work, and adverse scenarios. It does not supersede any historical model receipt, change native protocol rules, or activate money. The prospective contract is [civilization_population_atlas_plan.json](../qualification/civilization_population_atlas_plan.json).

## Results

| Measure | Executed result |
|---|---:|
| Logical population horizons | 19 |
| Exact pooled workload scenarios (48h each) | 684 |
| Flow/capacity/accounting assertions | 3,546,578 |
| Explicit participant-state trials | 36 |
| Primary intents across explicit trials | 9,999,000 |
| Individual balance/nonce/escrow/state comparisons | 39,996,000 |
| Explicit refusal/duplicate controls | 3,874,514 |
| Independent per-request token-oracle comparisons | 39 |
| Scenarios with refusals | 348 |
| No-refusal scenarios with growing second-day pending | 37 |
| Complete machine-readable result | 217,194 bytes |

Population horizons: 1,000 → 10,000 → 100,000 → 1,000,000 → 3,000,000 → 10,000,000 → 100,000,000 → 1,000,000,000 → 3,000,000,000 → 8,000,000,000 → 10,000,000,000 → 30,000,000,000 → 100,000,000,000 → 300,000,000,000 → 1,000,000,000,000 → 3,000,000,000,000 → 10,000,000,000,000 → 30,000,000,000,000 → 100,000,000,000,000. Nine explicit trials per size through one million: three cross-domain shares and three deterministic seeds. Each individual has a heterogeneous toy balance, nonce, primary operation, explicit escrow and disposition state. Every participant offers one primary intent per trial. Individual credits/debits are compared against a separately written gather-based reference. Controls test duplicate submission, conflicting decision, unavailable link, repeat closing and absent remote decision. Authorization and grants are abstracted, not signed native operations. No actual wallet keys, validator operation or sentient minds are instantiated.

The large model tests fixed and load-adaptive assumed domain provisioning for 50/80/99% machine participants at 1/10/100/1000 intents/s. Every slower participant offers one intent/min. The stress cases include unequal regional populations (40/30/20/10%), hotspot burst, temporary/permanent edge partition, 30 AU, 0.1/1/10% cross-region load, reduced link capacity, multiple hypothetical domain capacities, and zero-cross closed-form controls. The micro oracle independently tracks individual remote request tokens in three scenarios rather than using an aggregate calendar. Every aggregate case retains all offered/admitted/refused/completed/pending values and remote effects awaiting acknowledgment. No retry inflation, timeout-only refunds or loss of pending work.

## Representative steady workload (80% at 100 intents/s)

| Logical participants | Offered intents/s (floor) | Assumed adaptive domains | Refused over 48h | End pending |
|---:|---:|---:|---:|---:|
| 1,000,000 | 80,003,333 | 1,604 | 0 | 960,040,000 |
| 1,000,000,000 | 80,003,333,333 | 1,600,068 | 0 | 960,040,000,000 |
| 8,000,000,000 | 640,026,666,666 | 12,800,535 | 0 | 7,680,320,000,000 |
| 10,000,000,000 | 800,033,333,333 | 16,000,668 | 0 | 9,600,400,000,000 |
| 1,000,000,000,000 | 80,003,333,333,333 | 1,600,066,668 | 0 | 960,040,000,000,000 |
| 100,000,000,000,000 | 8,000,333,333,333,333 | 160,006,666,668 | 0 | 96,004,000,000,000,000 |

These numbers are **not measured blockchain throughput**. Each assumed domain can provide 100k service units/s in the reference case; adaptive provision adds assumed resources to keep normal demand at or below half capacity. An admission and a destination effect each consume service. One independent full-duplex 1 Gbit/s link per paired source/destination domain is assumed; request/ack bytes are illustrative. The ring model pools all resources within four regions, cannot resolve individual internal-domain contention, lacks actual consensus, cryptographic execution, receiver identity selection, route interference, and physical energy costs. Ten-minute steps round one-way propagation upward, and impose at least one step for transmission; terrestrial latencies cannot be inferred. The model does not promise exact-once native delivery, general liveness, or real authorization. A refusal/queue-growth outcome is preserved even when accounting invariants pass. The simulation's service verdict is descriptive, not a production SLO.

The explicit trials complement the compressed workload models; they do not establish dense state or actual economic activity at 100T. Larger populations do not allocate wallets, transaction records or processes per participant. The maximum explicit population is a resource guard for this experiment, not a protocol ceiling.

## Reproduce

Node 22+, no third-party dependencies. The deterministic functions were executed in a JavaScript development sandbox, and exact CLI replay is separately enrolled in the hosted workflow.

```sh
node --max-old-space-size=128 qualification/civilization_population_atlas.mjs --verify docs/evidence/population-atlas/results.json
node --max-old-space-size=128 qualification/civilization_population_atlas.mjs --output /tmp/new-population-atlas.json
```

The report uses decimal strings for BigInts and a column inventory for compact scenario rows. Keep the complete file, including adverse rows. The 1 MiB evidence cap, <=1M explicit accounts per trial and heap setting apply only to this research program. No large historical archives are required. Actual native throughput and independently administered domain cutover, secure recovery, native backed settlement, complete physical resource accounting, and measured calibration of hypothetical service rates remain open. See PRs #40–45 for separate native and research tracks. No real financial authority or release changed.

## Français

Atlas de simulation pour 19 populations de mille à cent mille milliards. 684 scénarios de charge agrégée, 36 essais individuels jusqu'à un million de participants, et trois contrôles par requêtes explicites sur un petit réseau. Les soldes, les nonces, les réserves et les effets économiques simulés sont rapprochés exactement. Les refus et les obligations en attente restent visibles. Les capacités de calcul et des liens sont des hypothèses, non un débit natif mesuré. La qualification native, la garde indépendante, l'autorisation financière et la réalisation physique demeurent des exigences distinctes.
