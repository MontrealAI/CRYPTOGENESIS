# Service continuity · Continuité du service

[Source #449](https://github.com/MontrealAI/CRYPTOGENESIS/tree/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega) · [Native baseline](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e182f87cda44834c68e74d972fd1a9135703f575) · [ALPHA reader](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ee2d08580578eef0b6042d8393e8376df99952f6/products/alpha-genesis-harness/scripts/verify_sovereign_ecosystem.py)

## Recover a missing Job result

Use the original order ID, sponsor and specification commitment. Supply a separately trusted SHA-256 of the terminal checkpoint including `chain_id`, `height`, `tip` and `state_root`. The four-field ALPHA checkpoint spells `tip` as `block_id`. A mixed checkpoint is refused. Never let the candidate archive choose those values. From the repository root, use the pinned native dependencies in [#449](https://github.com/MontrealAI/CRYPTOGENESIS/blob/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega/native.md).

```sh
python3 -B -m research.service_cash.receipt "$ARCHIVE" "$CHECKPOINT" \
  --expected-sha256 "$EXPECTED" --job "$ORDER" --sponsor "$SPONSOR" --spec "$SPEC"
```

The reader replays the native certificates, verifies a Job page proof against the retained state root and reconciles a fixed-price TEST escrow. It uses the same native record verifier as the pinned ALPHA reader. It does not qualify the full ALPHA operator or prove the work useful. Monetary fields are strings in atomic units. The status describes **that height only**. If verification fails, preserve the original reference, obtain the correct records and do not send another order.

The first submitted order in the retained H5 interruption has 53 TEST in escrow, no payment and no refund. A reviewer with 2 TEST faces a fee of 3. The phase permits review despite a one-unit shortfall. Phase options describe the next height only. The gap uses the account balance before any settlement and ignores other obligations. A zero gap cannot establish consent, available funds, authority or future completion. No retry, signing or submission occurs. The four orders together retain 207 TEST. This is separate from R6 H37, where renewal still lacks 26 payer and 10 reviewer units.

## Check the ALPHA licence receipts

Use the original 5,109,420-byte [post-merge archive](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/actions/runs/47835525732/artifacts/16067980889) while it is retained, or an identical local copy. Its SHA-256 is `ee35e60ae33db97c2d13b4f667a07bcb017357a8ccccb17c370070d5025ce1be`. The verifier checks that digest before opening any member. No local keys, additional network access or new ledger are needed for this command.

```sh
python3 -B -m research.service_cash.alpha_history "$ALPHA_ZIP"
```

The same reader checks a 22-block RC.13 TEST history from [ALPHA #656](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/pull/656). The origin certificate records 11 TEST. Two distinct licence sales of 12,000 TEST each fund a successor of 3,200 TEST each. Every sale is reconciled separately, including fees, expenses, refunds, amounts held for refunds and unallocated proceeds. The supply remains 260,544 TEST and the terminal Job escrow is zero. This reproduces a historical fixture using current native code. It does not reinstall the release or qualify real commercial demand. Institutional payment routes, milestone plans and metered Jobs stay outside this reader.

## Protect finite readiness without counting future fees

Use `data/slates.jsonl` from the retained #449 kit or regenerate it with [dispatch.cjs](https://github.com/MontrealAI/CRYPTOGENESIS/blob/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega/dispatch.cjs) and the pinned baseline. The reader requires the original stream digest.

```sh
python3 -B -m unittest research.service_cash.test_continuity research.service_cash.test_coverage
python3 -B -m research.service_cash.readiness "$STREAM"
```

This exploratory extension uses #449's self-funded reviewer with 144 units, 384 separate markets and 12 periods per market. The original fixed and flexible choices fund 352 and 428 orders. Fee income alone covers 2 of 384 flexible markets. Including 120 units up front covers 373 markets if all fees are usable immediately.

For an optional new order, let **u** be the observed current cost multiplier (1 or 2) and **n** the number of remaining periods including today. Preserve existing liabilities first. Protect **10u + 20(n−1)** for readiness, then require **u** more for the new service. No future sale, fee or release of escrow counts as available money. Each decision uses only the current observation and a bound on future costs. The bound is exact in this model because all remaining periods could have multiplier 2.

| Opening per market · Solde par marché | Fixed · Groupe fixe | Choice · Libre choix | Scope · Portée |
| ---: | ---: | ---: | --- |
| 230 | 345 | 418 | First multiplier observed at 1 · Premier multiplicateur connu de 1 |
| 231 | 352 | 428 | First multiplier observed at 1 · Premier multiplicateur connu de 1 |
| 240 | 352 | 428 | Readiness before first observation · Disponibilité avant la première observation |
| 264 | 352 | 428 | Includes up to 12 dispatches at multiplier 2 · Jusqu’à 12 commandes au multiplicateur 2 |

All four rows protect readiness on all 384 original paths with **zero fee credit**. All start at multiplier 1. At 230, 12 flexible orders were declined and two later orders became affordable. At 231 the entire original schedule survives. At multiplier 2 throughout, 240 protects only readiness, whereas 264 also funds all 12 dispatches if eligible. These units are hypothetical. Nothing funds a real service, moves reserves, changes an existing contract or certifies perpetual operation.

## Retrouver un résultat et protéger la disponibilité

Pour retrouver un travail, utilisez la première commande ci-dessus avec l’identifiant d’origine, le compte du commanditaire et l’empreinte du devis. Obtenez l’empreinte SHA-256 du point de contrôle auprès d’une source indépendante. La vérification porte sur le travail à prix fixe et sur la hauteur indiquée. En cas de doute, conservez la référence et récupérez les pièces manquantes. **Ne renvoyez pas la commande.**

À la hauteur 5, les 53 TEST du premier travail soumis restent en dépôt. Aucun paiement ni remboursement n’a eu lieu. La personne chargée de la révision dispose de 2 TEST pour des frais de 3. Les quatre dépôts totalisent 207 TEST. Une option affichée pour la prochaine hauteur ne garantit ni les fonds libres, ni le consentement, ni l’autorisation. Dans l’essai distinct R6, à la hauteur 37, il manque toujours 26 TEST au commanditaire et 10 à la personne chargée de la révision.

Pour vérifier les ventes de licences, exécutez la commande `alpha_history` avec l’archive originale du projet ALPHA. Le lecteur vérifie les 22 blocs et le certificat du premier travail, payé 11 TEST. Chacune des deux ventes distinctes de 12 000 TEST finance un nouveau travail de 3 200 TEST. Les frais, les dépenses, les remboursements et les réserves pour remboursement sont comptés séparément. Les 260 544 TEST sont conservés et tous les dépôts sont réglés. Il s’agit d’un historique d’essai. Aucune recette commerciale réelle n’est établie.

La dernière série de commandes reproduit les calculs du tableau. Les frais seuls couvrent 2 marchés sur 384. Avant d’accepter une nouvelle commande, préservez les engagements existants et réservez les coûts de disponibilité jusqu’à la fin des 12 périodes. Les 384 marchés observés commencent tous au multiplicateur 1. Dans ces conditions, 231 unités par marché suffisent à préserver les 428 commandes sans compter les frais. Avant de connaître le premier coût, il faut prévoir 240 unités pour garantir la disponibilité. Si les coûts doublent dès le départ et restent à ce niveau, 264 unités couvrent aussi 12 commandes admissibles. Ces montants illustrent un modèle. Ils ne créent aucun droit et ne démontrent aucun financement réel.
