# SOVEREIGN Ω · Matched native transfer batching experiment
## 115 seats · 77 signatures · TEST research only
A matched logical trace of 12 distinct senders, identical amounts 101–112, same initial logical balances, one receiver, two separately generated disposable TEST origins, zero decimals. Native signed policy permits up to 64 transfers; unchanged 262,144-byte native batch budget admits precisely 9 of these dual-PQ envelopes (248,689 bytes) and rejects 10 (276,321 bytes). No new cap or weakened limit. Direct native certificates (not full BFT rounds or peer throughput) verify every distinct authorized sender and 77 approval pairs per block.

| Native result | Individual | Greedy available peak |
|---|---:|---:|
| Accepted transfers | 12 | 12 |
| Certified native blocks | 12 | 2 (9+3) |
| Native block bytes retained | 25,520,871 | 4,529,798 |
| Genuine application + sender signature components | 1,872 | 332 |
| Original receipts cold-recovered | 12 | 12 |
| Final logical balances | equal | equal |

Exactly 1 billion TEST atoms conserved in each origin. Measured 82.25% reduction in retained certified native block bytes and 82.26% fewer signature components on this particular matched trace, not the thousand-year modeled storage ratio or financial gain. Separate keyless replay independently verified 2,204 original components and refused all 2,204 one-bit alterations using OpenSSL memory backend; additionally checked 56 original and 56 altered via separate OpenSSL CLI, sampling sender and quorum roles at every block. Eight expected refusals across both origins: repeated sender, altered signed intent, subquorum, stale nonce. No direct throughput inference. Original receipts are exact transaction IDs within each distinct origin, not identical between origins.

## Bounded selector improvement
The stock LivePeer selector collects until signed count target or collect deadline, even when the next real FIFO transfer would exceed the unchanged native byte budget. For an already byte-full pending queue of 10/12 signed instructions, it returned no proposal at all three simulated elapsed times 0, 500 and 999 milliseconds. A narrow isolated byte_full condition returns the same valid nine-transfer proposal immediately in those six cases; 18 other cases (including sparse queue, 0/1/8/9 pending, and elapsed deadline) match stock. 24 actual selector calls per implementation use real signed fixture bytes and native Store proposal validation. Clock and signing eligibility are fixture-controlled, not a live latency measurement. No full peer round or application scheduling integration for this candidate. FIFO and signed policy unchanged; no new consensus, deployed rules or real SOV.

## Résumé français
Douze virements identiques au sens économique sur deux origines TEST distinctes et neuf virements au maximum selon la limite effective de 262 144 octets. Douze blocs contre deux; 25 520 871 contre 4 529 798 octets conservés; chaque reçu est rétabli une seule fois. Le milliard d'atomes est conservé. Les 2 204 composantes authentiques concordent et les 2 204 altérations sont refusées. Une correction locale proposée évite l'attente superflue lorsque le prochain virement dépasse la limite d'octets; elle conserve l'ordre FIFO et les règles signées. Aucune qualification de débit soutenu, de garde indépendante, ni de déploiement opérationnel n'en découle.
