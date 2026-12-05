# Valueless AGIJobManager employer batching

`ValuelessEmployerBatch` is a separately identified local application prototype for AGIJobManager v1.20.2. It groups up to six `createJob` or `cancelJob` operations in one EVM call. Each Job retains its own ID, terms, escrow and completion rights inside the Manager. The Manager records the helper as the employer. The immutable owner can act for that employer through fixed acceptance, dispute, refund and completion-NFT routes. Deployments have no upgrade path or configurable call targets. The helper enrolls the exact deployed Manager runtime, checks the frozen mock-token code, accepts only the development chain ID 1337, and rejects unlimited owner approvals. The Manager's allowance exists only across the calls funded in the transaction and must be zero when the transaction completes.

The fixture verifies the linked deployed runtime against the frozen v1.20.2 build. It compares individual EOA calls, repeated one-Job calls through the helper, and grouped calls through the helper on fresh local Geth Prague chains. Every arm binds the same payout, duration, 96-byte specification and 128-byte details for each Job. All funded Jobs cancel with exact refunds and zero terminal liabilities. A separate pair exercises assignment, submission, explicit employer acceptance, exact distribution and restored agent bond, completion-NFT transfer to the owner, and cancellation of the other Job. Controls exercise ownership, duplicate cancellation and atomic rollback, the six-Job limit and unlimited allowance refusal. The tested acceptance intentionally exercises explicit employer action with no reviewer votes. Physical elapsed-time settlement, dispute resolution and deferred claims require their own evidence.

The repeat series uses the same Manager per arm through five funding and cancellation cycles. The comparison counts transaction gas and one-time helper deployment. Common Manager, library and token setup is shared by both designs. Gas measurements, state access traces and resource ceilings refer to the stated local application model. Distributed operation, Ethereum mainnet, independent security review, production custody and commissioned economic gains remain outside this experiment. Native V5 execution requires its own separately enrolled sovereign chain, application profile, owner and mock token. A Geth gas or state measurement alone establishes no V5 production acceptance. The frozen 1,000-Job qualification runs independently of this prototype.

| Jobs | Direct EOA gas | One at a time through helper | Grouped helper gas |
| ---: | ---: | ---: | ---: |
| 1 | 566,789 | 640,024 | 640,024 |
| 3 | 1,497,779 | 1,717,484 | 1,357,147 |
| 6 | 2,894,228 | 3,333,638 | 2,432,816 |

The table includes each arm's finite approval, funding and cancellation. The six-Job grouped cycle used 15.9% less gas than individual direct calls and 27.0% less than individual helper calls. A new helper costs about 1.57 million gas to deploy. On the repeat series the grouped arm first recovered its deployment cost in cycle four, after 24 Jobs per arm. By cycle five cumulative gas, including helper deployment, was 13,666,006 grouped and 14,402,780 direct. A single Job and an isolated first batch both favored direct calls once deployment is charged.

The largest grouped call used 1,616,244 gas and 2,756 bytes, touched 166 distinct storage slots and wrote 53 net slots. Seven accounts appeared in the Geth prestate trace. These observed counts fall inside the V5 numerical gas, payload and storage ceilings of 2,000,000, 49,152 bytes, 512 slot reads and 256 net slot writes. The match compares counts under different execution paths. The helper's configured chain ID, link addresses and token identity remain specific to this local Geth deployment.

## Reproduce

Use Node.js 22 or newer, the exact AGIJobManager source at `5d5670df9dbbc79da115e0a44b71989f34df58c1`, and the frozen standard compiler input and output from the existing v1.20.2 Prague comparison. The lab directory layout is `bin/geth`, `bin/solc`, `build/standard-input.json`, `build/standard-output.json` and `deps/node_modules`. The launcher checks the hashes of the two binaries and compiler artifacts and the versions of OpenZeppelin 4.9.6 and ethers 6.17.0. Supply a fresh output directory on a volume with more than 1 GiB free for Geth's default disk protection.

```sh
suite="$PWD/qualification/agijobmanager_employer_batch"
campaign="$(mktemp -d)/campaign"
bash "$suite/run-local.sh" "$verified_lab" "$campaign"
(cd "$campaign/public" && sha256sum -c SHA256SUMS)
```

The public directory contains checksummed genesis, plan, input, build, receipts and signed blocks. Each run uses fresh valueless roles. Verify the stated boundaries and compare gas distributions while allowing small calldata-intrinsic variations for different generated addresses. Keep the `dev` directory and logs outside the evidence bundle.

To restore the public evidence without the producer database or its signers, pass the published evidence directory to `restore-local.sh`. The readback checks the persisted heads, gas and statuses for the measured and control transactions. It also reconciles canceled Job records, balances, liabilities, finite allowances, terminal payouts and final NFT ownership. The measured archive restored 220 signed transactions into an empty store with no signing accounts. The checker matched 150 recorded transaction receipts, 11 cancellation Managers and the separate completion Manager.

```sh
restoration="$(mktemp -d)/restoration"
bash "$suite/restore-local.sh" "$verified_lab" "$campaign/public" "$restoration"
jq . "$restoration/readback.json"
```

One setup attempt stopped when Geth's default free-disk guard activated. The runner retained the guard and moved to a volume with sufficient capacity. An added reconciliation assertion initially expected only the agent's minimum bond. The final assertion includes the duration premium from the unchanged Manager and confirms its exact return.

## Français

Ce prototype local sans valeur regroupe jusqu'à six créations ou annulations de mission avec le contrat AGIJobManager v1.20.2 d'origine. Chaque mission conserve ses propres modalités et son propre séquestre. Le gestionnaire inscrit le contrat intermédiaire comme employeur. Son propriétaire immuable peut accepter un résultat, annuler une mission et récupérer le NFT associé. Les essais rapprochent les remboursements, les soldes, la caution et les versements après réception d'un résultat. Le renouvellement des missions conserve le même gestionnaire pour chaque variante. Les commandes ci-dessus reproduisent l'essai sur Geth Prague et restaurent les blocs signés sans accès au répertoire du producteur. Toute utilisation native V5 ou en production exige son propre ensemble de preuves et d'autorisations.
