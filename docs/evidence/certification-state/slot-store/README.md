# Durable authenticated slot updates

The pilot opens a packed slot snapshot against a retained native Patricia root. It applies bounded updates against an exact predecessor and commits the changed rows and successor root in one SQLite WAL transaction. The update checks the expected successor root before writing and checks the previous value of each touched row before changing it. A second writer with the same old pin was refused. An uncommitted process interruption recovered the exact prior root.

| Dataset | Live words | Durable DB | Packed gzip | Cold store restore | Committed updates |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compiled Job-layout fixture | 50,000 | 4.03 MB | 0.63 MB | 1.562 s | 252 |
| High-entropy control | 50,000 | 4.03 MB | 3.19 MB | 1.428 s | 252 |
| Maximum-depth control | 257 | 32.8 KB | 1.16 KB | 0.007 s | 252 |

A fresh process using the authenticated RC.12 tree implementation rebuilt all three terminal roots from the durable rows. It verified the 257-node proof on the maximum-depth fixture. The compact archive's compression depends on the data. The database, runtime memory, checkpoint transport and certified live-state admission have distinct resource requirements. [Trial](durable-slot-comparison.json) · [Independent readback](stock-readback.json)

The store also followed 14 signed ERC-4626 operations across 19 native certificates. It persisted 41 slot changes for the asset and vault contracts, then reopened both databases at the exact native storage roots. A separate run using the installed public RC.12 wheel reproduced the receipt byte for byte. The trial derives its small slot changes from certified archive states. A live producer can supply incremental execution deltas only after their admission and recovery have been qualified. [Certified vault readback](certified-vault-readback.json)

## Incremental changes between authenticated checkpoints

For an operator with two already authenticated checkpoints and no retained write-set, the delta reader skips subtrees with equal commitments and aligns Patricia branches when an insertion or deletion changes the shape. It enforces the update budget before applying a database transaction. The transaction applies the same predecessor, successor and durable reopening checks as the inherited pilot. The traversal transfers an established trie comparison technique to this native format. [Registered design](DELTA-TRIAL-DESIGN.json) · [Geth difference iterator](https://pkg.go.dev/github.com/ethereum/go-ethereum/trie#NewDifferenceIterator)

| Changed slots in a 50,000-word fixture | Existing scan median | Preloaded maps median | Authenticated delta median |
| --- | ---: | ---: | ---: |
| 1 | 132.45 ms | 13.33 ms | 0.028 ms |
| 252 | 123.88 ms | 13.02 ms | 1.44 ms |
| 2,000 | 151.64 ms | 16.22 ms | 8.94 ms |
| 50,000, follow-up dense control | 305.58 ms | 37.26 ms | 162.57 ms |

The preloaded-map control starts with both full maps already available. It wins the dense comparison. Every candidate delta matched the reference and reproduced the selected root. The 252-update budget refused the dense transition. The synthetic measurements exclude the construction of authenticated trees and disk writes. [Registered measurements](DELTA-MEASUREMENTS.json) · [Dense control](DELTA-DENSE-CONTROL.json)

Three complete signed archive runs per arm included replay, SQLite persistence, cold reopening and receipt generation. The incumbent and candidate medians were **0.664 s and 0.654 s**. All six runs generated the same receipt bytes as the earlier 19-certificate, 14-operation trial. This small complete-path measurement uses one local host and a vault history with two small terminal stores. [Signed archive comparison](DELTA-SIGNED-ARCHIVE.json)

The enrolled 10,000-Job plan still has 57,500 lifecycle operations, 7,500 planned settlements and 2,500 planned cancellations. The compiled funded layout requires at least 50,000 live words and 38,400,000 bytes under the current charging model. The signed reservation is 21,299,200 bytes. The preflight refused before signing. The pilot's writable checkpoint leaves native admission and terminal-state certification open. [Preflight](industrial-preflight.json) · [Original compiled layout](https://github.com/MontrealAI/CRYPTOGENESIS/tree/4a0af1f3635ba3a70c4ec85f39597926e1124e43/docs/evidence/intelligence-transcendence/packed-slot-checkpoints)

## Reproduce the measurements

Use the retained gzipped stock slot fixture and its observation record from the original measured 50,000-word campaign. Run the pilot from the current source checkout with the regular runtime dependencies. The destination directory must be new.

```sh
python -m qualification.slot_store_trial "$stock_archive" "$stock_observation" "$new_output"
```

The delta comparison uses only the standard library for its synthetic arms. For the complete signed comparison, use the retained keyless ERC-4626 archive and its independently held checkpoint. The pinned REVM worker SHA-256 is `182bf0e907d936e852c88143fbcf9cd8113ea99ae9d9ffdeded1e9ed0dd46400`. The six runs write into a new destination.

```sh
python -m qualification.slot_delta_trial
python -m qualification.slot_delta_archive_trial \
  --archive "$signed_archive" --checkpoint "$independent_pin" \
  --output "$new_output" --worker "$revm_worker" --libcrypto "$libcrypto" \
  --report-sha256 c9c0cd03a6a760ca409b70f521670c16e288d3a84b8625a3f02758c7187b363c \
  --maximum-words 27733 --maximum-updates 27733
```

The separate read-only industrial preflight accepts the independently retained plan and layout hashes. It exits with status 2 when the funded lower bound exceeds the signed reservation.

```sh
python -m qualification.agijobmanager_transcendence.state_preflight "$plan" "$layout" \
  --plan-sha256 11296b97e6f390a67d7a4b61b56c7081887355b2577632728846eefb26cad53d \
  --layout-sha256 c913394b5cc95a74cc85b3e5079c2149e0663bb2c849f325c4a6637f15da3311
```

## Français

Le prototype met à jour l’état par lots bornés et enregistre les valeurs modifiées et leur racine dans une transaction SQLite. Il a réalisé 252 mises à jour sur chacun des ensembles de 50 000 mots et a retrouvé les racines attendues après une interruption. Le format SQLite occupait 4,03 Mo dans les deux cas. L’archive de contrôle à forte entropie occupait 3,19 Mo. Le rejeu du scénario ERC-4626 a également persisté 41 modifications d’emplacement et retrouvé les deux racines natives au terme des 19 certificats. Le plan de 10 000 missions est conservé et la réservation signée actuelle a été refusée avant toute signature. L’admission native et le rapprochement terminal restent à qualifier.

Le lecteur incrémental détecte 252 modifications parmi 50 000 mots en 1,44 ms au médian, contre 13,02 ms lorsque les deux cartes d’état sont déjà en mémoire. Lorsque tous les mots changent, les cartes préchargées sont plus rapides. Le rejeu complet sur un même hôte prend environ 0,66 seconde dans les deux versions. Les reçus et les racines concordent.
