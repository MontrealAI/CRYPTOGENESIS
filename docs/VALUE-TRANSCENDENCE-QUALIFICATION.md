# VALUE TRANSCENDENCE Ω

[Français](#français) · [Engineering mandate](https://github.com/MontrealAI/CRYPTOGENESIS/issues/82) · [Measured evidence](evidence/value-transcendence/RC11-AMOUNT-BOUNDARIES.json)

RC.11 bounds native integers at 2⁶³ − 1. The current native wallets and ledger enforce that limit even where Ethereum-shaped quantity reads accept a wider number. This qualification adds a versioned amount representation and reproduces that difference without changing the published release or its canonical history.

## Evidence scorecard

| Claim | Verdict | Observed scope |
| --- | --- | --- |
| Public RC.11 packages install and exercise the released wallet | PASS | Linux x86-64, macOS Arm64 and Windows x64 passed the [public-download verification](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47581915426). |
| RC.11 accepts the larger illustrative values as native scalar amounts | FAIL | Native canonical encoding, decoding, ledger scalar admission, the wallet SDK and the MetaMask handoff preserve the existing limit. |
| Existing Ethereum-shaped quantity helpers recognize unsigned 256-bit quantities | PASS | The RPC helper accepted the representable range and refused 2²⁵⁶. The display converter refused overflow and fractional native atoms. This is the helper boundary. |
| A typed amount can use the existing canonical envelope at 256-bit width | PASS | All 32 stock and flow stress cases and 12 numeric boundary cases reproduced. Checked arithmetic, exact rescaling and distinct asset identities passed focused controls. |
| A wider chain profile settles, certifies and replays end to end | NOT RUN | Current Prague balance effects and Wasm host payments retain their narrower active interfaces. |
| Complete-service superiority and profitable productive compounding | NOT RUN | The retained native flagship needs terminal reconciliation. Comparable finality, costs and received value still require evidence in the [existing comparative program](https://github.com/MontrealAI/CRYPTOGENESIS/issues/72). |

The workloads use the owner’s illustrative 15-quadrillion capitalized value and 128-quintillion annual flow, independent headroom up to 1,000× and precision at 2, 6, 9 and 18 decimal places. Quantities are expressed in the scenario’s own units. The scenarios make no claim about realized wealth or SOV valuation.

## Reproduce

From this checkout with Python 3.12 or later, Node.js and the RC.11 source Git object available:

```sh
python -m unittest -v tests.test_monetary_amounts
python -m qualification.monetary.amount_audit --verify docs/evidence/value-transcendence/RC11-AMOUNT-BOUNDARIES.json
```

The audit byte-checks the listed runtime inputs against the immutable RC.11 source object. The qualification amount carries a dual asset commitment, decimal precision and a canonical unsigned decimal string. Its arithmetic refuses mixed assets, underflow, overflow and precision loss. Multiplication uses a bounded intermediate of at most 512 bits. Passing an amount back through the native bridge still requires the existing v1 range.

The next governed profile must bind each asset ID and precision to an authenticated registry, define monetary caps independently from value representation and qualify new settlement, replay and custody paths. A precision transition must preserve the original histories and exact ownership. The candidate here provides an amount contract and boundary evidence for that work.

## Français

La RC.11 borne les entiers natifs à 2⁶³ − 1. Les portefeuilles natifs et le registre appliquent ce plafond. La lecture des quantités au format Ethereum accepte une plage plus large. Cette qualification reproduit l’écart et éprouve une représentation versionnée des montants sans modifier la RC.11.

| Critère | Verdict | Résultat observé |
| --- | --- | --- |
| Installation publique de la RC.11 | Réussi | Linux x86-64, macOS Arm64 et Windows x64. |
| Admission des grands montants dans le profil natif RC.11 | Échec | Le codec, le registre et les interfaces de portefeuille refusent les montants hors plage. |
| Représentation des montants sur 256 bits | Réussi | Les 32 cas de capacité et les 12 limites numériques concordent. Les exercices de conversion refusent les arrondis et les dépassements. |
| Règlement, certification et rejeu sur chaîne | Non exécuté | Les effets Prague et l’interface de paiement Wasm restent soumis aux limites en vigueur. |
| Supériorité du service complet et rentabilité | Non exécuté | Le rapprochement terminal du mandat industriel, les comparaisons à garanties comparables et les recettes réelles demeurent à établir. |

Le format lie un double engagement d’identité d’actif, la précision et le nombre exact d’unités atomiques. L’admission future doit authentifier les actifs, préserver le plafond d’émission, l’historique et les droits des propriétaires, puis vérifier la comptabilité dans chaque chaîne d’exécution et de reprise.
