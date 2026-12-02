# Witnessed native checkpoint recovery

An operator can restore ownership state from a complete valueless `UnifiedLedger` archive after an independent witness quorum certifies that exact head and an independent custodian quorum confirms it has retained the same head. The operator supplies the chain ID, terminal block ID and both policy digests through authenticated channels separate from the recovery archive and receipt. The recovered receipt includes the ownership balances, validator count, previous retained anchor and new state root.

The replay verifies genesis possession, every native block certificate, the recovered state root and each retained anchor in the supplied history. Public verification uses the detached SQIsign and FAEST reference verifiers. Signing roles use separately enrolled ML-DSA and SLH-DSA wallets. Existing standard-ledger verification and state retain their existing protocols. Native witness, custodian and recovery state use separate files.

## Authority and storage

Each witness and pin custodian needs two distinct standardized PQ credentials. Each committee requires a greater-than-two-thirds membership quorum. The four-seat rehearsal uses three approvals per committee, so two quorums within one committee intersect at two seats. In that model at most one seat per committee may be faulty, and honest operators retain their verification floors. Enrollment rejects key reuse between committees and throughout archived on-chain account, validator and recovery roles. A custodian responds to a fresh challenge from its own previously retained witness-approved checkpoint.

Administrators need separate key custody, hosts, protected and backed-up state directories, trusted clocks and authenticated pin distribution. Keep key material on the corresponding role's host. Restore a missing client state directory using fresh independently retained custodian responses. The durable recovery record contains the proof and anchor. Restore the two committees' own state from independently protected copies or halt on loss of their required floors. Local access permissions preserve normal operator identity and file integrity. They do not provide hardware anti-rollback against a host administrator or rollback of the entire disk.

The signature families and OpenSSL dependency are shared between the two committees. A single unavailable witness signature family or too few reachable custodians can halt witnessed recovery even when the experimental chain can continue finalizing. Joint compromise of both approved witness families, common custody failure or deliberate rollback of enough custodian state invalidates this trust assumption. A response attests to its custodian's retained state as of signing and remains usable within its short challenge window. The independent tip pin establishes which head the operator accepts. Native committee-policy rotation requires separate qualification. Archive replay covers finalized native ledger certificates. The separate unified campaign verifier covers contemporaneous round seals. Deployments still need external qualification and persistent oversight. The recovery tool confers no live validator or spending authority.

## Run on valueless archives

Use the pinned public packages and build requirements from the [reserve verifier instructions](EMERGENCE-RESERVE.md). Register each witness and custodian with `python -m cryptogenesis.pin_floor init` on that operator's machine. Compile the two public committees with `python -m cryptogenesis.history policy-create`, using each committee's own public registration files. Distribute the two policy digests and the equivalent chain and tip pins out of band. Use a policy freshness window appropriate to the verified staging and operator latency.

These commands use Bash arrays. Specify `--cmake-root` in `source` if needed. Run each approval and custodian command on the indicated operator's independent machine with its local paths. Add `--initialize` to `approve` and `retain` during first enrollment only. Exchange public statements, approvals and proofs only.

```sh
native=(python -m qualification.native_checkpoint)
policies=(--chain "$CHAIN_ID" --policy "$WITNESS_POLICY" --policy-digest "$WITNESS_DIGEST"
  --pin-policy "$PIN_POLICY" --pin-policy-digest "$PIN_DIGEST")
source=(--archive "$ARCHIVE" --genesis-possession "$GENESIS_POSSESSION" --tip "$TIP"
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE")

"${native[@]}" prepare "${policies[@]}" "${source[@]}" --lifetime 1800 --output statement.json
"${native[@]}" approve "${policies[@]}" "${source[@]}" --statement statement.json \
  --state "$WITNESS_STATE" --operator "$WITNESS" --wallet "$WITNESS_WALLET" --output "$APPROVAL"
python -m cryptogenesis.history assemble witness-1.json witness-2.json witness-3.json --output checkpoint.json

"${native[@]}" retain "${policies[@]}" "${source[@]}" --checkpoint checkpoint.json \
  --state "$CUSTODIAN_STATE" --operator "$CUSTODIAN"
"${native[@]}" challenge "${policies[@]}" --lifetime 300 --output challenge.json
"${native[@]}" respond "${policies[@]}" --challenge challenge.json --state "$CUSTODIAN_STATE" \
  --operator "$CUSTODIAN" --wallet "$CUSTODIAN_WALLET" --output "$RESPONSE"
"${native[@]}" recover "${policies[@]}" "${source[@]}" --checkpoint checkpoint.json \
  --challenge challenge.json --response custodian-1.json --response custodian-2.json \
  --response custodian-3.json --state "$RECOVERY_STATE"
```

Create the challenge on the recovering host after custodians have retained the candidate and send only a copy. Recover before the challenge and witness statement expire. Keep the local recovery directory. Archive each receipt's signed proof and prior anchor with the independent audit audience before the next recovery.

```sh
jq '.proof' "$RECOVERY_STATE/native-recovery.json" > head-proof.json
jq '.anchor' "$RECOVERY_STATE/native-recovery.json" > retained-anchor.json
```

The `verify` command accepts the same public recovery inputs and verifies the current exact authorization without writing trust state or referring to a local prior anchor.

## Reproduce and independently audit

```sh
python -m qualification.native_checkpoint_rehearsal \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --campaign "$CAMPAIGN" --chain "$CHAIN_ID" --tip "$TIP" --prior-tip "$FIRST_BLOCK_ID" \
  --output runs/emergence-native-checkpoint

"${native[@]}" audit "${policies[@]}" "${source[@]}" --proof head-proof.json \
  --previous-anchor "$INDEPENDENT_PRIOR_ANCHOR" --at-unix "$RECORDED_VERIFICATION_TIME"
```

An auditor uses an independently retained verification time and previous anchor to replay a signed receipt after the live challenge expires. The audit is read-only, and the historical result confers no current recovery authorization. Omit the previous-anchor argument only for an initial receipt without a preceding protected state.

## Recorded result

The rehearsal ran at `d9b9e154707ac5537055aa88b003cc29f2798fc0` against the signed ASCENSION campaigns already pinned in the [public verifier evidence](../evidence/emergence-reserve-public-verifier.json). Each committee used four different disposable keysets, with three dual-PQ approvals on each checkpoint. Both experiments advanced from height one, restored the exact head into a separate empty client state, and refused a stale restore even with no local checkpoint. Every rejected recovery left the existing client recovery record byte-for-byte intact.

| Native validators | Certified head | Recovered balances | Rejected controls | Rehearsal time after verifier builds |
| --- | --- | --- | --- | --- |
| 4 | 19 | Alice 963, Bob 37 | 14 | 11.204 s |
| 7 | 22 | Alice 963, Bob 37 | 14 | 14.409 s |

Separate CLI processes reproduced both historical receipts and restored the four-validator head into another empty client directory while its challenge remained live. The standard-ledger command rejected the native profile. Its history, renewal and pin regression suites, along with the public reserve verifier suite, passed all 23 tests. The [measured evidence](../evidence/emergence-native-checkpoint.json) records the chain, tip, archive and provider identities, receipt signatures' artifact digests and specific rejection reasons. All operators ran on a single host.
