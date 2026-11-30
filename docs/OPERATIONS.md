# Operating the local reference network

This guide covers the v0.1.0 research implementation. Use generated test keys and
test balances. The reference transport intentionally binds to `127.0.0.1`; do
not expose it as a public blockchain endpoint. All four local validators and
their wallets are controlled by one operator on one host.

## 1. Check the environment

Use Python 3.12 or newer on Linux or macOS, with OpenSSL 3.5 or newer available
on `PATH`. Its default provider must expose Ed25519, ML-DSA-65, and
SLH-DSA-SHA2-128f. There are no third-party Python runtime dependencies.

From the repository root:

```bash
python -m cryptogenesis doctor
python -m cryptogenesis modelcheck
python -m unittest discover -v
```

If `doctor` reports an unsupported executable or missing primitive, install a
suitable OpenSSL build using its official distribution or your operating
system's package manager and correct `PATH`. Do not disable the checks or
substitute a simulated verifier.

`modelcheck` runs the deterministic finite authorization and quorum model using
the standard library. Its `all_passed` result requires the stated invariants
and the expected counterexamples to stronger false claims. It does not check
real signatures or prove implementation correctness or network liveness. Read
[the model's scope and assumptions](VERIFICATION.md) alongside its report.

## 2. Run the self-contained experiment

```bash
python -m cryptogenesis demo --directory runs/genesis
python -m cryptogenesis verify runs/genesis/public/ledger.jsonl
```

The directory must be new or empty. Existing research data is not silently
reset. The demo owns the lifetime of its four validator processes and writes
its report and public certified history under `public/`.

The report distinguishes the actual local network from an isolated laboratory
that assumes an attacker can forge a signature family. Simulation is not
evidence that an algorithm was mathematically broken; it tests authorization
and migration rules under the stated assumption.

### Verify completeness and independent trust

The replay verifier checks signatures, certificates, transitions, and
commitments from the included genesis. An archive has a
`cryptogenesis.archive.v1` header, certified block records, and a mandatory
`cryptogenesis.archive.end.v1` footer containing the replayed `chain_id`,
`height`, and `tip`. Every record ends with a newline. A missing footer,
inconsistent footer, or any content after the footer is rejected. Verification
is bounded to 10,000 blocks and 64 MiB, with bounded individual records.

The footer identifies a complete file, but is not an independently authenticated
statement of which history you should trust. Someone who can replace the file
can also replace its footer. **Internal consistency and completeness are not
independent trust anchors.**

Use a checkpoint from a separately trusted source:

```bash
python -m cryptogenesis verify runs/genesis/public/ledger.jsonl --checkpoint trusted/checkpoint.json
```

The checkpoint file has exactly these fields. The following is a schema example,
not an actual checkpoint; replace both commitment strings and the example height
with independently verified values:

```json
{
  "schema": 1,
  "chain_id": "REPLACE_WITH_INDEPENDENTLY_TRUSTED_CHAIN_ID",
  "height": 1,
  "block_id": "REPLACE_WITH_INDEPENDENTLY_TRUSTED_BLOCK_ID_AT_THAT_HEIGHT"
}
```

`--checkpoint` pins the chain and the block at that height. An archive must reach
the checkpoint and match it, but may contain later valid blocks. This supports
an independently trusted prefix without requiring a new checkpoint for every
subsequent block. Height zero only anchors genesis. No timestamp, maximum age,
trusted-source discovery, or freshness assessment is implemented.

To require an exact final tip as well, supply its independent commitment:

```bash
python -m cryptogenesis verify runs/genesis/public/ledger.jsonl --expected-chain-id TRUSTED_CHAIN_ID --expected-tip TRUSTED_FINAL_TIP
```

Replace the two placeholders with commitments obtained independently of the
archive being checked. `--expected-chain-id` pins genesis identity;
`--expected-tip` compares the terminal tip of the complete archive. These options
can also be combined with `--checkpoint` when both a prefix checkpoint and an
exact final result are required.

The JSON verification receipt distinguishes the checks performed:

| Field | Meaning |
| --- | --- |
| `verified` | The archive replay and all supplied comparisons succeeded. |
| `supplied_anchor_checked` | At least one chain ID, terminal tip, or checkpoint was supplied and checked. |
| `history_anchor_checked` | A non-genesis history was replayed and an expected terminal tip or a checkpoint above height zero was checked. |
| `checkpoint_height` | The supplied checkpoint's height, or `null` when none was supplied. |
| `terminal_tip_checked` | `--expected-tip` was supplied and matched the archive's final tip. |
| `anchor_freshness_verified` | Always `false`; the tool does not establish when or how an anchor became trustworthy. |

These fields report comparisons, not independent verification of the source
that provided the expected values.

If enough formerly accepted signature families become forgeable over time, an
attacker can create an alternative history that passes genesis-only replay.
Retiring a family does not retroactively strengthen every old certificate.
Continuing honest nodes rely on intact heads and vote locks; new or recovering
nodes need a sufficiently recent, independently trusted checkpoint. A stale
checkpoint may leave later historical authority exposed as signature families
fail. Copying the archive's own claimed tip into `--expected-tip` does not
resolve this trust problem. The demo writes `public/checkpoint.json` as export
material; receiving it in the same untrusted bundle as the archive does not
create independent trust.

For a read-only view:

```bash
python -m cryptogenesis dashboard --directory runs/genesis --port 8787
```

Open `http://127.0.0.1:8787`. Stop the foreground server with Ctrl+C. The dashboard
is a view of run data, not a wallet or an administrative signing interface.
It replays the archive, pins the run's local genesis when available, and checks
the report's network state against that replay. A report supplied with the same
bundle supplies a consistency check, not independent historical trust. The
dashboard labels the absence of a historical checkpoint. To supply one:

```bash
python -m cryptogenesis dashboard --directory runs/genesis --port 8787 --checkpoint trusted/checkpoint.json
```

The checkpoint has the same semantics as `verify --checkpoint`: a matching
declared height is not a verified freshness claim.

## 3. Start an interactive network

Initialize another empty directory:

```bash
python -m cryptogenesis init --directory runs/localnet
python -m cryptogenesis network --directory runs/localnet --base-port 8761
```

Leave the network command running. It starts four separate processes on
consecutive local ports, beginning at 8761. The default fixture contains the
`alice` and `bob` test accounts and four validator identities. Resolve a port
conflict by choosing another unused local port range.

In a second terminal at the repository root:

```bash
python -m cryptogenesis status --directory runs/localnet
python -m cryptogenesis transfer --directory runs/localnet --sender alice --recipient bob --amount 10
python -m cryptogenesis status --directory runs/localnet
```

The coordinator proposes a transaction; validators independently re-execute and
check it. Acceptance requires three distinct valid validator approvals, each
satisfying its current signature-family policy. A coordinator cannot create a
valid certificate merely by returning a success message.

Test family retirement and account migration:

```bash
python -m cryptogenesis retire --directory runs/localnet --family elliptic-curve
python -m cryptogenesis rotate --directory runs/localnet --account alice
python -m cryptogenesis transfer --directory runs/localnet --sender alice --recipient bob --amount 10
python -m cryptogenesis status --directory runs/localnet
```

Retirement is a governance operation authenticated by the validator quorum. It
does not lower authorization thresholds. A default 2-of-3 policy becomes
effectively 2-of-2 after one family is excluded. Account rotation installs keys
for the remaining allowed families with a higher policy version, requiring
old-policy authorization and possession of the new keys. A retired family
cannot enter a new policy.

The fixed allowlist cannot provide two active distinct families after two of its
three families have been retired. Do not expect a second retirement to invent
an additional primitive. Adding a reviewed replacement is separate protocol
work. Nondefault policies can also become unavailable sooner: a 3-of-3 account
cannot meet its original threshold after losing one family.

## 4. Submit signed transactions and recover interrupted delivery

`transfer`, `retire`, and `rotate` construct and authorize their named local
operations. For an already signed transaction envelope, use:

```bash
python -m cryptogenesis submit --directory runs/localnet --transaction signed-transaction.json
```

This does not sign an arbitrary JSON document or infer permission from its
contents. The envelope must satisfy the [protocol](PROTOCOL.md), including its
chain, actor, nonce, expiry, signatures, and any required proofs or approvals.
Validators re-execute it under the current state.

The coordinator saves the exact block proposal before asking for votes and saves
a verified certificate before requesting delivery. A normal receipt includes:

| Field | What to retain or check |
| --- | --- |
| `height`, `block_id` | The certified block's identity. |
| `certificate_validators` | The distinct validators supplying its valid certificate. |
| `committed_nodes` | Nodes observed synchronized with verified history during delivery. |
| `delivery_complete` | Whether all four nodes were observed synchronized; this is separate from obtaining a valid three-validator certificate. |
| `pending_proposal` | The saved proposal path. |
| `pending_certificate` | The saved certified block path, when a certificate was obtained. |

If delivery is interrupted, first preserve the complete run directory and
restore reachability of the original validators. Use the exact saved path
printed in the receipt or error, replacing the placeholder below:

```bash
python -m cryptogenesis resume --directory runs/localnet --pending PATH_TO_SAVED_CERTIFICATE_OR_PROPOSAL
```

`resume` accepts a saved certified block, block proposal, or signed transaction
envelope. Prefer the retained certificate when available. It verifies the
material against current certified history, redelivers an existing certificate,
or requests votes on the same saved proposal when a certificate is still
missing. It preserves the original transaction signatures. If the material is
already in the verified chain, it synchronizes lagging nodes instead of adding
the transaction again. A conflicting proposal or missing parent history is
rejected.

For account rotation, the operator saves the replacement wallet and the signed
rotation envelope before requesting votes. Keep both the versioned wallet and
the old wallet. The local recovery path activates replacement keys only after
their policy matches the verified current ledger; an old recovery file must
not roll a newer wallet back. Do not rerun a transfer to guess whether it was
committed, or create a different proposal at a height that may already have
votes. An error or missing acknowledgement does not mean no operation occurred.

`resume` does not resolve incompatible durable votes. If fewer than three
validators can support the same valid proposal, stop and inspect the retained
evidence. Clearing locks, changing signatures, or inventing a replacement
proposal is not a recovery procedure.

## 5. Preserve state across restart

Stop the foreground network with Ctrl+C. Restart using the same directory:

```bash
python -m cryptogenesis network --directory runs/localnet --base-port 8761
```

Each validator replays its stored certified blocks from its pinned genesis.
Persisted votes prevent signing a conflicting proposal at a height it has
already voted on. Never delete those votes, replace a database with an older
snapshot, or regenerate keys to make a rejected proposal pass. Storage rollback
can invalidate the safety assumptions.

The coordinator can synchronize a reachable lagging validator using certified
history. A valid certificate establishes the protocol's finality condition even
when a delivery acknowledgement is missing. Preserve pending proposal and
certificate files when investigating an interrupted submission; a request error
does not prove that nothing was signed or committed.

There is no view-change or automatic conflict-resolution protocol. Competing
proposals can split durable votes and halt progress. Restarting does not erase
the conflict. Stop and inspect preserved proposals, votes, and certificates
rather than clearing the safety lock. Fully specified recovery for these cases
is future consensus work.

## Files and local custody

| Material | Treatment |
| --- | --- |
| `public/report.json` | Run observations suitable for review after checking the contents. |
| `public/ledger.jsonl` | Public keys, signed transactions, certified history, and the mandatory completion record. |
| `public/checkpoint.json` | Exported chain/height/block commitment; a trust anchor only if independently trusted and retained. |
| `genesis.json` | Initial public configuration; retain its trusted commitment separately. |
| `wallets/` | Unencrypted local test private keys; keep private. |
| `control.json` | Local control credentials; keep private. |
| Validator databases and vote records | Preserve for restart, replay, and prevention of equivocation. |
| Pending proposals and certificates | Preserve when submission is interrupted or contested. |
| Versioned replacement wallets and rotation envelopes | Preserve together until recovery and wallet activation have been verified. |

Run directories are excluded by `.gitignore`. Do not publish the whole directory
as a ZIP or push its wallets and control file. Sharing `public/` is different
from sharing the complete run.

For a simple consistent backup, stop the network and preserve the complete
private run directory, including validator databases and associated SQLite
files. Do not copy only an actively written database while ignoring its
write-ahead log. Protect backups like the original keys. This release does not
provide encryption at rest, hardware-backed custody, recovery ceremonies, or
production wallet management.

## Research proposals

```bash
python -m cryptogenesis research template > proposal.json
```

Replace every placeholder with the actual hypothesis, capable baseline,
candidate manifest, unchanged security policy, workload, and predeclared
acceptance conditions. Placeholder digests are intentionally invalid.

```bash
python -m cryptogenesis research create --journal runs/research.jsonl --proposal proposal.json
python -m cryptogenesis research list --journal runs/research.jsonl
python -m cryptogenesis research evaluate --journal runs/research.jsonl --proposal-id PROPOSAL_ID --evidence evidence.json
python -m cryptogenesis research export --journal runs/research.jsonl --proposal-id PROPOSAL_ID
```

Use the real identifier printed by `create`. Evidence follows [the research
schema](RESEARCH.md). Estimated results, missing observations, changed policies,
safety failures, and incomparable workloads cannot yield an accepted candidate.
Even `review-ready` does not authorize a ledger change.

The journal retains failures. Keep referenced artifacts and experiment logs
separately, and retain its head digest outside the journal if rollback detection
matters. Manual or local AI may help propose and analyze experiments; no model
or paid service is required.

## Before a wider deployment

Public networking, independently operated validators, complete consensus and
recovery, stronger key custody, transport security, operational monitoring,
denial-of-service analysis, formal assurance, independent audits, and ecosystem
migration remain separate work. Local demonstrations and passing tests do not
establish those properties.

The [24-hour delivery plan](DELIVERY_24H.md) defines the integrated GENESIS
research package and its evidence gates. A deadline does not waive a failed
gate or turn a local reference release into production qualification.
