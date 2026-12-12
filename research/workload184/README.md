# Proof of SOVEREIGN superiority Ω · evidence register for #184

**The installed TEST candidate cut CPU by 41.65% and loopback traffic by 46.59% across four matched SOVEREIGN runs.** It also used more CPU than private Ethereum L1. In the same scheduled workload, SOVEREIGN produced verified balances much sooner. Neither a maximum sustained rate nor security parity was established. All peak-capacity verdicts remain **NOT COMPARABLE**.

[W1 protocol](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653932265) · [192-validator scorecard and operator economics](SCORECARD.md) · [Full measurements](evidence/measurements.json) · [Matched outcomes](evidence/matched.json) · [Checksums](SHA256SUMS) · [Replay and repeat](REPRODUCE.md)

## What users received

Each of three configurations completed the same 128 measured native payments, four funded Jobs through payout and four separate worker-authorized refunds across four seeds. Eight warm-up transfers were excluded from the outcome count. Each configuration executed 164 workload actions. Ethereum additionally deployed four contracts. No rejected, unresolved, duplicate or incorrect outcome appeared. All escrow returned to zero. The four Ethereum runs are used once, each matched against both SOVEREIGN builds.

| Scheduled offer to verified outcome, seconds | Stock SOVEREIGN p95 / p99 | Candidate p95 / p99 | Private L1 p95 / p99 | Candidate vs L1 capacity |
|---|---:|---:|---:|---|
| Local, alternating recipients, n=48 | 7.36 / 8.10 | 4.75 / 4.98 | 176.34 / 178.31 | NOT COMPARABLE |
| Concentrated recipient, n=48 | 13.52 / 14.53 | 8.45 / 8.78 | 190.22 / 192.16 | NOT COMPARABLE |
| Burst, n=32 | 24.16 / 24.64 | 17.92 / 17.96 | 188.35 / 188.35 | NOT COMPARABLE |
| All payments, n=128 | 21.15 / 24.16 | 15.41 / 17.92 | 188.35 / 191.16 | NOT COMPARABLE |
| Funded, accepted and paid, n=4 | 23.97 / 23.97 | 16.50 / 16.50 | 200.55 / 200.55 | NOT COMPARABLE |
| Funded, cancelled and returned, n=4 | 12.97 / 12.97 | 5.22 / 5.22 | 186.76 / 186.76 | NOT COMPARABLE |
| Cross-pool, rollup or cross-domain | No paired run | No paired run | No equivalent route | NOT COMPARABLE |

The same capacity disposition applies to the stock build. The local and hot windows used one ledger. The fixed order carries queue delay into the concentrated phase, so that phase cannot isolate the effect of a hot recipient. Small-sample nearest-rank p99 is often the maximum. The four Job observations do not estimate a population tail. Warm-ups, intermediate steps and refunds never count as paid work. The two queues differ. SOVEREIGN serialized work before admission and Ethereum pipelined submissions across checkpoint waits.

| Paid Job clock, seconds | Stock | Candidate | Private L1 |
|---|---:|---:|---:|
| Median scheduled offer to verified payout | 22.1721 | 15.5462 | 185.6355 |
| Median funding dispatch start to verified payout | 7.0034 | 6.4588 | 185.6229 |
| Median dispatch to payout less measured work and acceptance | 7.0033 | 6.4586 | 185.6224 |
| Range of scheduled completion | 19.55–23.97 | 13.95–16.50 | 147.19–200.55 |

The last timing includes client authorization, admission, chain waits and final readback. It excludes the controlled sort and acceptance computation. See [the exact equivalence boundary](EQUIVALENCE.md) for role, evidence, accounting and cancellation checks. AGIJobManager v1.20.2 uses different bonds, token, votes and payout rules. W1 used a [matched escrow fixture](Escrow184.sol) for the two equivalent paths. Native amounts were integer TEST units and valueless wei. Gas exceeded the gross 20 wei worker payout. Equal principal after fee adjustment conveys no fee-affordability or income result.

## Costs and adverse results

| Four seeds, including drain | Stock | Candidate | Private L1 |
|---|---:|---:|---:|
| CPU-s | 464.02 | 270.74 | 149.35 |
| Verified paid outcomes / CPU-hour | 1,024 | 1,755 | 3,182 |
| Measured wall seconds | 235.42 | 207.94 | 344.78 |
| Measured paid outcomes / elapsed second | 0.561 | 0.635 | 0.383 |
| Loopback TX MiB | 3,104.92 | 1,658.36 | 58.31 |
| Peak aggregate sampled RSS MiB | 318.7 | 312.7 | 492.1 |
| Net node-directory growth MiB | 734.90 | 734.96 | 9.09 |
| Non-warm-up journeys still outstanding after last offer | 13 | 7 | 136 |
| Finished more than 256 s after scheduled offer | 0 | 0 | 0 |

Each denominator charges the controller, signing and in-window verification, warmups and refund paths against 132 paid outcomes in total (128 transfers and four Jobs). Ethereum includes deployment. No external relay in these single-domain runs. CPU is the process tick delta over four live validators plus the native controller, or EL, CL, VC and Ethereum driver. The idle launcher, host services, initial setup and separate archival replay are outside those totals. The native reader verified every seal during service. Adding separate cold replay increases native CPU to 467.47 and 274.90 seconds respectively. Recovery and observer-loss probes are reported separately. No independently metered full-site costs.

