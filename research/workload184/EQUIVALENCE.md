# W1 · What earns one outcome

Every arm uses the same [offer schedule](plan.py), labels, units of work, actor mapping and acceptance test. Quantities refer to indivisible units of the local TEST asset. There is no exchange rate assumption. Fee differences remain observable separately. The contract only supports the two enrolled Job paths on this isolated TEST chain.

| Journey | SOVEREIGN | Private Ethereum L1 | Completed outcome |
|---|---|---|---|
| Native payment | Transfer from a prefunded principal | Native transfer with empty calldata | One successful canonical transfer and its recipient credit at a verified final anchor. Reconcile all balance changes in shared blocks before counting any member. |
| Fund | Sponsor commissions, escrows 20 units and names the roles | Sponsor calls `fund` with 20 wei. Fixed roles were set at deployment. | None |
| Submit | Named worker submits against the spec | Same worker calls `submit` | None |
| Review | Named reviewer verifies and approves the delivery | Same reviewer calls `approve` | None |
| Accept | Sponsor accepts matching commitments | Sponsor calls `accept` | None |
| Pay | Worker initiates settlement | Worker calls `settle` | One job after all five successful steps, matching commitments, full worker credit, sponsor debit and zero remaining escrow |
| Refund | Worker cancels the separate open, funded Job | Same worker calls `cancel` on the separate escrow | One refund after both successful steps, full sponsor credit and zero remaining escrow. No completed work credit. |

Both paths reserve four distinct addresses. The arbiter stays idle. Funding fixes the specification and absolute expiry height 10,000. Wall-clock expiry semantics can differ. No expiry, dispute, rejection or arbitration path is compared. The private contract uses a fixed roster per deployment. The native transaction carries the role choices in each commission. Account creation, deployment and application setup are outside per-offer latency. Preserve their costs separately.

The commissioned task sorts 24 unsigned 16-bit values from the shared specification. Delivery runs after funding. Approval requires both a sorted output and an unchanged multiset. Match the dual SHA-384 and SHA3-384 commitments for the specification, evidence and verdict. The EVM stores the complete 96 bytes for each in three consecutive words. The Job key is SHA-256 of its ASCII ID. Cancellation leaves the evidence and verdict slots zero. Keep the full outcome latency and the measured off-chain duration. Subtracting that duration gives elapsed chain and client time, including waiting. It is not CPU time.

## Why a separate fixture

The existing [AGIJobManager v1.20.2 reference](../../qualification/agijobmanager_transcendence/README.md) at `5d5670df9dbbc79da115e0a44b71989f34df58c1` supports funded delivery, employer acceptance and cancellation. Its [frozen workload](../../qualification/agijobmanager_transcendence/freeze.json) also requires a mock ERC-20, agent assignment, three reviewers, bonds, fee splits, employer cancellation and an NFT. Those rules would change the beneficiary amount, obligations and cancellation authority of [ordinary native Jobs](../../sovereign_compute/native_jobs.py). Keep that benchmark separate. For future Manager-to-Manager comparisons use its normalization and terminal audit for both complete histories. An elastic funding-only prefix or developer-sealer receipt contributes no W1 outcome.

## Independent checks and limits

[Escrow184](Escrow184.sol) is a disposable benchmark fixture. Its constructor requires chain ID 184184. The [adapter](equiv.py) constructs five calls or two, re-fetches canonical transactions and receipts, verifies their exact text-independent ABI encoding, checks code and state, then reconciles the cohort's role deltas and execution fees. The deployment block is the opening balance anchor.

The [account proof reader](equiv_proofs.py) reconstructs the Osaka execution header as RLP, checks its Keccak-256 hash, and verifies each [EIP-1186](https://eips.ethereum.org/EIPS/eip-1186) account path against the state root. It checks the nonce, balance, storage root and code hash. Supply the expected canonical block hash and check the complete ordered address roster. The [storage reader](equiv_storage.py) binds deployed code to the verified account and reads all four role slots and all ten slots per Job, including absent leaves for zero values. Positions within the packed word cover amount, remaining escrow, expiry and phase. The other nine words hold the exact commitments. These proofs establish state at a specific execution block. Establishing finality also requires a trusted canonical chain to the separately observed [Ethereum checkpoint](ETHEREUM.md). Replaying a saved execution transcript alone cannot authenticate the consensus votes or timing.

## Rebuild and test

The checked artifact runs without npm. Rebuild it from this directory with Node.js and the pinned Solidity compiler. The expected SHA-256 of soljson.js is `3bb491a777f76dff9b2fe73ce29ca20e21a971b59a2f2cf8f73415424f00be06`. Compiler 0.8.30 targets Prague with 200 optimizer runs. The artifact pins source, settings, ABI, creation bytes and runtime digest.

```bash
work=$(mktemp -d)
npm install --prefix "$work" --ignore-scripts --no-fund --no-audit solc@0.8.30
NODE_PATH="$work/node_modules" node equiv_build.cjs > "$work/regenerated.json"
cmp "$work/regenerated.json" equiv_artifact.json
sha256sum Escrow184.sol equiv_artifact.json
```

| Object | SHA-256 |
|---|---|
| Escrow184.sol | `df55cea0e32f90088b04c6ae3920294bdd13363f150e02b3bb620937a5df58dd` |
| equiv_artifact.json | `dde8bd2fea1e1110992814b771be073f4b8a8b4a349c5eea8b61f106e6c71098` |
| Deployed runtime | `5d67786a3fd1a9d25e737a9c80bd3b2cf3936cba1ac624e3cfe6f1a288946acb` |

From the repository root, run in a disposable Python 3.12 environment. The second install is needed only for local differential tests.

```bash
python -m pip install wasmtime==51.0.0 web3==7.14.0 trie==3.1.0 rlp==5.0.0 eth-utils==6.0.0 sortedcontainers==2.4.0
python -m pip install eth-tester==0.13.0b1 py-evm==0.12.1b1
python -m unittest research.workload184.equiv_test research.workload184.equiv_proofs_test -v
```

The tests run the compiled bytecode against in-memory Py-EVM and compare transitions to native ordinary Job rules. They check wrong signers, premature settlement, wrong commitments, repeat resolution, reuse, missing steps, fee and balance discrepancies, and altered account and contract paths. This is application testing. It earns zero benchmark credit.

## Pair two verified histories

Run from the repository root with the Ethereum evidence directory, the independent RPC readback from `repro_eth.py --capture`, and one or more completed native seed directories. Use Wasmtime 51.0.0 and an OpenSSL build supporting both post-quantum families for native replay.

```bash
python -m research.workload184.equiv_match "$ETH_DIR" "$ETH_TRANSCRIPT" "$NATIVE_DIR"/*/
python -m unittest research.workload184.equiv_match_test -v
```

The [pair reader](equiv_match.py) reruns both independent readers offline. It matches every scheduled principal and terminal obligation by seed, verifies actual transaction counts by signer and adds each signer’s respective network fees back to their balance change. The 32 measured payments, two warmups, one completed Job and one separate refund occupy 41 workload actions per seed on both chains. Fees and deployment costs remain separate. The same Ethereum seed can pair with each native build. Count the Ethereum outcome once. Missing native pairs stay visible. The resulting check covers application behavior only.
