# SOV operating scope and evidence

[Public participation guide (English)](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/sov.html) · [Guide public (français)](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/sov-fr.html) · [Capability register (JSON)](sov-operating-scope.json)

The immutable GENESIS ∞ software implements SOV as the native unit of account for the SOVEREIGN Ω ledger. The hosted wallet journeys used **TEST**. The public record tracks constitutional adoption, financial Genesis, production commissioning and public opening individually. The facts below concern the release architecture. Actual operator independence, initial beneficial ownership, legal characterization and any service authorizations remain subject to review of the real operation. [Official release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) · [Public status](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis)

## Opening supply and release evidence

The financial profile validates 1,000,000,000 SOV at Genesis with nine decimals, or exactly 10¹⁸ atoms. Native execution enforces conservation. Transaction fees, validator payouts and spend from a reserve move existing units. The five opening accounts must be distinct. The collector and validator payees are separate from the opening allocation accounts. Opening balances establish quantities and custody bindings. Independently witnessed records establish what actually opens and transfers.

| Allocation | Share | SOV |
| --- | ---: | ---: |
| Frontier reserve | 50% | 500,000,000 |
| Network Security reserve | 20% | 200,000,000 |
| Ecosystem reserve | 15% | 150,000,000 |
| Treasury | 9.78% | 97,800,000 |
| Founder personal allocation | 5.22% | 52,200,000 |

