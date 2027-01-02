# COMMITTEE Ω — identities are not independent economic actors

The earlier exact hypergeometric committee sizing study assumes known independent eligible seats and explicitly separates safety and liveness exposures. This complementary study asks what changes if one actor controls multiple validator identities. It uses one million hypothetical identities, equal-sized ownership groups ranging from one million owners to only 100 owners, and uniformly samples 20, 64, or 128 distinct identities. In the intentionally conditional game, after selection an attacker can purchase control of any entire selected ownership group for one unit of modeled cost, with no pre-existing malicious seats. The least number of owners to reach either conflicting quorum overlap or blocking exposure is computed by ordering group occupancy. This is a comparison of a hypothetical cost structure, not a prediction of actual attacks, actual bribes or adversary control.

The 15 paired configurations ran 180,000 deterministic seeded draws, and exact collision and mean distinct-group arithmetic checked against simulation. An independent NumPy multivariate hypergeometric implementation using a fresh seed repeated four key cases over 24,000 more draws. A small finite population enumeration checked the collision formula exactly. Initial floating-point equality was corrected to exact rational arithmetic; no underlying sample assumptions changed.

| Hypothetical independent groups (out of 1M identities) | Committee | Average distinct groups (exact expectation) | Average minimum extra owners for conflict exposure | Average minimum extra owners for blocking exposure |
|---:|---:|---:|---:|---:|
| 1,000,000 | 20 | 20.000 | 8.000 | 7.000 |
| 1,000 | 20 | 19.811 | 7.811 | 6.811 |
| 100 | 20 | 18.209 | 6.216 | 5.262 |
| 1,000,000 | 128 | 128.000 | 44.000 | 43.000 |
| 1,000 | 128 | 120.210 | 36.203 | 35.203 |
| 100 | 128 | 72.377 | 13.557 | 13.174 |

At 100 equal groups and committee20, the model's 5-owner budget reached the safety-overlap exposure in 26% of sampled committees, and blocking exposure in 57.05%. These are fixture Monte Carlo frequencies under extreme assumed equal group acquisition costs, not actual probabilities against SOVEREIGN Ω. At 100 owners, 128 unique-owner committee seats do not exist; reporting 128 independent actors would be false. One authenticated independent group per seat would preserve the 8/7 or 44/43 distinct-group thresholds if sufficiently many groups actually existed. This is a candidate design constraint to qualify, not a mandatory fixed limit on eligible population, node participation, or unrelated network observers.

Do not equate identities, machines, network providers or pledged funds with independently controlled actors. Investigate authenticated and privacy-preserving independence evidence, shared failure-domain correlation (ownership, host, jurisdiction, custody, software), lawful authority and incentives against identity splitting before constraining selection. Keep useful service rewards tied to actual proven contributions. Do not force an impossible independent-group quota or reduce safety just to maintain a committee size; explicit risk conditions and graceful continued operation under existing lawful authority remain essential. No consensus modification, no genuine field independence, no SOV activation. All 163 operational cases HOLD, C$0.
