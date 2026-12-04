# CIVILIZATION 100T Ω — bounded authenticated checkpoint pages

**PASS_MODEL_ONLY**, local research, stacked on #42. No native consensus or monetary changes. Test a dense local pocket and randomly scattered holder state in a logical population of 100,000,000,000,000. Fixture constructs exact balances and nonces from distinct simulated transfer pairs; it does not benchmark signed transaction execution.

Use canonical range subdivisions and validate one bounded checkpoint page at a time, then fold their authenticated commitments to the trusted whole-domain root. The writer refines when either the exception count or canonical encoded page size exceeds the budget. The receiver folds the encoded row lengths and verifies that each subdivision is necessary under one of those budgets. It also bounds compressed and decompressed frame sizes and rejects truncation, oversized expansion, and noncanonical or substituted pages. The original unpaged guard permits 4,096 exceptions. The paged profile budgets 512 exceptions and 256 KiB per frame. The full fixture also constructs an explicit exception map and unpaged comparison in memory, which contributes to its measured RSS.

| Fixture | Changed states | Pages | Raw page bytes | Compressed page bytes | Packed compressed point baseline |
|---|---:|---:|---:|---:|---:|
| Dense local | 8,192 | 57 | 158,405 | 35,832 | 23,328 |
| Scattered | 2,048 | 6 | 91,076 | 25,666 | 15,085 |

Dense unpaged restore refuses its 6,146 exceptions. Both page transports reconstruct the original authenticated root. Both fixtures preserve toy supply and exact individual states. 64 membership-proof checks and 14 negative controls. The packed comparator is exact lossless sorted 24-byte point records with DEFLATE. It wins serialized storage size on both fixtures; it has no equivalent authenticated page/stream verification supplied here. No claim of best compression, speed, novelty, or general advantage. A suitable strong future comparator must include authenticated packed state, database storage, real updates and proof generation, with matched guarantees.

Local producer: 16.65 s, 203,928 KiB peak RSS, CPython 3.13.5, single sandbox observation. Tested Git blobs: source 3ce302b78282c9728a55451c1479da9f373549d6; report a0247a190193baa37697fad3d31b783aa91e7952; range dependency 2a8f87f75f520def76b935b9578d6fc91b3f0f34. No large archive or GPU; the retained report is 1,669 bytes. Exact replay on the pinned hosted runtime will check the deterministic report including compression sizes (which can vary with zlib implementation/version; a mismatch must be investigated, not waived).

```sh
python qualification/bounded_pages.py --verify docs/evidence/bounded-pages/results.json
```

Next: authenticated persistent indexes and incremental updates; native state and obligation completeness; proof verification against independently certified current roots; separate domain authority and economic rights; native adversarial testing and resource measurement under sustained heterogeneous loads. Physical-scale commissioning and financial authorization remain separate. Do not treat a sparse toy population as actual enrolled wallets.

## Français

Restauration authentifiée par pages bornées et compression contrôlée. Deux scénarios de soldes simulés, avec comparaison binaire conventionnelle. La compression binaire est plus petite dans les deux cas. Les résultats valident la subdivision et la restauration du modèle, pas un débit natif de cent mille milliards de participants.
