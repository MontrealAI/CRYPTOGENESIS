# R19 lifecycle accounting

The calculator accounts for receiver traffic, source ingest, CPU and retained byte-months. It uses published R18 measurements and a reconstructed conventional warm refresh. Both routes account for catalogue distribution and may reuse identical replies. Explicit cost inputs permit strict break-even intervals, including a separate additional-cost range for each eligible portfolio.

The two changed source files use **6,384 compressed bytes** when sent once to a conventional warm reader. One successor proof and snapshot use **3,828 bytes**. Two distinct equally sized proof batches use **7,656 bytes**. The ordinary reader can serve further queries from the verified local cache.

In a modeled two-revision example with one warm reader and one distinct batch per revision, portable delivery uses 11,378 fewer wire bytes and adds 105.837 ms of accounted CPU and 660,346 retained byte-months. At three distinct batches per revision it uses 3,496 more wire bytes. With one batch, the CPU-only normalization requires 152 fresh readers per revision for a strict break-even. These are conditional resource accounts. Personnel, publisher maintenance, energy, deployment, authenticated transport and actual tariffs still require independent direct measurement.

Run from this directory with Python 3.11 or newer.

```sh
python3 lifecycle.py --revisions 2 --warm-readers 1 --warm-batches 1
python3 lifecycle.py --revisions 2 --warm-readers 1 --warm-batches 3
python3 -m unittest -v test_lifecycle test_portfolio
```

The optional `--rates` JSON takes all five keys described below. Use decimal strings for exact decimal inputs.

| Key | Unit |
|---|---|
| `reader_wire_per_gib` | Cost per GiB of reader wire traffic |
| `source_ingest_per_gib` | Cost per GiB of publisher source ingest |
| `cpu_per_second` | Cost per CPU-second |
| `storage_per_gib_month` | Cost per GiB-month |
| `portable_other_minus_exact` | Additional portable cost minus exact cost, once per lifecycle |

For a conditional portfolio decision, supply `--portfolio` and `--rates`. The portfolio JSON keys are `ordinary_exact`, `calibrated_portable` and `cold_portable_warm_exact`. A value of `null` excludes an ineligible strategy. Otherwise supply `[lower, upper]` for all additional costs in the same unit. This replaces the signed additional-cost delta in the portfolio calculation. The selector chooses an eligible plan only when its upper estimate is below each competing lower estimate, or it is the sole eligible plan. Eligibility must be established outside this calculator. It grants no execution authority.

## Français

Le modèle compare l'exécution conventionnelle à chaud, les preuves étalonnées portables et une stratégie mixte. Un lecteur à chaud reçoit une seule fois 6 384 octets comprimés de données modifiées. Deux preuves portables distinctes de taille observée utilisent 7 656 octets. Les seuils économiques dépendent des coûts explicitement fournis. Le modèle s'abstient lorsque les intervalles de coûts se chevauchent. Aucun tarif réel ni avantage économique global n'a été établi.
