# Review validator economics · Examiner l’économie de la validation

[English](#english) · [Français](#français)

## English

Run this read-only calculation with the independently retained chain from the sealed founding package and the exact security-budget bytes identified by the signed economics review. The program first checks the native founding budget against the genesis allocation and policy commitments. Its report always includes the reviewed base, zero fee demand, and zero native purchasing power. An external funding reviewer separately establishes actual costs, liquidity, authority and payment timing.

```sh
python scripts/review_sov_validator_economics.py \
  "$SEALED/genesis.json" "$FINANCIAL_POLICY" "$SECURITY_BUDGET" "$SCENARIOS" \
  --expected-chain "$INDEPENDENT_CHAIN" --expected-budget "$SIGNED_ECONOMICS_PIN"
```

Use `sovereign.validator-security-scenarios.v1` as the `schema`. The `admin_groups` and `payee_groups` objects map each genesis validator seat to a private commitment for its verified administering group or economic beneficiary group. Reuse the same commitment for seats sharing a group. Use JSON `null` while the underlying records are unavailable. The report gives group counts and potential loss of quorum without revealing group commitments. Multiple addresses or signing devices can still belong to a common group.

The `cases` object holds named comparisons. Each case has `fees_bps`, `cost_bps`, `purchasing_power_bps`, `unavailable` and `delayed`. Review the proposed values before relying on them. For step-by-step examples with disposable data, use the [qualification tests](../tests/test_sov_validator_economics.py).

| Input | Calculation |
| --- | --- |
| Demand and delay | Scale the reviewed gross fee floor by `fees_bps`. Set fees to zero in the named `delayed` intervals. |
| Cost and purchasing power | Scale the reviewed validator cost by `cost_bps` and divide by the remaining purchasing-power fraction. Round required atoms up. At zero purchasing power, record any nonzero cost as uncovered with an unknown native-equivalent amount. |
| Outage | Use the native quorum and the `unavailable` seat list. Below quorum, the interval cannot count certified fees or reserve settlement. With quorum, the published splitter still divides by all enrolled seats. |
| Concentration | Compare the verified administrative group sizes to quorum separately from economic payout concentration. Confirm infrastructure, custody and operators using actual independent records. |

`10000` preserves the corresponding reviewed value, including the original cost. These calculations provide evidence for review under the current native budget, payee duties and existing entitlements. The external funding analysis requires actual costs, payable currencies, funding availability and fee evidence. Retain the comparison and any refresh with the signed review in the protected case.

## Français

Ce contrôle hors ligne vérifie le budget fondateur examiné à partir de la genèse scellée, de la politique financière liée à cette chaîne et de l’empreinte indépendante des octets du budget. Il mesure la couverture en unités natives dans le scénario de référence, sans demande de transactions et sans pouvoir d’achat de l’actif natif. D’autres scénarios peuvent examiner des frais reportés, une hausse des coûts, une baisse du pouvoir d’achat et des sièges indisponibles.

Les mêmes commandes s’appliquent. Pour les groupes d’administration et de bénéficiaires, fournir une empreinte privée vérifiée pour chaque siège et réutiliser la même empreinte en cas de groupe commun. Employer `null` tant que les pièces manquent. En l’absence de quorum, le calcul n’attribue aucun frais certifié ni règlement de soutien. Les simulations servent à examiner la couverture selon le budget en vigueur, les droits acquis et les décisions protégées. La couverture en devises externes, le contrôle effectif et les autorisations demandent leur propre examen indépendant.
