# Split verifying nodes and signers · local TEST research

[Dotty's physical serial procedure](../ubuntu184/u4/MEASURED.md) · [development pins](dev-receipts.json) · [predecessor](https://github.com/MontrealAI/CRYPTOGENESIS/tree/93365c7ca8cda747bf3548faed537959f737cc09/research/flex184)

## Trust and function boundaries

| Function | Existing full peer | Local split experiment |
|---|---|---|
|Execution, state and validation|Each integrated role executes and holds certified state|Each Node executes against its own state, checks the block and parent, verifies the complete native seal and records its tip in a synchronous SQLite transaction. Restart reconstructs from genesis and stored seal digests.|
|Proposal and assignment|Native leader, active committee and voting round|Project the deterministic TEST schedule before service. Each signer binds its ordered membership, chain, heights, parent anchors and block commitments. Round zero only. Changed rounds require review.|
|Authorization|The full peer holds the role's signing authority|Signer processes generate their own role keys. The node receives public commitments and a liveness ticket secret. Tickets confer no consensus signing authority. A signer checks membership, duty order, exact prior quorum signatures, proposer, application commitment and both PQ families before signing.|
|Signing history|Voting and application journals on each peer|One exclusive file lock and FULL-sync SQLite journal per role. Persist the pair before returning it. Exact retries reuse the stored decision. Refuse stale, skipped or conflicting decisions. Bind a missed assignment to a fully reverified seal and refuse later backfill.|
|Evidence|Certified chain and journal-derived outboxes|The keyless reader rebuilds every seal, validates extra votes, maps roles and processes to certificates and compares public decision digests with the signed history. It models fees, Jobs, refunds, balances and terminal obligations independently.|

One owner is trusted to provision the test and supervise local processes. This is a precommitted workload, with actor signing and projection charged to setup. The process labels, timings and local journal observations rely on the host. They do not prove separate operators or a hostile-host custody boundary. Signer keys are ephemeral. Reconnection reopens a live signer's journals. A killed signer process is not automatically reprovisioned. No release client or consensus change is proposed.

## Independent offline read

For the split ZIP use the [exact development checkout 931d332](https://github.com/MontrealAI/CRYPTOGENESIS/tree/931d3322fa03ab63024d9d5d234d59e847ad6139/research/shared184). Its receipts commit to every helper, including the earlier study adapter. Use the same pinned isolated Python, provider and installed engine as the Ubuntu handoff. Use the separately supplied keyless development ZIP. It contains three completed public transcripts and two incomplete histories. Its SHA-256 is `0422c1aed03bcb78bedd35cbfa5f1ba884a652b2bc4ddbdb6225f0d3d5d5d6ef`. No signing process, private journal, account file or network is needed.

```bash
"$PYTHON" -IB receipt.py /path/to/Flex184-Measured-TEST.zip
```

The reader pins the complete archive, member set and recomputed result for each history. For the six mutation tests, run `"$PYTHON" -IB refuse.py /path/to/extracted/loss` after verification. It modifies temporary copies only. Raw process records stay with the operator.

| Debian development history | Completed duties | Included signatures by phase | Outcome |
|---|---:|---|---|
|One node, one signer process, 25 keys per family|608|8 proposals and 136 each for prevote, precommit and application|h8 complete|
|Five nodes, 25 signer processes, one node lost at h6|593|8 and 136 each|20 available voters, exact 17 included at h6. Four nodes installed settlement before recovery. Five roles closed the miss and resumed at h7.|
|Same placement, two nodes lost at h3|608|8 and 136 each|15 available. Precommit refused, tip held at h2. Restart, reconnect, exact retry, conflict and stale checks, then h8.|

Each complete history has one payment, one funded Job paid once, one refund and zero terminal escrow. Each has 25 distinct service performers. The five missing voters at h6 lose three duties each. No duty credit for those 15 omissions. The live-loss drill chooses a surviving proposer. This result says nothing about losing the next proposer or about site independence.

Two adverse cases are retained. The first created the h6 certificate but stopped during signer catch-up because ordinary role binding had omitted the chain ID. The second created the h3 certificate after quorum returned, but the first version of the loss driver only installed it on the original three survivors. The two restarted nodes still reported h2. The reader authenticates both signed prefixes and their next certificates. Neither earns terminal credit. The corrected driver binds the chain at startup and reinstates the recovered nodes in the install set before accepting convergence.

These are small development cases on Debian. Their timing is outside Ubuntu metering, hosted qualification, federation and the independent 10,000-active TEST gate.

## Original 25-peer control · separate archive

Use this follow-up checkout for Native184-Control-TEST.zip. SHA-256 `14d4ffeef07296421a1bc018358b1a1313255f68b1af1cf392d5ee7f68ed2408`. The full peer stays at [the original U2 implementation](../ubuntu184/u2/native.py). The added control adapter reads the existing votes after the service window and archives signatures, never the SQLite files.

```bash
"$PYTHON" -IB native_receipt.py /path/to/Native184-Control-TEST.zip
```

A developer harness initially lacked a spawn guard and was stopped before binding. The first full control under the guarded harness certified h2, but its outbox alone could not establish work outside the exact certificate. The archive keeps both the original and supplemented tapes for this history and a fresh repetition through the corrected adapter. The independent reader requires the original failure to reproduce, checks that each original seal, state report and outbox item survived, and authenticates every additional duty. Both verified 25 active integrated peers and 152 of 152 assigned duties including 104 inclusions. Both completed one refund with zero escrow. This isolated development control says nothing about matched throughput.
