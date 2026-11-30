# REGENESIS reserve admission and migration

The reserve experiment opts a fresh, valueless chain into `research_reserve: rsa-pss-3072-sha384-v1` and `retirement_rule: survivors-v1` at genesis. Ordinary GENESIS configurations and archived state commitments continue under their original rules. The profile starts with the same three eligible algorithms. Its state adds an empty `admitted_reserves` list, committed as part of each block's state root.

## Certified transition

1. Retire `elliptic-curve` using both surviving families for governance approvals and the block certificate. The registered post-retirement families are `lattice` and `hash-based`.
2. Propose `admit_reserve` with actor `governance` and payload `{"algorithm":"rsa-pss-3072-sha384"}`. The transaction binds the chain identifier, governance nonce, policy epoch and expiry height. Reserve admission requires this specific prior retirement and a quorum of validator identities authorized under their existing policies. A block certifies the admission on its own under the pre-admission policies.
3. Rotate funded account and validator credentials independently. Account rotation uses the owner's policy. Validator rotation uses the current governance quorum. Each gives a domain-separated proof of possession for every newly enrolled key. Identity, balances, signing thresholds and the chain identifier persist. An existing prepared recovery policy is consumed by a successful owner change and can be re-enrolled separately.
4. Inspect each portfolio. Restoration of two-of-three authorization occurs when a policy actually enrolls the reserve alongside both continuing families. Admission alone changes eligibility. An account can retain a policy with a smaller set, subject to the readiness checks for a subsequent retirement.
5. Retire `lattice` or `hash-based`. Both remaining families must authenticate the governance approval and finality certificate. Consensus and owner authorization continue under the resulting two-of-two portfolios.

The profile forbids contemporaneous Ed25519 and RSA eligibility because scalable Shor attacks couple these families. RSA exercises a real reserve transition under isolated family failures. The security argument assumes the common hashing, entropy, implementation and custody infrastructure hold during each scenario. A qualified post-quantum reserve remains an independent requirement. See [reserve evidence](RESERVE-EVIDENCE.md).

## Readiness and halt conditions

Before retirement, each validator's registered surviving keys must meet its policy threshold. Each funded account must retain a spending or prepared-recovery policy that meets its own threshold. After retirement the ledger also rejects a transfer into an account with neither route available from registered keys. These are structural checks on the certified policies. Operators must separately establish availability of the associated private keys.

The funded-account check can halt a proposed retirement while any affected account remains unmigrated. This protects registered ownership paths at the cost of migration availability under inactivity or intentional delay. Research mode gives governance no seizure or forced account-key replacement operation. The next retirement also halts whenever fewer than two admitted families would remain, when eligible approvers cannot form a quorum, or when the required certificates cannot be obtained from the node processes.

## Certificate safety and replay

The certificate quorum is `floor(2n/3) + 1` for a four- or seven-validator genesis. Any two 3-of-4 quorums share at least two identities. Any two 5-of-7 quorums share at least three. Under at most one Byzantine identity among four or two among seven, overlapping certificates for the same height require at least one honest identity to sign twice. This argument assumes that each honest validator preserves its durable lock, that sufficient active signature families hold, and that participants agree on the verified parent and genesis. The coordinator remains a proposal and delivery service. Progress can halt under conflicting proposals or unavailable reachability.

Validator signing uses the key policy from the certified parent. A retirement certificate also excludes every family being retired in its block. Validator key proofs cannot substitute for approvals under the existing governance policy. Every archive block replays these checks and its state commitment against the eligibility at its own height. A newly joining verifier still needs an independently authenticated history anchor when old quorum credentials may be jointly forgeable. Sequential family failures can defeat a past portfolio even when the present portfolio continues certifying.

The local helper retains versioned validator wallets and exact signed governance envelopes. Resume an interrupted operation from the retained envelope. Keep the original node database with its durable vote locks. An acknowledgment failure can leave some nodes behind a verified policy change. Confirm each target reached the certified history before discarding any wallet version needed by that history.

## Detached governance for independently held validator keys

The coordinator can collect approvals without holding any validator private keys. Export a public archive with `python -m cryptogenesis.multihost snapshot`, then give each signer the archive and their separately trusted genesis and terminal commitments. Use the same `--archive`, `--expected-chain-id`, and `--expected-tip` on every governance command.

- `python -m cryptogenesis.governance prepare --operation retire_family --payload retirement.json --output request.json` creates a request. A retirement payload takes the form `{"family":"elliptic-curve"}`. The command prints the request ID, eligible validator policies and excluded families.
- `python -m cryptogenesis.governance inspect --request request.json` reconstructs that review from the pinned history. Review the action and approve its exact request ID through the operating team's authorized procedure.
- `python -m cryptogenesis.governance sign --request request.json --approved-request ID --validator ROLE --algorithm ALGORITHM --wallet LOCAL_WALLET --output fragment.json` produces one public approval fragment on the signer host. Each approver signs with the required distinct eligible families. A validator replacement also needs `--purpose proof` from the target validator for every key in the proposed policy, using the retained replacement wallet.
- `python -m cryptogenesis.governance combine --request request.json --approved-request ID --fragment fragment.json --output transaction.json` accepts repeated `--fragment` arguments and checks the complete approval and possession thresholds. Submit the resulting envelope with `python -m cryptogenesis submit --directory COORDINATOR --transaction transaction.json`.

The request and cryptographic receipt bind the reviewed archive state, role, purpose, algorithm and exact transaction. The assembled transaction binds the chain ID, policy epoch, governance nonce, payload and expiry height. Consensus checks it again at inclusion. Return only the public fragments and keep private wallet files with their respective signers.

The approved request anchors the offline review and signing steps to the exact pinned history. The assembled envelope is an ordinary governance transaction. Its on-chain acceptance continues to depend on the chain ID, current state, nonce, epoch and expiry.
