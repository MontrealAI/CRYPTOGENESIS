# U4 · unattended private TEST ladder · #184

**Development handoff. Physical Ubuntu qualification is open.** See [evidence](EVIDENCE.md) before approving this build. No capacity result follows from the plan, offline controls or a payment smoke. The operator controls the physical dispatch. No release, mainnet, native SOV, independent operator, federation or ≥10,000 credit.

**Prospective build only.** See [admission changes and test limits](ADMISSION.md). Keep the [physical study](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7671753731) on its own pinned source and storage, including for readback. The [study entry point](MEASURED.md) stays separate. Do not switch a running or interrupted batch to this revision. The earlier [64-identity rehearsal](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7662880663) stopped at 182 of 184 heights with 23 late payments. Physical qualification remains on HOLD.

## One batch

[plan.json](plan.json) pins six populations in order, the source inventory, client hashes, predecessor inventories, workload programme and seven-day lease. Every stage uses one fresh history per arm. Run payment, funded Job and refund smoke pairs followed by three alternating diagnostic repeats of each pair. There are 24 arms per stage, 144 total. No retries under another count. The lease is an operating limit only. It earns no qualification.

| Identities | SOVEREIGN peer processes | Ethereum stacks | Scheduled native payment smoke heights | Qualification |
|---:|---:|---:|---:|---|
|64|64|1|184|Pending physical rehearsal|
|128|128|1|338|Plan only|
|256|256|1|646|Plan only|
|512|512|1|1,260|Plan only|
|1,024|1,024|1|2,488|Plan only|
|2,048|2,048|1|4,946|Plan only|

**NOT COMPARABLE.** The native stack combines a state replica and operator for each role. One EL, BN and VC share the Ethereum identities. Equal-stack alternatives are evaluated separately at every population. The single native stack and multiple Ethereum stacks are unsupported. Only the explicitly listed unequal diagnostic pair runs. Always report observations separately. Schedules and resource budgets are paired. Pre-staged native work, service timing and finality have different semantics. No speed ratio or scoring.

## Dotty prepares the workstation

1. Use a clean checkout of the reviewed GitHub commit, outside the writable run directory. Check Git integrity, compare the plan digest with the external handoff, inspect [launch](launch) and [operator](operator), and work from this directory. Never run either script as root. Check that the approved SSD is mounted, and no other experiment is using the reserved resources. Leave the downloader, archive, existing validators and separate #184 campaigns alone.
2. Set APPROVED_SSD_WORKSPACE locally to a fresh absolute owner-only directory (0700) beneath the approved SSD workspace, without whitespace or symlinks. Keep the variable set for every command. Locate the prior sealed evidence privately. Copy just each U2 keyless directory to u2/sovereign and u2/ethereum under this root. Each directory must contain its original index.json and exact indexed files. Both match the [physical pair](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7659222920). No original bytes are modified.
3. Stage the exact wheel as runtime.whl, pinned provider as libcrypto.so.3 and the four pinned Ethereum files under clients/. Use venv/bin/python with CPython 3.12.16, the original installed wheel and [W1 dependency lock](../../workload184/requirements.txt). Keep installation paths local and use only reviewed, existing free assets. The host needs OpenSSL, systemd with DelegateSubgroup support, cgroup v2 CPU, I/O, memory and PID controllers and a direct nonrotating data device. Do not put credentials, SSH material, network tokens or private production inputs here.
4. Set PYTHON to that interpreter and CRYPTOGENESIS_BUNDLED_LIBCRYPTO to the absolute provider path. Run `bash check` to repeat the offline checks, then `bash operator prepare`. Prepare never launches validators. It creates approval.json once and prints its SHA-256. Review the machine-local file and immutable source commitment with Vincent. Record the approved digest independently as APPROVAL_SHA256. A changed mount, boot, CPU set, build or programme invalidates this authorization.

## Vincent launches once in Ubuntu Terminal