| Property | Evidence |
| --- | --- |
| Native asset identity, exact funding and zero additional issuance | [Opening rules at the release source](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/sov_constitution.py) · [Ledger conservation](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/ledger.py) · [Constitution tests](../tests/test_sov_constitution.py) |
| Signed transfers, fees and certified settlement | [Ledger tests](../tests/test_ledger.py) · [Signed fee and enrollment tests](../tests/test_mainnet_readiness.py) · [Hosted TEST wallet evidence](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#platform-results) |
| Personal custody and owner control | [Browser signer and relay guide](WALLET-BROWSER.md#sov-profile) · [Founder authority tests](../tests/test_founder_authority.py) |
| Exact protected opening and keyless review | [Founding qualification](FOUNDING-QUALIFICATION.md) · [Keyless readback tests](../tests/test_founding_genesis_readback.py) · [Detached software admission tests](../tests/test_repository_financial_admission.py) |

## Review original ownership in the protected session

The founding builder credits all five reviewed accounts directly in the opening state. Account enrollment authenticates signing authority. Review the legal ownership, beneficial rights, custody duties and effective control of each allocation against its actual instruments. An internal role or account credential alone establishes none of those legal facts. For proposed changes, compare the rights and effective times against the exact Genesis candidate before adopting any protected instrument.

The [private review checker](../scripts/check_genesis_ownership.py) reconciles the independently pinned Genesis candidate with an independently pinned ownership and funding review. Run it on the protected workstation against the `genesis-package` directory and the retained review. Obtain both expected commitments through the independently authenticated review channel.

```sh
python scripts/check_genesis_ownership.py /path/to/genesis-package /path/to/private-review.json \
  --expected-review "$NATIVE_REVIEW_PIN" --expected-ownership-review "$OWNERSHIP_REVIEW_PIN"
```

For a new review, use `sovereign.genesis-ownership-and-funding-review.v2` as `schema` and the native review commitment as `genesis_review`. Under `allocations`, include exactly the five role identifiers from `genesis-review.json`. Each role carries `account`, `basis`, `ownership`, `custody` and `control`. Use `direct`, `custody-for-established-beneficiaries` or `discretionary-reserve` for `basis`. Use the repository’s `codec.digest` format for references to the separately retained, authenticated evidence. Keep identities, private agreements and evidence files inside protected storage. Use high-entropy private reference material for commitments that could otherwise reveal predictable data.

Set `financial_assessment` to the commitment to the independent analysis and record its `financial_disposition` as `covered-material-liabilities` or `no-material-liability`. Use an empty `funding` list and `funding_sources` object when the reviewed assessment identifies no material liability. For covered liabilities, prepare the following records.

| Record | Fields and checks |
| --- | --- |
| Each `funding_sources` entry | Key the object by an opaque commitment for each distinct pool of available funds. Include `currency`, `capacity_minor`, `available_from`, `available_through` and `evidence`. Record capacity after deducting other commitments. Each entry needs its own evidence commitment, even when distinct funds appear on the same statement. |
| Each `funding` position | Aggregate by `payer`, `currency` and `due_on`. Include `due_minor`, `authorized_minor`, `evidence` and a `draws` object mapping source commitments to amounts. The schedule requires authorized funding and exact coverage for each position. |

Amounts are integers in the external currency’s minor units. Dates use `YYYY-MM-DD` with inclusive availability bounds. The checker charges each source across all payers and dates and rejects currency mismatches and unavailable funding. For example, two CAD liabilities of 60 and 50 cannot both draw from the same pool of 100, even if their due dates differ. The reviewer must resolve overlapping accounts, facilities and commitments outside the schedule and substantiate legal access to the funds by the payment date. Preserve archived v1 reviews under their original commitment. Their receipt covers individual positions.

After independently reviewing the exact receipt inputs, compute the private commitment in the protected session. Deliver it through the established independent review channel. The checker validates the pinned schedule and returns a limited technical receipt. The authenticated signing, legal review and founding procedures supply their own evidence and decisions.

```sh
python -c 'import sys; from pathlib import Path; from cryptogenesis import codec, wallet; r = wallet.read_json(Path(sys.argv[1])); print(codec.digest(r["schema"], r))' /path/to/private-review.json
```

## Control and economic boundaries

The chartered profile separates personal signing credentials, reserve custody, enrolled validators, governors, the Founder and witness roles. The Founder can exercise chartered controls over institutional spending, mandates and specified network changes. Governors, applicable custodians and other enrolled roles supply the additional approvals the protocol requires. Founder suspension leaves ordinary owner-signed transfers and protocol fee distribution available under the consensus rules. This supports a boundary between control over institutional reserves and ownership of personal native balances. It does not establish that particular validator, software distribution or infrastructure operators are independent in practice. [Founder authority](SOVEREIGN-FOUNDER-AUTHORITY.md) · [Commissioning and recovery](SOVEREIGN-CONTINUITY.md)

The native balance conveys owner-authorized transfer functionality. The core protocol attaches no equity, debt, profit claim, right to reserves or automatic passive yield to holding a balance. The published fee splitter allocates the configured validator share across enrolled seats, carrying fractional remainders and rotating indivisible atoms. Measure service quality and availability separately. The funding architecture requires independently evidenced finite transition coverage and fee-funded steady-state validation. Actual operating fees, expenses, affiliations and funding terms require independent evidence. Programmable assets, exchange positions, bridges, escrow agreements and managed services can establish distinct obligations and must be evaluated on their own facts.

For a proposed discretionary FRONTIER Reserve award, use the [protected value review](FRONTIER-RESERVE-VALUE-REVIEW.md). Keep the prospective plan, shared funds and prior claims, independent outcome evidence and the unchanged native mandate together. The review covers the requested award and leaves the protected authorization in its existing process.

## Capability admission

The register records the function, party exercising control, custody and fee questions, and current scope for each entry. Québec and Canadian connections take priority. US state and federal or EU Member State analyses apply to the extent facts establish a connection. The register documents what has been demonstrated or remains pending. Its schema issues no production permission.

- **Public information and published software.** Static archive, explorer and software distribution. Follow the documented licensing and data-handling scope.
- **Protected founding.** Native transfer, validator enrollment, reserve activation, and any production relay or gateway. Follow the exact founding and opening procedures. Review an operated relay or gateway on its own facts, including pricing, admissions, interventions, logging and routing.
- **TEST and separate review.** Experiments with exchange, bridges, programmable assets, Jobs, escrow and agents retain their evidenced scopes. A separately operated service, community distribution or application uses its own relevant authorization and applicable legal assessment. The existing compute and commerce admission paths bind their specific chain, deployment, software and evidence. [Compute review](../qualification/compute_admission.py) · [Commerce review](../qualification/commerce_admission.py)
- **Third parties.** Identify the parties operating a service and verify their contractual, custody and fee arrangements before attributing any role or protection to an integration.

## Review a material change

Run `python scripts/check_sov_operating_scope.py` to check the register and its repository evidence references. Add `--base <full-commit-id>` for a source comparison. Qualification records changes to the tracked paths for contextual review. A path match identifies material to inspect and a missing match does not resolve untracked business, control, custody, marketing or legal changes.

When an activity or source changes, identify the affected capability and compare the exact source, configuration, operator, jurisdictions, data flow, compensation and documents. Use independent technical review for the affected code and deployment, and obtain scoped independent legal judgment for material legal issues. The legal reviewer should record the covered facts, effective sources, decision, remaining obligations and triggers for reconsideration. Reassess after relevant legal developments, any change to how the system is actually operated and before admitting a materially changed service. Keep acceptance within the existing protected process for the affected activity.

Protect the source evidence for actual roles, beneficial interests, credentials, operator and funding agreements, counsel advice and reserve mandates. Keep these out of the public register. Retain necessary records with role-limited access and approved retention. Document which provider processes connection records. Avoid personal data in permanent ledger records. Publish provenance, operational claims and any required disclosures accurately. Keep archived publications attributable to their original scope.