Each stack ran in its own loopback namespace on the same shared Linux host with four allowed logical CPUs each, 0–3 for native, 4–7 for Ethereum. Some windows overlapped. Loopback counts Linux namespace TX once. Memory sampling sums process RSS every 100 ms and can count shared pages more than once. Storage is logical file size change, measured on memory-backed local storage, excluding exported evidence. Four fresh native directories and one continuous Ethereum directory have different retention behavior. CPU limits, offered data and nominal workload schedules were matched. Run lifetimes, startup, deployment, queue discipline, persistent state and finality cycles differ. Ethereum overlapped four seeds on one chain. It was not rerun after each native build. Treat all inter-system comparisons as observations within this screen.

The [combined peer reads](PERFORMANCE.md) reduced paired CPU by 39.56–44.15%, median 41.37%. Paired TX fell 46.18–47.56%, median 46.30%. Total wall time fell 11.67%. Storage growth increased 0.0084%. Median keyless replay time rose from 0.778 to 1.079 seconds. The same stock reader successfully verified both builds. With host contention and four observations, the timing difference is unresolved. No recovery advantage is claimed.

| Payment p99 by seed, seconds | w1a9 | w1b7 | w1c5 | w1d3 |
|---|---:|---:|---:|---:|
| Stock | 24.16 | 24.64 | 22.21 | 20.75 |
| Candidate | 17.96 | 17.92 | 16.23 | 15.91 |
| Private L1 | 192.16 | 158.34 | 168.32 | 178.31 |
| Separate native payment-only pairs | 5.57 | 5.07 | 5.13 | 5.16 |

**What stopped the capacity claim.** Before the burst at 26 seconds, stock had 9/9/8/8 outstanding offers and the candidate 6/7/6/6. Both started with one outstanding at 2 seconds. The serial path fell behind at 1/s. Ethereum had 26 awaiting finality in each repeat at 26 seconds. That is shorter than its checkpoint cycle and cannot establish congestion. The predeclared sustained ladder, four-cycle plateaus and balanced system order were not completed. No inference about Ethereum's peak is justified. A WIN or LOSS needs resolved capacity limits, ≥10% paired median separation and consistent direction across repeats. A TIE requires all resolved differences within 10%. Neither faster observed finality nor lower observed CPU alone settles that question.

### Follow-up W1-B · two independent senders

The [prospective follow-up](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7654267685) enabled the existing two-transfer genesis policy on the same candidate wheel and paired the same adjacent, distinct-sender requests once both were due. No clock reset. Four fresh TEST histories each certified 34 transfers in 17 blocks, including two warm-ups. All 68 certificates replayed with both signature families. **At 2, 14 and 26 seconds exactly two offers were outstanding in every repeat.** All burst work cleared by 31.57 seconds. Across 128 measured transfers p95/p99 were 5.07/5.57 seconds. Total 147.96 CPU-s, 852.28 MiB TX, 306.76 MiB peak RSS, 413.83 MiB net directory growth. The first sender waits for the second. This is a short payment-only diagnostic with a different batch policy, no Jobs, no sustained test and no paired L1 arm. **NOT COMPARABLE for capacity.** The next bottleneck is a full round per distinct-sender batch and the single-controller wait for each certificate. Test queued multi-sender admission under sustained load and repeat recovery with the same batch profile before changing defaults.

## Finality, recovery and reproduction

- **SOVEREIGN.** Four validator processes, one administrator, one host, three required approvals, mutual TLS, ML-DSA and SLH-DSA on the sustained TEST path. The controller required all peers to report the same certified tip. A second verifier reconciled signed bodies, balances, fees, Job state and total supply. No default runtime change.
- **Ethereum.** Geth 1.17.11, Lighthouse 8.3.3, one EL/CL/VC stack, one host and administrator, 64 BLS validator identities, ECDSA user signatures, zero external peers. Private chain 184184 with 2 s slots and 32 slots per epoch. Finalized EL height 64 agreed with Lighthouse before load. The last measured transaction was covered at 256. Separate code rechecked 193 linked execution headers, 168 signed transactions, both trie roots per block, 88 sets of nine balance proofs and eight terminal Job storage reads. [Client pins and assumptions](ETHEREUM.md). The saved transcript cannot independently certify Casper votes or unsigned clocks.
- **Fault controls.** An interrupted proposer with 20 TEST locked recovered its funded state in 0.492 s stock and 0.424 s candidate. Both then certified one refund and refused duplication. Six interrupted public observers recovered all 41 blocks, including cuts during open escrow, in 0.972–2.483 s. Local state was retained. A clean restart of the entire Ethereum stack produced a higher verified head in 6.916 s, a higher checkpoint in 52.931 s and finality covering a newly proposed block in 180.928 s. Different faults prevent ranking. Neither test establishes independent backup or site loss recovery.
- **Adverse setup.** The first private network lacked the required deposit block filename. A second proved startup and was stopped before measurement to keep all clients in one isolated namespace. Fresh network three passed finality. The first driver stopped before submission because state at height zero had been pruned. The driver now checks the genesis allocation file against the pinned network and verifies opening and terminal balance proofs. The workload ran once after correction. Initial refusal log hashes were `38d78357f29b10de061fa3214eaa2a8d95a762500fe7bd9b294fdf87918b5fe6` and `8a7ec194f3d91de4feb714bd16e64f77e852bfc5e685f0606dbd88e73df57254`.
- **Readback.** A separate reader retrieved [the public W1 commit](https://github.com/MontrealAI/CRYPTOGENESIS/commit/7ff2aa2e855d64d684f04d153d5cd5edee211284), verified all 328 native certificates and the Ethereum transcript, and regenerated the eight pairings byte-for-byte with the stock reader. The same administrator controlled both sides. The [observer record](evidence/observer-recovery.json) and [pairing report](evidence/matched.json) contain public commitments only.

C$0 incremental spend. Disposable TEST only. No public-network load, operator activation, change to frozen documents, incumbent services, active 100-validator pair, protected successor, financial decisions or independent 10,000-active TEST launch minimum.