```bash
bash operator launch "$APPROVAL_SHA256"
```

Only the OS systemd-run executable uses sudo. Authentication stays in Terminal. The system unit switches to the invoking non-root owner before executing the isolated interpreter. The service has private networking, no new privileges, an empty capability set, read-only project source under ProtectSystem, and an owner-writable work directory. It delegates per-arm cgroups to its own unprivileged controller. No daemon installation, user lingering, shell command input, automatic restart, secret collection or standing sudo grant. Ensure the machine remains awake and the SSD stays mounted after disconnect. The unit is collected at exit. No recurring automation is installed.

| Operator action | Command |
|---|---|
|Status| `bash operator status` |
|Safe stop| `bash operator stop` |

A preflight log indicates preparation only. An unclaimed arm can resume after a preflight refusal and operator review. A claim is flushed to dispatch.jsonl after admission and before the worker starts. An interrupted claim requires evidence review even in the absence of worker.json. Do not infer a clean stop from a missing service or worker record.

Stop creates the STOP request. The controller checks it while waiting, before dispatch and while supervising the scope. Allow cleanup, then inspect status. A stopped in-flight arm remains unresolved. Never delete evidence or the dispatch journal to force a rerun. At a clean boundary retain every receipt. Following operator review of an intentional stop, archive the STOP marker outside this root and use the same launch command with the unchanged approval to resume. System authorization is needed for a replacement expired or stopped unit. A claimed arm lacking a receipt blocks replay of that dispatch and all successors. Resolve an ambiguous claim by evidence review, never by guessing success.

## Limits and evidence

The controller reserves two complete physical cores, uses 70% of measured available memory for the arm, keeps 20% for other work and leaves 10% for fluctuations. It checks SSD growth, proof retention, packaging, restoration and replay, keeps a 10% volume margin, and scales prior observed footprint and peak RAM to the next size. The first projection allows 1 MiB per height for proof sizing plus per-peer journals. The actual proof allowance grows with available SSD space. These engineering estimates are admission screens. Runtime counters, an exact projected signature floor, fresh 30-second noise checks, no swap, task headroom, monitor coverage, application deadlines, replay and zero terminal backlog remain mandatory. Unexpected resource pressure, extra rounds or unavailable layouts stop the batch.

Public summaries are receipt-NNN.json, pass-N.json and hold-*.json. Preserve their SHA-256 externally. Only share the reviewed summaries. The private diagnostic paired by timestamp, arm-NNN-preflight-* files, pressure.jsonl, admitted.json, private.log, replay.log, raw meter samples, process IDs, signer files, test wallets, local approval, journals and host paths stay on the machine. An operational HOLD can have null evidence fields. No missing measurement counts as zero. Inspect the matching local run for the cause.

Dotty can recheck the complete prefix from the separate receipt hash with the service stopped. Use the same checked interpreter and provider.

```bash
"$PYTHON" -I -B verify.py "$APPROVAL_SHA256" "$LAST_RECEIPT_SHA256"
```

The verifier needs local approval.json, runtime.whl, the checked runtime and provider, both U2 keyless snapshots, stage-N.json for each covered stage, every receipt through the requested hash and each corresponding arm-NNN/proof.zip and arm-NNN/verified.json. Keep these private. The reader restores each ZIP into a new temporary directory and checks the plan, serial chain across stage boundaries, CPU mask, U2 inventories, archive member list and SHA-256, admission counters, worker timing and replay. The service still requires its original complete workspace to resume. It requires no signer material. The operator's pre-service commitment is a trust anchor. Process residency, wall clocks and resource observations are local evidence. They do not independently attest the host. Private Ethereum replay is limited to the fixed Fulu fixture, signed direct FFG links, one committee per slot, fixed balances and roster, uninterrupted slots and a single sync period. Report material changes through Dotty in the conversation and [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184). No GitHub account on the service.
