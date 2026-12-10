# Review a FRONTIER Reserve award · Examiner une récompense de la réserve FRONTIER

[English](#english) · [Français](#français)

## English

Use this offline check to review a proposed discretionary award under an existing FRONTIER Reserve mandate. It checks realized Capture (FC-C) and incremental Successor (FC-S) outcomes. Discovery, invention and legitimate operating expenditures follow their own approved terms. Historical Jobs and their certified entitlements are evaluated under their original agreements. The new check issues evidence for a protected review. The resulting receipt has `settlement_authorized: false`.

### Run the review

1. Before work, the accountable parties establish the agreement, native recipient and actual owner, paying party, value beneficiary, conflict review, baseline, complete cost budget, enforceable rights, expiry, acceptance and dispute terms. Have the enrolled authority and independent reviewer retain the exact plan commitment and prospective review receipt with its dated funding evidence through the protected channel.
2. At review, the portfolio custodian supplies the current commitment for one reconciled book. The book covers the witnessed checkpoint, actual mandate, balance, fee floor, award history and shared external funding. Verify its chain and mandate against the independently authenticated history and check the current authority, suspension and veto state separately. Keep one current book across reviewers and reserve obligations for the scope. Invalidate superseded books through the approved process, and serialize final reconciliation with authorization so two parallel cases cannot spend against the same stale balance or funding.
3. After observed delivery, the independent reviewer checks actual collection or avoided expenses, comparable quality, costs, retained rights, current valuation and liquidity. Use stable award and benefit IDs across retries and revisions. Reconcile completed awards and native receipts before reviewing a successor or a new award that uses the same funds. Supply independently received commitments, including the result commitment.

```sh
python scripts/check_frontier_reserve_capture.py /protected/plan.json /protected/portfolio.json \
  --plan-pin "$PLAN_PIN" --portfolio-pin "$PORTFOLIO_PIN"

python scripts/check_frontier_reserve_capture.py /protected/plan.json /protected/portfolio.json \
  --plan-pin "$PLAN_PIN" --portfolio-pin "$PORTFOLIO_PIN" \
  --result /protected/result.json --result-pin "$RESULT_PIN"
```

Compute commitments with `codec.digest(record['schema'], record)` inside the protected review system, and deliver them through the enrolled authenticated channel. The local program matches those commitments and checks the data. The review authority authenticates the people, the agreement, the case register and the legal and financial judgments separately. Avoid committing raw beneficiary identities or predictable financial facts to public records. Use high-entropy references and retain their openings privately.

### Prepare the records

Use canonical JSON, integer native atoms and external minor units, integer UTC Unix seconds, and repository-format dual-hash commitments. The synthetic [test records](../tests/test_frontier_reserve_capture.py) show all required fields.

| Record | Content |
| --- | --- |
| `sovereign.frontier-reserve-capture-plan.v1` | Exact chain, source, mandate, payer and reserve account, recipient and owner, named economic beneficiary, distinct independent reviewer, stable award, agreement revision, prospective criterion and method, rights and dispute commitments. The principal plus fee must fit the native ceiling. Set a separate gross external-value ceiling, other-cost budget, strict net hurdle and approval window. Use `parent` and `reused_asset` for FC-S. |
| `sovereign.frontier-reserve-capture-portfolio.v1` | Independently retained checkpoint, latest verified native mandate, available reserve balance, minimum fee, observation and validity bounds, previously reconciled awards and a complete shared external funding schedule. Each prior award identifies its stable benefit, proof, beneficiary, retained asset and certified settlement. |
| `sovereign.frontier-reserve-capture-result.v1` | Exact plan and portfolio commitments, reviewer and acceptance evidence, agreement-bound rights and retained asset, observed cash or expense evidence, like-for-like baseline, work and review dates, exact proposed principal and fee, current valuation and total non-reward costs with evidence. |

For each plan and result, `finance` commits to the independent assessment and lists the exact material positions by unique evidence reference. Match the liability against the jointly reviewed funding position for the actual liable party, currency, amount and due date. Use the expected liabilities in the prospective review and the newly reviewed actual liabilities at settlement, retaining both records. A smaller award can use the current available balance if it remains within the original ceiling. The entire portfolio entries use the [shared funding schedule](SOV-OPERATING-SCOPE.md#review-original-ownership-in-the-protected-session), so one source is charged across all covered payers and dates. A verified position covers the reviewed residual obligation following the independently established recognition, offsets and other charges. The retained analysis must substantiate an empty liability list as well.

Calculate eligible realized value as incremental external cash collected or as the expense actually avoided at equivalent quality. Each comparison carries its observed evidence and matches the pre-approved baseline and method. Count each realized benefit once. Separate comparable costs already reflected in the measured benefit from non-reward delivery, verification, support, incremental obligations and risk costs so each is counted once. Convert the native principal plus fee to external minor units using the independently evidenced rational rate and round up. The retained net must strictly exceed the agreed hurdle after both categories of costs. Refuse unpaid invoices, attributed internal circular flows, stale inputs, missing or substituted rights, unfinanced positions and reused award or benefit references. Overlapping beneficial ownership, commercial causality, equivalent quality and actual liquidity need independent factual review.

After a passing result, the protected custodian, governor quorum and applicable Founder decision still control any payment. Use the applicable current mandate or permit, independently check revocation and veto, recheck amounts including fees at authorization, and reconcile the certified settlement into the authoritative book. Preserve accrued lawful obligations and unrelated ordinary participant transfers. A separate reviewed scope is required for any real-value Jobs, escrow, commerce or automated payment service.

## Français

Ce contrôle hors ligne prépare l’examen d’une récompense discrétionnaire de la réserve FRONTIER. Il couvre une capture réalisée (FC-C) ou un avantage supplémentaire mesuré grâce à la réutilisation d’une capacité conservée (FC-S). La découverte, l’invention et les charges d’exploitation relèvent de leurs propres conditions autorisées. Les travaux historiques conservent les conditions et les droits de leurs accords d’origine. Le reçu porte `settlement_authorized: false`.

1. **Avant le travail**, consigner l’accord exact, la partie qui paie, le propriétaire du compte destinataire, le bénéficiaire économique, le responsable indépendant, la référence de comparaison, les coûts, les droits conservés, l’échéance et les conditions de décision et de contestation. Obtenir l’empreinte du dossier par le canal d’authentification protégé.
2. **Avant l’examen**, rapprocher dans un registre commun le point de contrôle attesté, le mandat en vigueur, le solde, les frais, les récompenses réglées et le financement externe partagé. Sérialiser le rapprochement final et l’autorisation. Reprendre les références stables lors des nouvelles tentatives et invalider les versions remplacées selon la procédure autorisée.
3. **Après la livraison**, établir, par un examen indépendant, les recettes externes effectivement encaissées ou les dépenses réellement évitées à qualité comparable. Vérifier les droits conservés, l’évaluation courante, les frais, les coûts complets et la liquidité disponible par partie, devise et échéance. Le résultat net doit dépasser le seuil fixé avant le travail. Un successeur doit établir un gain supplémentaire grâce à la capacité antérieure déjà conservée.

Les commandes en anglais s’appliquent aux mêmes dossiers et aux mêmes empreintes. Le dépositaire, le quorum de gouvernance et l’autorité du Fondateur vérifient séparément la décision de paiement, les limites, les révocations et le veto applicable. Rapprocher ensuite le règlement certifié du registre protégé. La vérification technique ne tranche aucune question juridique ou fiscale et ne fournit aucune autorisation de produire un effet financier.
