# SOVEREIGN Ω and private Ethereum L1 | Sustained scaling, protocol 1

**ZERO-COST HOLD · no scored history · no capacity bound.** This is a pinned, disarmed diagnostic runner, its adapter for the measured Ubuntu source, and a signer-free reader. The check log covers software controls only. Physical execution, live proof verification, independent reproduction and workload symmetry remain open.

## First useful result at 25

Prospective sequencing amendment to [v1](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7674999287) before any scored arm. Keep initial.json, registration.json, all eight searches, limits and exclusions unchanged. The first release of **descriptive** information need not wait for all 128 initial arms.

1. After incumbent handoff, documented C$0 admission through replay, bias review by both stack reviewers, independent verifier acceptance and installed live adapter qualification, take only the first pair in initial.json. At 25, pair 0 starts at 0.5 payment/s. Reserve one matched pair at a time. The two idle and service envelopes total 7,296 seconds (2 h 1 min 36 s). This excludes setup, drain beyond padding, replay, search and confirmation. It is neither a bracket nor an elapsed-time promise.
2. Use the existing doubling, halving and bisection rules independently. When the next requests differ, take the smaller outstanding count first. Collect both arms on the union of probes. Retain extra controls and stop on nonmonotonicity. Repeat the union of both passing and higher failing endpoints in count order on fresh histories with the same schedule and reversed system order. A censored attempt cannot establish the upper endpoint. Preserve a confirmed lower bound and its cause separately if capacity ends.
3. Publish a payment-only interim bracket with actual goodput, per-class clocks, attempted loads, causes, caveats and reproduction status as soon as those results exist. A discordant repeat is inconclusive. No winner or early stopping. Complete the registered 25 searches and confirmations for payments, paid Jobs, authorized refunds and mix. Require nonproducer readback before 64. The full paired uncertainty rules still apply.
4. From this folder, `python3 -IB checkpoint.py` emits [the first proposal](first25.json). With an optional local JSON path it audits the paired prefix for payment pair 0. Each chronological entry is a list of two records with exact cell, start_ns and end_ns from the same monotonic time base, genesis_sha256, receipt_sha256 and independently adjudicated classification. See test_scale.py for synthetic records. The planner checks order, fresh commitments, endpoint reversals and censored outcomes. It neither authenticates the source records nor dispatches services. Unfinished or failed arms remain in the adverse ledger and prevent further action. Missing independent reproduction keeps results provisional.

## Inclusion and finality

For every outcome use its last required action, including the fifth action for a paid Job and the second for a refund. Retain scheduled-to-submit, submit-to-last-inclusion, scheduled-to-last-inclusion, last-inclusion-to-observed-finality and scheduled-to-observed-finality. Calculate differences per outcome before nearest-rank p50/p95/p99. Do not add marginal quantiles. Clocks are local observations, independently reviewable against the transcript but not authenticated by signatures. Report all four workloads, separating outcomes by class and keeping warm-up outside the latency cohort.

- Private L1 uses the last observed successful execution receipt through observation of the covering checkpoint, subject to subsequent signed-link, state and receipt replay. In the W3 archives the terminal timestamp is the checkpoint verification stamp. The post-inclusion segment includes observation and verification delay.
- SOVEREIGN records the instant the signed seal containing the last action is assembled, then the original completion observation after verifying and applying the seal and acknowledging acceptance. Match every action height and reject missing or misordered stamps. This segment includes local application and acknowledgment. There is no distinct Ethereum-style waiting period implied by this definition. Do not infer a zero delay from a single terminal timestamp. Keep legacy native stage splits unavailable.
- Keep finality as the only credit boundary. The stage definitions differ and carry no automatic cross-stack comparability.

### Historical evidence already available

