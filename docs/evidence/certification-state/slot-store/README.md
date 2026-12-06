# Durable authenticated slot updates

The pilot opens a packed slot snapshot against a retained native Patricia root. It applies bounded updates against an exact predecessor and commits the changed rows and successor root in one SQLite WAL transaction. The update checks the expected successor root before writing and checks the previous value of each touched row before changing it. A second writer with the same old pin was refused. An uncommitted process interruption recovered the exact prior root.

| Dataset | Live words | Durable DB | Packed gzip | Cold store restore | Committed updates |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compiled Job-layout fixture | 50,000 | 4.03 MB | 0.63 MB | 1.562 s | 252 |
| High-entropy control | 50,000 | 4.03 MB | 3.19 MB | 1.428 s | 252 |
| Maximum-depth control | 257 | 32.8 KB | 1.16 KB | 0.007 s | 252 |

A fresh process using the authenticated RC.12 tree implementation rebuilt all three terminal roots from the durable rows. It verified the 257-node proof on the maximum-depth fixture. The compact archive's compression depends on the data. The database, runtime memory, checkpoint transport and certified live-state admission have distinct resource requirements. [Trial](durable-slot-comparison.json) · [Independent readback](stock-readback.json)

The store also followed 14 signed ERC-4626 operations across 19 native certificates. It persisted 41 slot changes for the asset and vault contracts, then reopened both databases at the exact native storage roots. A separate run using the installed public RC.12 wheel reproduced the receipt byte for byte. The trial derives its small slot changes from certified archive states. A live producer can supply incremental execution deltas only after their admission and recovery have been qualified. [Certified vault readback](certified-vault-readback.json)

The enrolled 10,000-Job plan still has 57,500 lifecycle operations, 7,500 planned settlements and 2,500 planned cancellations. The compiled funded layout requires at least 50,000 live words and 38,400,000 bytes under the current charging model. The signed reservation is 21,299,200 bytes. The preflight refused before signing. The pilot's writable checkpoint leaves native admission and terminal-state certification open. [Preflight](industrial-preflight.json) · [Original compiled layout](https://github.com/MontrealAI/CRYPTOGENESIS/tree/4a0af1f3635ba3a70c4ec85f39597926e1124e43/docs/evidence/intelligence-transcendence/packed-slot-checkpoints)

## Reproduce the measurements

Use the retained gzipped stock slot fixture and its observation record from the original measured 50,000-word campaign. Run the pilot from the current source checkout with the regular runtime dependencies. The destination directory must be new.

```sh
python -m qualification.slot_store_trial "$stock_archive" "$stock_observation" "$new_output"
```

The separate read-only industrial preflight accepts the independently retained plan and layout hashes. It exits with status 2 when the funded lower bound exceeds the signed reservation.

```sh
python -m qualification.agijobmanager_transcendence.state_preflight "$plan" "$layout" \
  --plan-sha256 11296b97e6f390a67d7a4b61b56c7081887355b2577632728846eefb26cad53d \
  --layout-sha256 c913394b5cc95a74cc85b3e5079c2149e0663bb2c849f325c4a6637f15da3311
```

## Français

Le prototype met à jour l’état par lots bornés et enregistre les valeurs modifiées et leur racine dans une transaction SQLite. Il a réalisé 252 mises à jour sur chacun des ensembles de 50 000 mots et a retrouvé les racines attendues après une interruption. Le format SQLite occupait 4,03 Mo dans les deux cas. L’archive de contrôle à forte entropie occupait 3,19 Mo. Le rejeu du scénario ERC-4626 a également persisté 41 modifications d’emplacement et retrouvé les deux racines natives au terme des 19 certificats. Le plan de 10 000 missions est conservé et la réservation signée actuelle a été refusée avant toute signature. L’admission native et le rapprochement terminal restent à qualifier.
