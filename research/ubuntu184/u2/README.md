# U2 | Ubuntu validator comparison for #184

**HOLD for physical 25.** No Ubuntu process was reachable from the development session. Zero live arms and zero scored repeats. [U1](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7657184808) remains unscored. Changes are confined to this directory. C$0, private valueless TEST, single host only.

## What is usable now

[runner.py](runner.py) has one versioned plan, serial controller, resource monitor, inventory and replay entry point. [contract.py](contract.py) separates requested identities, full stacks and signer processes. [plan-25.json](plan-25.json) pins sources, installed inputs, logical assignment maps, schedule digests, resource limits, ordering and acceptance rules. The measured count is initially null. Each fresh run adds an immutable intent and a pre-service binding with chain, ordered validator policy digests or public keys, actor commitments and process IDs. Keep the binding digest and final inventory digest outside the archive.

| Requested at 25 | Native | Ethereum | Disposition |
|---|---|---|---|
| Same 1, 2, 4 or 7 stacks | No multi-identity component peer in this adapter | One stack supported by generator | NOT COMPARABLE |
| 25 stacks each | Separate state per native role | No qualified 25-stack ETH adapter | NOT COMPARABLE |
| Separate supported layouts | 25 integrated execution, consensus and signing processes, 25 replicas, shared public proofs and page cache | One Geth EL, one Lighthouse BN, one VC for 25, one stack with separate EL and CL stores | Separate diagnostics only, NOT COMPARABLE |

Both have one administrator, a harness/observer and a controller. A shared public proof store does not collapse native state replicas. Neither topology is established as optimal. No supported common stack count exists in this revision. Unsupported combinations are representable as plans and refused before launch. No code path here awards a cross-system score.

## Offline evidence

[Checks](checks.log) cover 24 new, 47 U1 and 13 inherited tests. [signed_control.py](signed_control.py) additionally creates a synthetic 25-entry component TEST genesis without Compute and a single in-memory dual-family certificate. A new keyless ledger checks the scheduled proposer, prevote, precommit and application signatures, 17 included of 25 per voting phase. Seven negative controls remove each of three non-included duties, change the roster anchor, reduce quorum, substitute a signature and attempt a different count. These fixture signatures give no runtime credit.

Original [seven smoke archive](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48978220649/artifacts/16618525921) SHA-256 `638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0`. The unchanged U1 reader reproduced [all 47 certificates](../native_result.json), 174/174 application duties with 144 inclusions at heights 15–44. This separate historical scale fixture is distinct from the private Ubuntu U1 payment and Job records. The latter have not been fetched or replayed here. The parent U1 verifier and archives have no edits.

