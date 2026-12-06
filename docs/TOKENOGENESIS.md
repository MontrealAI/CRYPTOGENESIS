# TOKENOGENESIS Ω · Availability research R1

[English](#english) · [Français](#français) · [Mandate #87](https://github.com/MontrealAI/CRYPTOGENESIS/issues/87)

## English

TOKENOGENESIS R1 compares five ways to fund an enrolled four-validator service in an offline, valueless laboratory. It uses the RC.12 fee-distribution method directly, constructs payment terms with exact integers, evaluates 81 declared actions and coalition profiles per applicable case, and retains nondominated offers. Eligibility depends on voluntary participation, funded liabilities, separate assumed controllers, strictly preferred service, resistance to the declared coalition incentive and positive modeled surplus. [RC.12 fee method](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/cryptogenesis/ledger.py#L984-L999)

### Run the study and Studio

```sh
freeze=docs/evidence/tokenogenesis/availability-r1/freeze.json
sovereign-tokenogenesis reference
sovereign-tokenogenesis qualify --freeze "$freeze" --format text
sovereign-tokenogenesis replay --freeze "$freeze"
sovereign-tokenogenesis proposal --freeze "$freeze"
sovereign-tokenogenesis studio --freeze "$freeze" --lang en > studio.html
```

Run `python -m qualification.tokenogenesis.cli` from source or use `sovereign-tokenogenesis` from the research wheel. Open `studio.html` locally to inspect each scenario and download the exact JSON. For signed TEST reproduction, use `python -m qualification.tokenogenesis.native_demo create PUBLIC --freeze "$freeze"` and retain its checkpoint output separately. Use `python -m qualification.tokenogenesis.native_demo verify PUBLIC --pin RETAINED-PIN.json --restore FRESH-DIR` on a verifier with compatible OpenSSL and libsodium. The local fixture signs ordinary transfers and restores native certificates without access to its ephemeral signing keys.

### Results and scope

The issue reference reproduced **31 feasible and 113 infeasible outcomes in 144 scenarios**, with 237 exact checks. For costs of 120 and acceptance probabilities of 95% versus 10%, the minimum integer reward was 142 with 568 reserved for four roles. The comparison sets criteria and five calibration cases in the freeze before evaluating ten separately specified confirmation scenarios. All scenarios are synthetic.

| Mechanism | Confirmation cases passed out of 10 |
| --- | ---: |
| RC.12 fee split with a stipulated, otherwise finalized fee stream | 0 |
| Uniform proof bonus | 1 |
| Role-specific proof bonus | 2 |
| Role-specific retainer and proof bonus | 3 |
| Conventional service with a costed, ideal verifier | 3 |

Five cases had no viable offer. The case with stronger outside options required **468** research credits for the retainer and proof contract and **497** for a role-specific bonus alone. Adding the native rail’s **16** TEST atoms of fees raises maximum required funding to **484**, above the original envelope of **480** under a stipulated one-for-one bridge for the fixture. The proposal therefore abstains. A separately funded **500 TEST** demonstration exercised one opening transfer, funded payouts, a refund and collector fees over eight certified blocks. Keyless restoration reproduced the certified state and all 500 TEST. See the scope receipt and the research workflow’s full signed archive. [Confirmation](evidence/tokenogenesis/availability-r1/confirmation.json) · [Funding proposal](evidence/tokenogenesis/availability-r1/proposal.json) · [Native scope](evidence/tokenogenesis/availability-r1/native-scope.json)

The economic model books provider opportunity cost, verification expense and a worst-case dispute reserve. Compensation is a transfer and is excluded from modeled social surplus. A funded fixture exercised every combination of four final receipt dispositions across four seats. The arithmetic proof covers its reservation, conservation and strict-minimum example. The native demonstration used synthetic adjudication followed by ordinary signed transfers. Production measurement of service, age and common failure domains, real external payment, protocol incentive compatibility, on-chain adjudication and governed activation are open. [Model checker](../qualification/tokenogenesis/availability.smt2) · [Solver result](evidence/tokenogenesis/availability-r1/formal.json) · [Settlement transcript](evidence/tokenogenesis/availability-r1/simulation-settlement.json)

### What was inherited

The conditional contract follows the signal-quality question in Holmström’s moral-hazard model. References for separate service, market and policy problems include bilateral-trade feasibility under private information, transaction-fee mechanism design and coadaptive policy research. The exact comparison uses deterministic best responses over a finite action set. [Holmström](https://doi.org/10.2307/3003320) · [Myerson–Satterthwaite](https://doi.org/10.1016/0022-0531(83)90048-0) · [Roughgarden](https://doi.org/10.1145/3674143) · [AI Economist](https://pmc.ncbi.nlm.nih.gov/articles/PMC9067926/)

Protocol references illustrate different obligations and funding sources. Bitcoin includes fees and subsidy in its block reward. Ethereum separates congestion pricing and validator economics. Solana routes base and priority fees differently. Aptos grades stake rewards by proposal performance, and Sui uses a storage fund for continuing retention costs. A complete normalized security-service comparison across chains, Layer 2 systems, staking and procurement remains open. [Bitcoin](https://developer.bitcoin.org/devguide/block_chain.html) · [EIP-1559](https://eips.ethereum.org/EIPS/eip-1559) · [Solana](https://solana.com/developers/docs/core/fees/fee-structure) · [Aptos](https://aptos.dev/network/blockchain/staking) · [Sui](https://docs.sui.io/develop/sui-architecture/tokenomics-overview)

The R1 proposal records nonadopted SOV candidate parameters separately from stock and annual-flow stress values, along with illustrative capacity arithmetic through 100 trillion participants. These are integer accounting fixtures. Empirical calibration, multi-period economic behavior, complete liquidity and reserve qualification, a productive-market successor, live network operation and financial decisions retain their own evidence and authority requirements. [Proposal](evidence/tokenogenesis/availability-r1/proposal.json)

## Français

TOKENOGENESIS R1 compare cinq mécanismes de financement d’un service de disponibilité de quatre validateurs. Le programme réutilise la règle de partage des frais de la RC.12, calcule les offres en entiers exacts, examine 81 profils d’action par cas applicable et conserve les options non dominées. Les critères incluent la participation volontaire, le financement maximal, la séparation déclarée des contrôleurs et l’absence d’écart profitable dans l’espace d’action défini.

```sh
freeze=docs/evidence/tokenogenesis/availability-r1/freeze.json
sovereign-tokenogenesis qualify --freeze "$freeze" --lang fr --format text
sovereign-tokenogenesis studio --freeze "$freeze" --lang fr > studio-fr.html
```

L’étude de référence retrouve **31 cas réalisables sur 144**. Sur les dix cas de confirmation synthétiques, le forfait avec prime sur preuve et le contrat conventionnel réussissent chacun dans trois cas. Cinq cas ne présentent aucune offre viable. Dans le scénario de participation le plus coûteux, le forfait avec preuve réserve **468** crédits et la prime individuelle seule en exige **497**. La réservation complète atteint **484** après l’ajout de **16** unités TEST de frais de règlement. L’enveloppe initiale de **480** est insuffisante et la proposition s’abstient. [Résultats](evidence/tokenogenesis/availability-r1/confirmation.json) · [Proposition](evidence/tokenogenesis/availability-r1/proposal.json)

La démonstration isolée a mobilisé **500 TEST** et certifié huit blocs. La restauration sans clé a retrouvé le même état certifié et les 500 unités. Les décisions d’acceptation du service provenaient de l’expérience simulée. La mesure réelle du service, la constatation de revenus externes, la qualification d’une évolution gouvernée et l’exploitation sur un réseau public demeurent ouvertes. Le rapport HTML s’ouvre localement et permet d’exporter le JSON exact en français et en anglais. [Périmètre natif](evidence/tokenogenesis/availability-r1/native-scope.json) · [Résultat du solveur](evidence/tokenogenesis/availability-r1/formal.json)