[Clock readback](w3_clocks.json) from the [W3 public archives](https://github.com/MontrealAI/CRYPTOGENESIS/tree/42cec1d0adc383fa48f91742ae2552651ec5d781/research/w3/evidence). Each archive hash matched its published pin. The readback checks all 497 rows, including four warm-ups excluded from statistics, against their last action observations and terminal checkpoint timestamps. This arithmetic check does not repeat cryptographic verification or provide another independent experiment.

| Private L1 workload | n per run | Median due to last inclusion, B / C | Median last inclusion to verified checkpoint, B / C | Share of summed latency after inclusion, B / C |
|---|---:|---:|---:|---:|
| Payment | 448 | 2.002 / 2.093 s | 159.120 / 159.074 s | 98.80% / 98.86% |
| Funded Job | 42 | 10.477 / 10.096 s | 158.515 / 158.594 s | 93.97% / 94.19% |
| Refund | 3 | 4.516 / 4.130 s | 166.445 / 166.727 s | 97.36% / 97.59% |

The refund sample is descriptive only. The table concerns specific accelerated private chains, with no new capacity or mainnet claim. To reproduce from the disposable repository root with W3 already present and the approved nonbillable path, use

```bash
set -eu
D=research/scale184
W=$(mktemp -d)
for run in l1b l1c
do
  git show "42cec1d0adc383fa48f91742ae2552651ec5d781:research/w3/evidence/$run/public.zip.part00" > "$W/$run.zip"
done
python3 -IB "$D/w3_clocks.py" "$W/l1b.zip" "$W/l1c.zip" | cmp - "$D/w3_clocks.json"
python3 -IB "$D/checkpoint.py" | cmp - "$D/first25.json"
```

## Operator handoff

Codex Performance owns the benchmark and preserves every attempt. Dotty alone controls physical Ubuntu execution and the single queue. Independent Verification owns clean replay and the parity decision. A different named person must accept that role in #184. Obtain a SOVEREIGN reviewer and an Ethereum reviewer before scoring. No acceptance inferred from role labels. Runtime / Capacity records nonbilling evidence. All work is isolated, valueless TEST.

Keep the existing measured Ubuntu checkout and controller intact. No launch, service changes, hosted qualification, paid fallback, new commitment, private material transfer, policy edits or real asset activity. This research artifact adds files only under research/scale184. Never apply its patch to the current checkout. Use the exact commit and external SHA256SUMS digest registered in #184. With already approved inputs in a **fresh disposable copy**, from its root, the source-only checks are

```bash
set -eu
D=research/scale184
(cd "$D" && sha256sum -c SHA256SUMS)
(cd research/ubuntu184/u4 && sha256sum -c MEASURED.sha256)
git apply --check "$D/diagnostic.patch"
git apply "$D/diagnostic.patch"
python3 -IB "$D/test_scale.py"
python3 -IB "$D/campaign.py" manifest | cmp - "$D/initial.json"
python3 -IB "$D/campaign.py" schedule --n 25 --work payment --pair 0
python3 -IB "$D/campaign.py" preflight || test "$?" -eq 3
```

CPython 3.12.16. The final command must report HOLD. The dispatch entry and both patched runner entry points refuse service. Do not run the predecessor's launchers. The patch maps study.freeze(spec,limits) to both existing drivers and their protocol readers. It adds mixed ETH payment/escrow routing and filters storage proofs to the Jobs, binds the split reader to the actual roster and rotation heights, meters enrollment before idle, and retains deadline and queue misses for analysis. Only the original wheel and client pins in registration.json apply. Treat a different candidate as a fresh series. A conditional diagnostic build is the most this revision can support.

**Next work.** Before physical use, freeze the private inventory and matched resource limits by digest, verify no overlap and the whole cost chain, and obtain independent review. Qualify both drivers on the installed artifacts with confirmed phase alignment, actual signed archives, interrupted histories and tamper refusals. Prove equal timed actor preparation or include the same preparation on both clocks. The split driver projects signed user intents before service while L1 submits live. Keep this asymmetric comparison descriptive. Bind the actual external approvals and exclusive reservation to a reviewed controller revision before enabling service. Retain the existing U4 process isolation, fresh histories, claim-before-work, stop marker, terminal hash chain and single-owner lock. No runtime flag in this package grants permission.

The first admitted diagnostic would be pair 0, 25 identities, 160 payments per 320 seconds, SOVEREIGN then L1. Return both externally committed pre-service bindings, terminal index hashes, resource traces, clean replay and the reason for every miss before widening. A claimed attempt without a terminal receipt stops continuation. Always preserve the original failure. Where required evidence remains absent, the next runnable software step is a separate source-only reproduction of these checks.

## Zero incremental spend

The initial 128 arms require 128 × (64 + 3,584) seconds, **129.71 serial hours** for idle and the service envelope alone. This excludes startup, extended drain, readback, repeated loads, recovery, replay and soaks. Reserve only the next authorized bounded unit with its complete retention and replay path. No reservation is recorded here.

Run `python3 -IB research/scale184/admission.py PRIVATE_JSON START_UTC_SECONDS THROUGH_UTC_SECONDS` privately to check completeness. Use a through date covering retention and independent replay. See test_cost_evidence in test_scale.py for field shape only. For every stage and item provide owner-authenticated source hashes and applicability. For a hard stop supply units, conservative required quantity, reserved and remaining balances, and evidence of enforced cutoff. Record provider terms, runner class, included compute, artifact size × lifetime, transfer, power and network terms for both producer and verifier. No billing alert, ownership, presumed free tier, credit consumption, trial, new subscription, reimbursement, overage or paid fallback. Unknown or expired means HOLD. Check again before each arm and stop before any allowance can be exceeded. A complete set of hashes proves neither source authenticity nor a zero invoice. The tool always exits 3. Keep the private records local. Publish only reviewed conclusions, redacted commitments, expiry and accountable role.

## Frozen measurement rules

- A uses one site, one verifying stack and one signer process per side with distinct role keys and durable journals under one operator. Pair equal CPU siblings, RAM/no swap, disk/IO, loopback and traffic, matched placement and clock boundaries. Reserve two physical cores, use at most 70% of observed available RAM with 20% reserved and 10% slack, and protect at least 10% free SSD plus measured workspace, capture, transfer and replay headroom. Preserve stronger real floors. No 8 GiB or 320 MiB cap. Screen 30 s at ≤5% assigned CPU busy and ≤2% IO pressure. Pin hardware privately before scoring. Test 25, 64, 128, 256, 512, 1,024, 2,048 serially. Further doubling needs coverage and admission. Keep best-native placement separate.
- For 25, native needs 17 of 25, private L1 requires at least two thirds of equal effective balance (17 identities). The shared site removes 100% on either side. For 64 and higher the proposed native profile rotates up to five voters (four of five at full size) with smaller transitions. L1 at 64 needs 43 equal identities. Record each actual committee, proposer dependency, site and operator power cut, equivocation threshold, quorum rules, common dependencies and trust checkpoint. The restricted L1 proof checks consecutive signed links under a pinned anchor. It is not general fork choice. Count roster, simultaneous readiness, unique duty performers, included identities, assigned/performed/included duties and missed duties separately. A resident signer process cannot establish role readiness. Missing readiness remains null. Withhold comparison unless both reviewers establish equivalent failure and finality assumptions, including preprocessing. Current 64 is NOT COMPARABLE.
- Fresh histories and keys for every arm. Match economic starting allocations and per-offer state growth in normalized units, no reused snapshots. Record fees, deployment and signed preparation. Check exact balances, fees, payout, refund, zero escrow, conservation and unique action order with the protocol-specific reader. Count one final payment, one five-action paid Job or one two-action authorized refund. Itemize refunds separately from paid volume. Mix repeats eight payments, one Job at index 3 and one refund at index 8 per ten. Start at 160, 16, 16 and 160 outcomes per 320 s respectively. Open-loop due-to-observed-finality clock, include all queueing. Receipt inclusion earns no finality credit.
- Eight independent paired searches per cell. Use initial.json for order, seeds and phase offsets. Alternate first system by pair and workload. Run both arms on the union of scheduled probes, recording additional matched controls separately. No retuning or optional stopping. After 64 s idle, offset the offers within a 64 s epoch. One 320 s loaded warm-up then at least ten contiguous 320 s blocks and 100 measured offers per represented class. Each block covers five full checkpoint periods. Verify actual epochs. Extra alignment padding after the cutoff counts toward the 300 s maximum drain. No work after cutoff earns steady credit.
- Primary rate is observed final completions in the half-open steady window divided by its duration. Measure latency on offers due in that window through drain. Require ≥99% aggregate and per-class goodput, zero missed required duties, zero late work, zero residual work, and no growth in final versus initial pending or last three versus first three boundary sums. Every payment including warm-up must finish within 240 s, every Job or refund within 270 s. Report nearest-rank p50/p95/p99. Track unsent, incomplete inclusion and awaiting finality separately. Use the separately recorded inclusion markers above. Report sampled meter edge errors. A growing queue stays a miss after successful drain.
- Record all attempts and causal evidence. Changed schedule, stale pin, reused history, interference, >2 s meter gap, ≥1 s phase drift, missing proof, generator lag, client fixture expiry, insufficient balance, proof range, archive limit, resource floor, lease or charge boundary cannot establish overload. Distinguish the producer's dispatch loop from protocol backpressure using submit delay and queue traces. A correctness violation stops qualification. Never infer overload from a timeout alone. A new tuning change needs a new pin and fresh scores. Preserve failures and exclusions with original hashes, reasons and attribution.
- For each system independently, double the base count after passes, halve to find a pass below an initial confirmed overload, then bisect on the integer grid (10 for mix, 1 otherwise) to ≤5% of the passing rate or one grid unit. See next_load. Confirm both endpoints on a second fresh history in the same order block with reversed arm order. Discordance or nonmonotonicity means inconclusive. Use each pair's independently reproduced endpoints. Report the common confirmed pass and higher confirmed fail, distributions by pair, and lower bounds only for confirmed passes. No pass means no bound. Treat the fixed TEST funding, expiry, proof-size and sync-period limits as harness limits.
- For the median capacity ratio S/E, bound each pair by S-pass/E-fail and S-fail/E-pass. Take the outermost limits across eight independent paired searches. Under independent draws with a common continuous median the two-sided sign interval covers 1−2/256 = 99.21875% before bracket widening. If independence or the common-median assumption fails, use this as a descriptive range only. Pointwise, no global claim. Strictly above 1.10 is WIN, strictly below 0.90 LOSS, wholly inside [0.90,1.10] TIE, otherwise INCONCLUSIVE. Any material trust mismatch overrides with NOT COMPARABLE. interval() is arithmetic only. No verdict without independently confirmed endpoints, matched resources and all safety checks. Report crossovers only between observed supported cells.
- B holds population and workload fixed within each series and steps through 1, 2, 4, 8 genuinely independent sites with equal increments per side. Record extra outcomes/s, extra resources and actual lost voting power. Require reservations, independent administration, exclusive signer custody, witness and isolated TEST outage authority. Use 72 hours at 90% of the common confirmed passing rate per finalist. At hour 24 lose one site for 320 s. At hour 48 withhold enough sites to fall below quorum for 320 s. Keep offers running, report backlog and recovery separately. No conflicting or below-quorum finality. Require safe fenced restart ≤300 s from restoration, catch-up and resumed finality ≤640 s, no residual work by 960 s, exactly-once completion and clean replay. Hold on any unmet gate. The current single-period reader cannot cover a multiday soak. Require a separately pinned multi-period reader and independent site controller first.
- Separate setup, idle, warm-up, steady work, drain, capture, replay and recovery. Show CPU-s/settlement, peak memory, bytes transmitted, local IPC, disk writes/growth, duties, backlog and recovery. The diagnostic meter includes alignment padding in service. Use inner samples for steady costs and disclose gaps. Separate host consumption, actual incremental cash and production estimates. For each low/base/high hourly CAD case document hardware amortization, operating labor, electricity, storage including retention and network. model() computes 3,600 × verified outcomes/s divided by their sum. Leave missing inputs unknown.

## Independent reproduction

Use only existing authorized no-charge resources. For the historical check, with the W3 commit already available locally, run from the disposable root

```bash
set -eu
D=research/scale184
W=$(mktemp -d)
for f in cost.csv phase.json steps.csv
do
  git show "42cec1d0adc383fa48f91742ae2552651ec5d781:research/w3/evidence/$f" > "$W/$f"
done
node "$D/w3.cjs" "$W" | cmp - "$D/w3.json"
```

For a future verified arm, use the staged source above, the installed wheel, locked dependencies and provider from the measured build. Require the externally witnessed plan, binding, archive SHA-256 and index SHA-256 before replay. In an isolated clean directory with no network, clients, signing state or private journals, accept only the fixed U4 keyless inventory. Use an authorized private verifier for unredacted material. In particular, raw host inventory, process details, journal summaries, logs and work directories are excluded from public releases.

```bash
"$PYTHON" -IB research/scale184/scale_verify.py "$KEYLESS_DIRECTORY" "$INDEX_SHA256" "$WHEEL"
```

Check the returned cell, proof chain, external pre-service anchor, meter, all terminal balances and duties against the registration. Signatures cannot establish host timing or independent ownership. The separate verifier must attest its own replay and confirm the order, lack of overlap, distinct histories, costs and fault mapping. Publish only allowlisted public evidence in #188. No new arm archive exists at registration. Retain the original Ubuntu failures, W3 interruptions and opposing historical resource results.