The [100-position shuffle](https://github.com/ethereum/consensus-spec-tests/blob/bc5c1a7fb2a8871aaffd4b16ee4dd9c72bb81908/tests/mainnet/phase0/shuffling/core/shuffle/shuffle_0x23bcd11624a07465b1c2fc1a0fe52996daae4bf87b0fb6bed45926096c644843_100/mapping.yaml) and three SSZ hash roots use [consensus-spec-tests bc5c1a7fb2](https://github.com/ethereum/consensus-spec-tests/tree/bc5c1a7fb2a8871aaffd4b16ee4dd9c72bb81908). [reference.py](reference.py) reads the original YAML cases from a local checkout. Full BLS transcript and EIP-1186 end-to-end verification on the installed Ethereum client remain untested. This session lacked the pinned Wasmtime 51.0.0 and Ethereum Python dependencies. The exact native Compute constructor refused missing Wasmtime. Neither client was benchmarked here.

From a full checkout at this research commit, change to `research/ubuntu184/u2`. Use Python 3.12.16 and the absolute paths below. The third argument is optional and needs PyYAML for the three reference vectors.

```bash
bash verify.sh "$SMOKE_ZIP" "$LIBCRYPTO" "$CONSENSUS_SPEC_TESTS"
python3 -I -B runner.py plan "$NEW_PLAN" --n 25 --native 25 --native-signers 25 --eth 1 --eth-signers 1 --cpus 16 --ram 96
cmp "$NEW_PLAN" plan-25.json
```

## Live procedure and boundaries

Use only the already approved Ubuntu 24.04 owner workstation, private separate SSD and original isolated dependencies. Confirm the physical machine, SSD and incumbent headroom locally. Host detection cannot prove ownership or a reservation. The plan retains the expanded U1 envelope of 16 logical CPUs on eight complete physical cores and 96 GiB if still available. Check at least two other cores, 16 GiB outside the allowance, no benchmark swap, no CPU quota, a private loopback namespace, cgroup v2 I/O accounting, 50 GiB initially free, more than 12 GiB free throughout and growth below 32 GiB. The CPU set and boot/volume commitment must match across the series. Record background CPU and I/O pressure. An interfered run is diagnostic. Do not stop or change any other service to obtain capacity.

Install inputs must already match the plan. The native wheel comes from [shared-proof source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e) in the pinned smoke ZIP. Check the entire installed module inventory and OpenSSL library. Ethereum uses [W1](../../workload184/eth_net.py) with the [W3 archive flags](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4b069f67eea96560d7883e68f45ebe1e4c950491/research/w3/stack.py) for EL and CL. The network stays at private chain 184184 with fresh EL genesis and fresh beacon validators per attempt. The native asset is TEST. No globally installed package or protocol modification is required.

The following is an operator reference for a locally authorized session only. The installed comparison environment must provide `CRYPTOGENESIS_BUNDLED_LIBCRYPTO`, the approved SSD root, exact assets and comma-separated logical CPUs. The controller runs as the owner. It requests one temporary system-managed unit per arm with accounting, no new privileges and private networking. No unattended elevation or permission changes. If system authorization is unavailable, stop before dispatch. A pre-existing authorized fresh scope can run `next` for one arm with the same arguments except the CPU list. Keep operator paths, logs, databases, keys and local receipts private.

```bash
python3 -I -B runner.py series "$APPROVED_SSD_WORKSPACE" "$PWD/plan-25.json" \
  2408e8988e0d02cb4900ccaad73a43c65835186f9a52724c25e1f203b028493e \
  "$SHARED_PROOF_WHEEL" "$ETH_BINS" --cpu-list "$CPU_LIST"
python3 -I -B runner.py replay "$RESTORED_KEYLESS_DIRECTORY" "$INVENTORY_SHA256" "$SHARED_PROOF_WHEEL"
```

For each count, six unscored smoke arms cover payments, funded Jobs and a separate refund on both systems. Each stops its signers before a new process replays an allowlisted copy. Successful readback gates the next arm. Three fresh alternating repeats follow for each workload. These are prospective diagnostics with 256 s of offers at the U1 opening rates, 32 payments or eight Jobs, plus one refund in its own control. This four-epoch prefix limits retained proof growth and is shorter than the proposed U1 sustained test. The runner records actual dispatch delay and retains original due times when actors are busy. No refund earns payout credit. A deadline miss, residual backlog, missing duty, changed chain, missing sample or other failed guard holds the series. Preserve the failed directory and diagnose before any new campaign.

* [Native](native.py) uses installed RemoteComponentNetwork peers, shared public proof pages, private mTLS, authenticated parent membership and quorum, full round seals, durable signed outboxes, fee-adjusted role balances, exact Job state and escrow. Fresh keyless replay demands every assigned round-zero duty. Additional rounds need a separate duty audit and stay on HOLD.
* [Ethereum](l1.py) checks the ordered deposit list, genesis validator root, active roster, EL transaction signatures, headers, receipts, balances, contract code and Job storage. [Beacon replay](beacon.py) uses the pinned pre-service checkpoint, validator registry and initial sync schedule. It hashes Fulu bodies, reconstructs equal-weight committee and proposer assignments and checks BLS signatures on proposals, sync aggregates and attestations, including consecutive two-thirds links through the child of the final checkpoint. This is a restricted proof from an operator-supplied trust anchor. It assumes a static 32 ETH effective balance per validator, one committee per slot, no missed blocks, no churn, no blobs, no sync period boundary and consecutive justified epochs. It does not implement general consensus state transitions or independently witness the host. Unsupported histories remain on HOLD.
* Timing measures scheduled offer to local certificate or finalized-checkpoint observation subject to later replay. Timing, process placement, resource counters and the observer's pre-service anchor need external provenance. Report service plus drain CPU per completed and per timely outcome, phase deltas, loopback TX once, cgroup writes, peak memory, offered versus timely work, cutoff and drain backlog and restore plus signer-free replay separately. Recovery here measures archive reconstruction. A live restart or outage has not been qualified.

The same controller requires all 24 accepted arms at 25 before 37. The unchanged fixed component profile admits at most 49. At 64 this adapter must HOLD even if 37 succeeds. The historical 100-role rotating committee used different admission, duties and workload semantics. Fitting that path to the unchanged funded-Job contract is open. Retain 100, 256 and 512 in the configuration ladder. No 1,024 or 2,048 dispatch without measured preceding headroom. No inference about hardware limits, independent sites, the 10,000-active TEST threshold, protected releases or financial launch.
