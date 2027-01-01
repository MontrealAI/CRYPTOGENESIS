# C03–C05 · Count actual controllers, then test complete service

31 December 2026. [Frozen design](plan.md) · [exact results](results.json) · [separate verifier](verified.json). Hypothetical planning only. Preserve founding validation at 3 of 4. The occupancy screen can reject unsupported resilience claims. It cannot certify who actually controls a vote or order a new draw.

## Exact occupancy bound

Let n be the number of equal votes, q the quorum and L the smaller of n−q and 2q−n−1. Sort controller vote loads in descending order. For any f unavailable or conflicting controllers, availability and a common honest vote in any two quorums hold in the threshold model **if and only if** the largest f loads sum to at most L. Their absence leaves at least q, and any two q-subsets overlap in at least 2q−n. These bounds are tight by deleting the largest groups, or by choosing two q-subsets with precisely the minimum intersection inside their votes. This is necessary quorum arithmetic. Actual agreement still requires the protocol, timely communication, honest signing discipline and a valid handoff.

When 1 ≤ f ≤ L, minimum controller count is f + ceil((n−L)/floor(L/f)). The remaining groups carry at most floor(L/f) votes each. For attainment, divide L as equally as possible among the first f and split n−L into groups no larger than the smallest of those f. Larger f is impossible. Counting identities cannot establish this inequality. Apply the availability test separately to physical dependency clusters. For overlapping dependencies, take the union of their lost seats to avoid double counting.

| n / q | Largest number of lost seats | Minimum real controllers for 1, 2 and 3 arbitrary controller losses |
|---|---:|---|
| 4 / 3 | 1 | 4, impossible, impossible |
| 13 / 9 | 4 | 4, 7, 12 |
| 20 / 14 | 6 | 4, 7, 10 |
| 49 / 33 | 16 | 4, 7, 10 |

At 20/14 with six lost controllers the minimum becomes twenty. The [registry](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/validator_registry.py#L267-L297) limits occupancy by supplied operator and domain labels. The [native handoff](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/native_committee_handoff.py#L112-L145) binds reviewed size and entropy. Leave authenticated selections intact. For two of three witnesses one omission is tolerable, but the single common vote need not be honest under one equivocation. Witnesses attest to an independently checked checkpoint. No change to consensus follows.

## Availability, testimony and recovery

The original 20-seat 10% omission counterexample reproduces exactly. Five independent sites each serving four seats miss 14 votes with probability 8.146%. Twenty separate sites miss with probability 0.238609%. In a second example validation 3/4, witnesses 2/3, archive 1/2 use disjoint sites or nest on the same four sites. At 10% independent site outages, losing *any* service falls from 8.8047244% to 5.23% with nesting, while losing *all* rises from 0.0014644% to 1%. Optimizing only the first metric can favor a severe shared outage. Both claims are exact subset counts.

For epoch length e, random unavailability is 1−(1−p)(1−h)^e. A failed assignment stays down to refresh. Allow one extra arbitrary refusal after random outages. Full coverage must survive targeting any role. Therefore each role must retain one above its threshold beforehand. For validation use the larger of q and n−R+1 when R distinct [scheduled leaders](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/distributed_peer.py#L43-L44) fit before a deadline. This conservative rule protects against any ordering of absences. It is not a measured timeout or latency model. Take the product of binomial success probabilities only for distinct independent roles. Multiply its complement by 1,000/e for a whole-horizon union bound.

Of 48 scenarios eight satisfy the illustrative 0.001 bound. At p=0.1% and h=0.01%, four proposal opportunities, the cheapest omission plan reserves 7/10 voting, 4/7 witnessing, four archives and three standbys, refreshed every ten intervals. Its worst funding commitment is 24×1,000 + 100×(24+9) = 27,300 and its union bound is 0.000125752. The additional one-equivocation witness intersection sensitivity requires 5/8 here and costs 28,400. With a full proposer cycle the latter cost falls to 28,370 using 9/13, 5/8 and four archives refreshed every 100 intervals, with a higher bound of 0.000850411. Neither higher-cost alternative is a new founding condition. The [governed limit](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/ledger.py#L38-L45) is 13, while 49 applies to the component TEST profile. Enlarging the search to 49 did not improve these optima.

No tested plan clears the bound at p=1% or 10%. A common 0.001% event per interval consumes a union allowance of 1% by itself. This rules out certification by that bound, without proving a 1% realized failure rate. Charges cover available service, not mere identity. This optimistic model requires pre-funded performance, ability to refresh all assignments, authentic replicas, one bounded recovery per epoch, an externally justified leader deadline and confirmed distinct operators. Longer restoration, more incidents, withheld data, uncertain cost or shared beneficial control require new terms. No independent field evidence is inferred. Do not add these costs to the separate cover study.

## Reproduce

From this directory, set ROOT to the original clean e182f87 checkout. Use Python 3.12 with assertions enabled.

```sh
python3 -B plan.py | cmp - results.json
python3 -B verify.py | cmp - verified.json
PYTHONPATH="$ROOT" python3 -B recovery.py | cmp - recovery.json
```

The verifier tests 560 (size, threshold, controller count) combinations by enumerating integer partitions. A separate recurrence tests 136,080 conditional candidate rows and preserves all minimum-cost ties. The same marginal bound excludes 24 common-event scenarios directly.

## Additional C05 recovery comparison

[Thirty source-bound checks](recovery.json) use the exact [R4 checkpoint experiment](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/tokenogenesis/assurance.py#L88-L141) and independently recompute each selected cost and assignment. The unrestricted conventional schedule enumeration agrees with every choice or refusal. Original dedicated service costs 80.95 in expectation and needs 83 funded. Portable evidence with fallback costs 73.55 and needs 87. When witness loss also coincides with a northern outage or operator A leaving, its worst liability rises to 89 or 90, respectively. With both dependencies included, 87 buys dedicated service instead. At 105 portable service qualifies with 79.95 expected cost and 90 worst case. Three controllers leaving defeats both options at every tested budget. This is hypothetical service procurement. It cannot waive [checkpoint authentication](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/history.py#L144-L176) or [witnessed reconstruction](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/guardian_recovery.py#L44-L75).

**Conclusion.** Vérifier qui contrôle réellement chaque siège et quels services dépendent du même site. Maintenir le quorum fondateur actuel. Dans le modèle de reprise, si les témoins et les fournisseurs risquent de tomber en panne ensemble, le financement maximal du service avec preuve réutilisable passe de 87 à 90. Avec seulement 87 unités, privilégier la vérification dédiée. Il reste à établir les coûts réels et l’indépendance opérationnelle.
