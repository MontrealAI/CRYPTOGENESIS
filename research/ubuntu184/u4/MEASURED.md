# Measured deployment · TEST only · #184

Dotty operates the physical Ubuntu 24.04 machine. This isolated study descends from U4 `09f0e9603958e20a34371f11cb862852b8215ec1` and ports the local split implementation at `93365c7ca8cda747bf3548faed537959f737cc09`. It uses the same installed engine as the physical control. It neither joins nor authorizes the hosted ladder. One owner and one site throughout. No connection to real SOV, no independent-site credit, no change to protocol rules.

## One operator launch

Use a fresh, clean checkout at the commit in #184. Confirm the external SHA-256 for MEASURED.sha256 there. Keep the checkout separate from the writable data. Use the existing dedicated SSD, local credentials and reviewed free assets. Preserve the old U4 directory and every failed attempt. No competing physical run.

1. Export APPROVED_SSD_WORKSPACE to a fresh owner-only 0700 directory under the approved SSD. Use an absolute resolved pathname without spaces. Place the two **keyless** U2 snapshots, each with its original index, in u2/sovereign and u2/ethereum there. [Physical predecessor](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7659222920). Never copy keys or journals.
2. Reuse the pinned U4 environment in that root. It needs venv/bin/python (3.12.16), the installed runtime.whl, libcrypto.so.3 and clients/ with Geth, Lighthouse, eth-genesis-state-generator and mainnet.yaml. [Build hashes](plan.json) and [locked dependencies](../../workload184/requirements.txt) apply. The exact wheel from `9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e` has SHA-256 `db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc`. Every installed engine member and all client pins are checked. Use the existing OpenSSL, cgroup v2 accounting and delegation setup.
3. From this directory, under the Ubuntu owner, run the following. Only systemd-run needs local authentication. Keep the machine awake. The service runs unprivileged with private networking and no external endpoints.

```bash
export PYTHON="$APPROVED_SSD_WORKSPACE/venv/bin/python"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$APPROVED_SSD_WORKSPACE/libcrypto.so.3"
sha256sum --check --quiet MEASURED.sha256 &&
  bash check &&
  bash measured all
```

`all` runs pair and then reads serially in one unit. For a separate authorized slot use `bash measured pair` or `bash measured reads`. All use the same workspace lock and service name. Observe with `systemctl status sovereign-u4-measured` and `journalctl -fu sovereign-u4-measured`. Stop with `touch "$APPROVED_SSD_WORKSPACE/STOP"`. No automatic retries. After an orderly boundary, preserve the stop marker separately and repeat the same launch. A claimed arm without a receipt stops the series for review. Never erase a claim to force a retry.

An earlier plan stays on its own source pin. Never switch a running service or reuse a plan directory from another build. Preflight logs and the observed disposition remain under `measured-CASE/preflight-NNN-*`. Expensive host, installation and workspace checks precede the last pressure sample. A sample older than 30 s is logged and taken again under the same lock before the claim. An interrupted preparation can start over only when there is no pending claim, durable claim or canonical run directory. A partial claim, an ambiguous start or a worker record without a terminal receipt is a hard stop. The accepted sample age, arm, host and predecessor are bound in the claim. The child writes its entry marker before starting a workload. Keep every preflight log locally, even for an unstarted arm.

The external source manifest and deterministic schedules bind every arm. The first preflight freezes actual mount, boot, CPU set and memory and disk budgets. The controller reserves two complete physical cores, sets 70% of available memory for each arm, reserves 20% for incumbents, leaves 10% slack, disables swap, and keeps 10% of free SSD as a floor. Workspace demand and that floor drive admission. Ordinary drift within slack does not spend the floor. Control pressure is checked for 30 s before claiming an arm. A failed resource or correctness check stops dispatch. Use observed costs including setup, packaging and cold replay before any new size. Do not treat the seven-day service lease as a performance threshold.

## Read the results

| In order | Verifying stacks | Signer processes | Roles | Scope |
|---|---:|---:|---:|---|
|SOVEREIGN single|1|1|25|25 disjoint dual-key policies and 25 journal files|
|Ethereum private|1 EL + BN|1 VC|25|BLS attestations, proposals, sync duties and direct finalized links|
|SOVEREIGN shared|5|25|25|Five identities depend on each node|
|SOVEREIGN original U2|25|25 integrated|25|One identity depends on each full peer|
|SOVEREIGN loss drill|5 → 4 → 5|25|25 → 20 reachable → 25|One non-proposing node killed at Job settlement|
|SOVEREIGN quorum drill|5 → 3 → 5|25|25 → 15 reachable → 25|Two nodes killed before h3, then restart and signer reconnect|
|U4 status experiment|64|64 integrated|64|Rotating voters, at most five simultaneous seats|

**Pair** has 50 arms. Run 000–023 at one stack per system, then 024–025 as unscored funded outage drills, then 026–049 comparing five with 25. The drills share an eight-second schedule containing one payment, one paid Job and one refund. Arm 024 requires h6 settlement with 20 reachable, missed-duty closure, stale refusal and recovery of the fifth node. Arm 025 requires a halt at h2 with only 15 of 25 reachable, no h3 precommit before recovery, two node restarts, exact retry from a reopened journal and rejection of conflicting and stale requests. Both must converge at h8 with zero escrow. A failed drill stops the pair series. For every pairing use fresh keys, fresh genesis, 64 s idle, a 64 s smoke for each workload and three 256 s repeats reversing the order between repeats. Every pair has the same offer hash and fixed clock. Payments, paid Jobs and refund controls have separate schedules. Report setup, service, drain, evidence capture and cold replay separately. Only a finalized, independently reconciled outcome counts. Refunds receive no paid-throughput credit. Keep misses and failures.

