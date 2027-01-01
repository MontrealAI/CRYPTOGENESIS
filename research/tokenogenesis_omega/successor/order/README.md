# F02 · Who gets the first block?

31 December 2026 · Historical [F02](https://github.com/MontrealAI/CRYPTOGENESIS/blob/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega/register.csv) remains NOT RUN for the original study. Successor native transfer-order behavior tested. **HOLD** for field generalization, coalition-proof pricing or policy change. Keep fixed-fee service. For prearranged equivalent recurring appointments with a fixed roster, rotating triplets are the simplest equal-access option. Use neither membership payments nor a live priority auction on this evidence.

## Actual signed effects

The standard [TransferQueue](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/live_admission.py#L122-L152) admits signed, current-nonce transfers and orders by envelope ID. The actual [LivePeer selector](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/live_admission.py#L359-L426) fills an eligible transfer batch in that order within count, byte and time constraints. [Ledger batch checks](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/ledger.py#L656-L684) constrain type, actor, count and resources. [Native payment validation](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/ledger.py#L1338-L1370) requires the exact profile fee. Proposer order and participant fee choice are distinct questions. This study exercises ordinary transfers, excluding compute, governance and other profiles.

On one machine, three of four native dual-family TEST validators certified 12 blocks of three transfers. The intake journal received 36 authorized transfers and acknowledged 36 identical retries. It refused twelve separately signed fee deviations from 3 to 2 or 4. The latter two observations are producer evidence. The public seals establish only accepted effects. Total principal 180 and fees 108 within supply 720. Every sender settled once per burst. Each burst filled two blocks. Under the six identical candidate sets the inherited ID selector, FIFO by fixture arrival, and alternating appointment previews gave these first-block counts for accounts 0…5.

| Selection | First-block counts | Largest difference | Small transfers early |
|---|---|---:|---:|
| Native ID | 3, 4, 1, 3, 1, 6 | 5 | 7/12 |
| Admission FIFO | 6, 6, 6, 0, 0, 0 | 6 | 12/12 |
| Rotation | 3, 3, 3, 3, 3, 3 | 0 | 6/12 |

The three matched options were prepared on each burst. Only one first block was signed each time, cycling through these selectors twice. The second block used the live selector with the remaining three. The fixture calls the unmodified native queue, live selection function with local context, authenticated proposal checks, standard ledger, certificate verifier and durable Store. It does not run four networked peer processes. ID priority is predictable from the eligible set after admission, without an arrival guarantee. FIFO always favored the two smallest customers here by construction. Rotation minimizes the largest selection disparity since zero is a lower bound. Rotation presupposes exogenous fixed eligibility, full attendance and recurring equal capacity, and may misallocate urgent jobs. No probabilistic inference about ID fairness follows from six bursts.

Across these six observations, the median elapsed times from completing intake to a verified local first and second commit were 10.440 and 27.206 seconds. They include local work, competing processes and alternative previews before the first commit. The second includes the first and its persistence. These are descriptive, not production latency, throughput or a paired speed comparison. Canonical seals total 5,295,549 bytes, distinct from network traffic. The fixed fee represents 300%, 75% or 30% of principal for amounts 1, 4 or 10 even though resource use is nearly equal. The optional cost sensitivity charges each block per million bytes of archived seal, excluding all other overhead. At 18 or 20 nominal units per million bytes the nine units received cover the storage proxy. At 22 every block has a deficit. At that price an integer charge of 4 per transfer covers the proxy but worsens small-payment access. No empirical cost or authority to change tariffs.

## Timing, incentives and distribution

[Predeclared plan](plan.md) · [additional utility design](market.md) · [paired mechanism and proof](paired.md). See [game.json](game.json) for all rows. The following 64 additional six-burst matrices reuse the observed eligibility masks. They are fresh preference cases, not additional histories. Each participant values earlier settlement at 0–15 incremental utility units. Fees and principal on the common mandatory service cancel between comparisons. Optional priority charges are separate hypothetical transfers. The informed ceiling enumerates each feasible triplet. The prior [48-batch VCG study](https://github.com/MontrealAI/CRYPTOGENESIS/blob/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega/batch.md) used expiring work, varied resource use and a different utility definition. Its 870 versus 1,001 and 68/552 results remain separate.

| Policy | Modeled priority welfare | Gap to unrestricted ceiling | Largest case gap |
|---|---:|---:|---:|
| Native ID masks | 10,008 | 3,199 | 108 |
| FIFO | 9,692 | 3,515 | 166 |
| Rotation | 9,702 | 3,505 | 90 |
| Paired appointments | 10,696 | 2,511 | 77 |
| Informed unconstrained | 13,207 | 0 | 0 |

Given two committed bursts and exactly one first slot per participant, maximize the sum of second-burst values plus three first-minus-second differences. The largest three differences attain the exact constrained bound, verified against all 20 triplets. The gain of 994 over rotation assumes truthful information and no extra overhead. FIFO beats pairing 2,727 to 1,724 in the small-customer preference regime. Unpriced rotation can rationally win if information cost is high.

At a fourth-price auction for three identical first slots, a customer's threshold is the third-highest other report. Truth is weakly dominant for that customer given fixed membership and no resale, credit constraint or delayed participation. In the matched cases no individual can profit over truth. Yet 862 of 5,760 customer pairs can jointly gain, maximum 7. Pay-as-bid instead has profitable changes in 698/2,304 individual and 3,061/5,760 pair cases, maximum 15 and 29. These compare best responses to honest reports, not the equilibrium of a pay-as-bid auction. Enumeration checks 36,864 individual and 1,474,560 pair offers for each price rule. A separate threshold computation reproduces every maximum. Initially that checker ignored roster tie-breaking at a forced zero bid for a nonwinner. For values [12,14,1,2,0,0] and members 2,3 it predicted own-bid gain 2 instead of 1. It now counts all zero-bid roster members. No mechanism, input, target or primary observation changed.

[Paired pricing](paired.json) retains equal counts. After 282 modeled charges, aggregate customer utility is 10,414. Of 1,152 participant windows, 291 gain, 110 lose and 751 tie relative to unpriced rotation. No single participant benefits from deviating. Of 2,880 pairs, 192 may gain up to 6. That is a different two-burst information game. It cannot be ranked by comparing raw pair counts with a single-burst game. No real pricing, escrow, credit, advance bidding or payment authority was installed.

If a sequencer could change priority outside an enforceable allocation, a delayed participant would pay at most its early benefit, up to 15 in this model. With an unobserved private side receipt s and expected accountability cost c, preferring a customer is individually profitable when s exceeds c, assuming no other payoff change. Omitting one on-time service loses at most 15, an entire first batch at most 45. There is no separately modeled proposer income from raising a signed fee here. No local proof establishes a complete globally observed intake list, real side-payment opportunities, fair inclusion under strategic censorship, cross-contract MEV resistance or a live estimate of delay risk. No external or strategic network operation was attempted.

## Replay

Set ORDER to this absolute research folder, ROOT to the pinned clean source, PROOFS to the absolute folder containing chain/genesis.json, and PY to a Python 3.12 interpreter with the same upstream dependencies as the original native qualification (OpenSSL 3.5+, libsodium, Wasmtime 51.0.0). Keep output outside ROOT.

```sh
set -eu
cd "$ROOT"
test "$(git rev-parse HEAD)" = e182f87cda44834c68e74d972fd1a9135703f575
(cd "$PROOFS" && sha256sum -c "$ORDER/chain.sha256")
export PYTHONPATH="$ROOT"
OUT=$(mktemp -d)
"$PY" -B "$ORDER/replay.py" "$PROOFS/chain" "$ORDER/observed.json" > "$OUT/replayed.json"
cmp "$OUT/replayed.json" "$ORDER/replayed.json"
for study in economy paired; do
    "$PY" -B "$ORDER/$study.py" "$ORDER/observed.json" > "$OUT/$study.json"
done
cmp "$OUT/economy.json" "$ORDER/game.json"
cmp "$OUT/paired.json" "$ORDER/paired.json"
"$PY" -B "$ORDER/summary.py" "$ORDER" > "$OUT/summary.json"
cmp "$OUT/summary.json" "$ORDER/summary.json"
# Optional fresh TEST in an empty directory. New keys, ordering, times and preferences differ.
"$PY" -B "$ORDER/produce.py" "$OUT/chain" > "$OUT/observed.json"
"$PY" -B "$ORDER/replay.py" "$OUT/chain" "$OUT/observed.json" > "$OUT/new-replay.json"
```

The public [history manifest](chain.sha256) covers genesis and twelve seals held in the research archive. Replay verifies signatures, finality and account effects through [NativeHistory](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/native_history.py#L72-L151) plus independent ordering and accounting. The verifier never imports the producer. Paper design commitments SHA-256 are 0393b4d12870f842f5c7f413b99953319dcca535186ec43170d8897ec90138da for plan.md, 1ffa228b7eb592baaeb00932db4f5ed43ff52f2161e5080622761560645a0878 for market.md and 060575a59654ef74f49ee23dd5492000c52dcff2a3bea6027290cb37e30b1b7f for paired.md. These are local study records, not externally timestamped commitments.

## Résultat pour le fondateur

Les 36 virements ont été réglés une seule fois dans 12 blocs d’essai certifiés. Les 108 TEST de frais restent compris dans les 720 TEST. Le tarif fixe de 3 unités représente 300 % d’un petit virement de 1 unité. La rotation garantit trois passages prioritaires à chacun des six usagers, si leur admissibilité et leur présence sont fixes. Les rendez-vous jumelés augmentent le surplus de priorité de 9 702 à 10 696 unités simulées, mais 110 des 1 152 observations individuelles sont défavorables après tarification. Conserver la solution simple comme référence. L’essai local ne démontre ni l’équité sur un réseau ouvert ni la résistance à la collusion.
