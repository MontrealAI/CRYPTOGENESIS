# SOV monetary research and independent supply audit

[Français](MONETARY-RESEARCH-FR.md) · [Public capability matrix](PUBLIC-TESTNET-MATRIX.md#english)

The public testnet can demonstrate a conserved supply, exact custody and payment for verified work. Its units have no financial value. Real customer demand, independently funded validator coverage, investor returns and the ability of operators to sustain a live network remain unmeasured. The study below preserves the fixed-supply architecture. Its invented budgets and scenarios do not select a financial ceiling, denomination, allocation, reserve or fee policy.

## Which policy bears which cost?

| Mechanism | What it buys | Who bears the shortfall |
| --- | --- | --- |
| Fixed genesis with a liquid or scheduled reserve | The ceiling and all initial custody are auditable immediately. Liquid funds can bridge an early slump. A published schedule limits discretion and makes future releases visible. | A liquid fund can run out early. A scheduled fund can hold money while operators miss payroll. Transferring existing units can enlarge the circulating account balance without changing total supply. |
| Capped progressive issuance | Creates units as security obligations arise under a precommitted schedule. Early custody is smaller. Bitcoin illustrates an initial subsidy alongside fees. | Holders bear scheduled dilution of outstanding units. Under identical purchasing power and release limits, the model buys exactly the same security as a scheduled reserve. [Bitcoin developer guide](https://developer.bitcoin.org/devguide/block_chain.html) |
| Fees, service contracts or continuing issuance | Fees make current users pay for service. A customer-funded availability contract can pay for standby capacity even when no transfers occur. Monero uses continuing nominal block rewards. | Low adoption leaves fees thin. A lapsed contract shifts its risk to operators. Continuing issuance abandons a fixed ceiling and still leaves purchasing-power risk. Bitcoin fee-only incentive research concerns proof of work. Applying it to another consensus requires a separate analysis. [Monero emission](https://www.getmonero.org/resources/moneropedia/tail-emission.html) · [Carlsten et al.](https://economics.princeton.edu/working-papers/on-the-instability-of-bitcoin-without-the-block-reward/) |
| Treasury budget, grants, milestone procurement or prizes | Grants can fund early tools. Escrow can cover a deliverable approved in advance. A prize can invite independent solutions to a testable problem. Public proposals can expose funding decisions to scrutiny. | Upfront grants risk paying for failed outcomes. Prize entrants finance unsuccessful attempts. An escrow requires a solvent sponsor and credible acceptance. Concentrated voting can capture a transparent treasury. NASA uses success-based prizes, NIH requires conflict management, and Decred records public spending proposals. [NASA](https://www.nasa.gov/prizes-challenges-and-crowdsourcing/centennial-challenges/) · [NIH](https://grants.nih.gov/policy-and-compliance/policy-topics/peer-review/coi) · [Decred](https://docs.decred.org/governance/overview/) |

A uniform-price auction can make one allocation price inspectable and favours bidders with capital. Equal grants concentrate identity verification and duplicate-claim risk at enrollment. Paying accepted contributions can widen access for people with skills while excluding people unable to finance work through review. Compare effective access, common ownership after distribution and delivered output per total cost. The US Treasury auction is a comparator for allocation mechanics. Ethereum's EIP-1559 is a useful fee comparator because it distinguishes amounts burned from compensation. Only amounts reaching operators can pay operators. [US Treasury](https://treasurydirect.gov/auctions/how-auctions-work/) · [EIP-1559](https://eips.ethereum.org/EIPS/eip-1559)

## Reproducible downside results

Run from the public source checkout. The first model crosses eight environments with five security policies over twelve periods. The second adds six treasury paths and a working-balance sensitivity. Inputs, full period-by-period fiscal accounts and expected results are retained in the source tree.

```sh
python -m qualification.monetary_stress
python -m qualification.monetary_policy_study qualification/monetary_policy_inputs.json --check qualification/monetary_policy_results.json
python -m unittest discover -s tests -p test_monetary_policy_study.py
```

| Twelve-period scenario | Fees only | Liquid fixed reserve | Scheduled fixed reserve | Capped issuance | Fees plus service |
| --- | ---: | ---: | ---: | ---: | ---: |
| Low adoption | 960 | 360 | 360 | 360 | 600 |
| Purchasing power down 75% | 900 | 750 | 750 | 750 | 540 |
| Low adoption plus a lapsed service contract | 960 | 360 | 360 | 360 | 960 |
| Low adoption, lower purchasing power, higher costs and lapse | 2,100 | 1,950 | 1,950 | 1,950 | 2,100 |

Each entry is cumulative **unpaid security cost**, in abstract cost points. Under low adoption the liquid fund first misses costs in period eight and the scheduled fund in period one. Both use 300 existing units. Capped issuance creates 300. At zero purchasing power native transfers cover zero costs. The service contract in that scenario collects 30 independent cost points per period by assumption. Operator exits, repricing, reserve sales, endogenous fees and market depth are outside this calculation.

| Additional sensitivity | Reproduced outcome |
| --- | --- |
| Treasury income and custody | With 29 opening credits and six service receipts of six each, the treasury ends with 17 available, five in escrow and 25 paid to genuine work. Replacing service receipts with gifts yields the same cash but zero customer revenue. Without either source, three genuine requests go unfunded and four operating credits are in arrears. Making 21 opening credits inaccessible raises arrears to 15. |
| Collusion and ownership | In the twelve-period award model, an approving group that accepts two fabricated claims per period channels 160 of 240 credits to them. Genuine work first misses funding in period five. Ten equally sized wallets imply a largest share of 10% and a concentration index of 0.10 under independent control. Seven wallets under one controller raise them to 70% and 0.52. Undisclosed relationships leave actual concentration unknown. |
| Turnover and holding | Forty assumed external units settled over ten days require mean prefunded principal of zero, four or twelve units for funding at settlement, one day early or three days early. Adding 500 internal transfers measured in units changes gross turnover and leaves all three balances intact. This arithmetic assumes all holding time lies within the observation window. |

## Would anyone use SOV?

| Decision | Evidence that would distinguish useful demand |
| --- | --- |
| Earn | A contributor accepts the task after comparing expected compensation after rejection risk, review delay and delivery cost with a conventional contract. Track unpaid attempts and verification costs. |
| Acquire or spend | An unrelated customer chooses a needed result, operating right or enforceable escrow against a priced alternative. Record compatible rights, total fees, elapsed time, delivery, refunds and renewal. Measure how long the customer actually prefunds. |
| Accept | The seller can reconcile payment, fulfil the obligation and cover expenses. Record realized proceeds after conversion, custody, service and dispute costs. An ordinary invoice, bank payment and signed licence form a credible comparator. |
| Retain | Determine whether users voluntarily keep balances across distinct future purchases. Track repeated arm's-length orders, active liabilities, holding time and concentration with consent. Treasury payroll, fee sponsorship or a promise of future appreciation cannot establish that preference. |

Canada's 2023 merchant survey found 96% acceptance of cash and 89% acceptance of debit and credit cards among surveyed small and medium-sized businesses. FedNow also supports instant US bank-account payments through participating institutions. Test whether a portable operating right or machine-verifiable acceptance reduces a customer's total cost relative to available services. The public meter's numerical result can already be reproduced with SQLite. [Bank of Canada](https://www.bankofcanada.ca/2024/03/staff-discussion-paper-2024-2/) · [Federal Reserve](https://www.federalreserve.gov/paymentsystems/fednow_about.htm) · [Meter study](PRODUCTIVE-FRONTIER.md)

## Public transparency and audit procedure

| Publish for the same cutoff | How an independent reader checks it |
| --- | --- |
| Chain ID, genesis commitment, height, final block and state root | Obtain the expected pins from a separately trusted channel. Verify each certificate and state transition up to exactly that cutoff. Record the verifier revision. |
| Ceiling, denomination and allocation | Sum all opening account amounts in integer base units. Compare with the committed ceiling and inspect decimal places separately. Report each role and authorization policy in the enrollment under review. |
| Custody and circulation convention | At each height sum account, Wasm, EVM and Job custody. The circulation report excludes the original reserve, treasury, governed budgets, sponsored pool cash, unvested principal, contract balances and Job escrow from eligible account holdings. Each exclusion is counted once. Unlocked holdings can still be unavailable due to lost keys, common control or off-chain obligations. Economic free float requires additional evidence. |
| Reserve and treasury | Reconcile opening original reserve to principal paid, original Job escrow and remaining cash. Identify independent sponsored deposits by source, outstanding Job obligations, cancellations, payouts, annual headroom and treasury outflows. Report recoverable commitments separately from actual cash. |
| Real activity and security coverage | Reconcile each sale to delivery, independent buyer/control, funds origin, refunds and off-chain rebates. Classify program wages, voluntary gifts, treasury moves, related-party and unresolved flows separately. Report operator compensation received, expense evidence in the same purchasing-power unit, funding gap, and payer concentration. |
| Qualification and control | Archive prospective criteria, common-control declarations, independent acceptance and appeal evidence, source-linked settlement, key custody tests and stable duplicate-work identifiers. Publish qualified scope and outstanding independent economic, security, legal and operational reviews. |

For a disposable public meter history, prepare the pinned HARNESS checkout and run the commands below under the documented Linux Compute profile. Set `HISTORY` to a fresh directory for the producer and `HARNESS` to its dependency. For a genuinely independent audit, set `TRUSTED_PINS` to the exact history's separately authenticated pins. A copy retained by the same operator exercises replay while leaving operator independence open. [Build and evidence instructions](PRODUCTIVE-FRONTIER.md) · [Dependency preparation](EVOLUTION-RESEARCH.md#reproduce-the-construction-and-transfer)

```sh
python -m qualification.productive_native run "$HISTORY" --harness "$HARNESS"
python -m qualification.productive_native verify "$HISTORY" --harness "$HARNESS" --pins "$TRUSTED_PINS"
python -m cryptogenesis.monetary_audit "$HISTORY/genesis.json" "$HISTORY/seals" --pins "$TRUSTED_PINS" --account worker-0 > supply.json
python -m cryptogenesis.monetary_activity "$HISTORY" --pins "$TRUSTED_PINS" > activity.json
```

The activity report and public explorer count fees actually charged. For Prague V5, they read the exact Compute receipt at its certified position, after any refund of unused gas. They count each charge separately from principal, including sponsored calls and certified reverts.

An 11-block public meter rehearsal reconciled every checkpoint and authenticated the worker balance. Its 38 gross units comprised a five-unit original award, a 19-unit licence, seven units assigned to the contribution pool and a seven-unit sponsored award. Fees were accounted for separately. The licence had no independent sales dossier. Reviewed external net was zero and financially valuable activity was zero. This history and the two-block public explorer have separate identities. These results leave the choice of financial parameters and activation with the owner after independent review.