Read the paired observations in `observations.json`. The cutoff rate uses verified completions inside the original offer window. Report backlog both there and after drain. Report p50/p95/p99 from due to final, due to observed inclusion and observed inclusion to final. On the split path, inclusion means local seal persistence. Installation by the surviving replicas and final driver acceptance are separate timestamps. The latter includes any required catch-up. On Ethereum, observe the last execution receipt and the first covering finalized checkpoint independently. Use only end-to-end timing on the original integrated control, which lacks an earlier independent inclusion stamp. Clocks measure local observation delay.

Service and drain costs include CPU, disk reads and writes, filesystem growth and loopback transmit bytes. Show split local IPC payload independently. Setup and readback are included in producer totals. Package, extraction and keyless replay have separate costs. Show absolute peak bytes as well as peak divided by completed outcomes. The quotient is workload-specific and does not measure marginal memory. Retain individual repeats and the actual order, including adverse results.

The original integrated control executes the unchanged U2 peer and verifies the original chain. After service the reader retains its outbox tape and supplements it with votes from the same per-role journals. Capture CPU and disk are charged in readback. Each signature is checked against its original parent and phase. No missing vote is inferred.

SOVEREIGN checks exact 17-of-25 at every full-roster step. Eight missing voters leave the numeric quorum if an eligible proposer can act. Loss of a single common stack removes access for all 25. Ethereum checks two-thirds effective balance links between finalized checkpoints and signed execution ancestry on a private accelerated slot schedule. Losing its single stack also removes all 25. The proof requires all scheduled duties. This is stricter than mere progress. Neither history proves public-network finality. The split driver projects a fixed signed intent sequence in setup. U2 and Ethereum submit live. Report setup and whole-run costs alongside service. Do not infer a general speed ratio or a default.

**Reads** fixes the 64-peer layout, committee, offered 34 payments, 64 s service, 300 s drain and 240 s per-payment deadline. Run widths 1, 8, 8, 1 with one unchanged schedule. Only file reads can overlap. Keep the same PID, role, active status, height, tip, all-peer barrier, outboxes, votes and durable evidence. A pending read is timed separately inside the wait phase, which also includes worker health and sleep. Do not sum overlapping durations. Scheduled to submit uses the instant before intake. Observed inclusion is the first matching seal read after convergence, an upper bound on the underlying inclusion time. Independent verification and completion of evidence collection are separate stamps. These clocks are local observations. Signatures establish the actions and order.

A prefix stays HOLD. Offers missing at 364 s stay in the backlog, even when the last in-flight action eventually finishes. Higher completion from a longer drain earns no credit. Inspect both orders, scheduled-to-submit p99, in-window work, tail latency, CPU per completed outcome and drain duration. The reader recommends eight only if all four histories pass and both orders reduce submission and total p99 without increasing cutoff backlog, drain duration, CPU, read, write or transmit bytes per outcome, or peak memory through recovery. Otherwise it retains one reader. No automatic adoption of the threaded collector. No 128 dispatch from these observations. Complete the original U4 gate with a verified physical result before resuming the separate Ubuntu ladder.

## Independent recheck

Record the last printed receipt SHA-256 for each series externally. In an independent owner-only directory copy only measured-CASE/plan.json, its claim-NNN.json and receipt-NNN.json prefix, and measured-CASE-NNN/{proof.zip,verified.json} through that receipt. Use the same checked Python installation, runtime.whl and provider. No clients, raw work directory, wallets, logs, private journals, network or live validator process is needed. Set APPROVED_SSD_WORKSPACE to this new root. Run the command for the corresponding series.

```bash
"$PYTHON" -IB study.py verify pair "$PAIR_RECEIPT_SHA256"
"$PYTHON" -IB study.py verify reads "$READS_RECEIPT_SHA256"
```

Recheck the returned terminal pin and completeness. Each earlier item is chained through the next claim. The reader rejects different schedules, substituted archives, altered rosters and reused chains. Keep raw host measurements and local paths private. Report only reviewed counts, costs, hashes and decisions in #184.

For the separately pinned Debian development ZIPs use the [versioned verifier instructions](../../shared184/README.md). The split ZIP and the full-peer control ZIP have distinct reader commits.

## Supplement for the original Ubuntu series already underway

[Dotty's two completed smoke arms](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7665449687) are on `3d65d2e187af0c0790f342128b1c7adfbec83507`. Leave that series and its reader pinned. Its pair plan already covers the normal workloads, five-stack comparison and one-node loss. Do not launch another pair, all or reads series on top of it.

After the original series is idle, reconcile its receipts under the original reader. If the two-node halt drill is absent, use this supplemental build from #184 in a **separate clean checkout**, retaining the approved workspace, the same systemd unit and workspace lock. It writes just measured-quorum and measured-quorum-000. It never resumes the earlier receipt chain. Use the same environment and asset checks as above.

```bash
sha256sum --check --quiet MEASURED.sha256 && bash check && bash measured quorum
```

This runs a single fresh 5 × 5 two-node outage arm. It does not submit the one-node loss or any scored workload. The one arm has its own pinned plan, claim, admission, stop boundary and keyless proof. If the pair plan already includes the two-node outage, use its own reader instead. Keep every failed or ambiguous claim. Never relaunch a complete workload on a new pin to fill one gap.

On a separate keyless copy as described above use the new checkout and the independently retained digest of receipt-000.json.

```bash
"$PYTHON" -IB study.py verify quorum "$QUORUM_RECEIPT_SHA256"
```

Require one complete h8 history, 25 duty performers, a halt at 15 reachable and recovery, one payment, one settled Job, one refund and zero remaining escrow. Record this separately from the earlier host measurements. There is no matched-rate or independent-site credit for this drill.
