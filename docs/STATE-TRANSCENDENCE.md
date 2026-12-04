# SOVEREIGN Ω R13 — Authenticated application storage

**Disposition:** governed valueless research candidate. The immutable release and complete-system gates require separate evidence. The canonical draft is [CRYPTOGENESIS #66](https://github.com/MontrealAI/CRYPTOGENESIS/pull/66).

## Protocol and economic continuity

V4 commits an entire EVM account row with at most 96 populated storage words. Independent keyless replay of height 57 at the original AGIJobManager v1.20.2 address `0xff5bb544a4b8ae23d82f80611d948cfbff64b2b7` verified the 95-word state and the certified refusal. The certified fee was 2,000,003 valueless TEST. The retained corresponding Geth execution used 216,363 gas and reached 101 populated words. Height 58 canceled and refunded the original Job. That history is finalized through height 92 and remains part of the evidence.

V5 is admitted only from the exact V4 certified-time profile. Governance binds the predecessor, replacement specification, dependencies, activation height, and state anchor. Activation checks the existing signed state reservation, preserves every address, word, code, balance and nonce, and commits the new representation. Native dual-PQ transaction authorization, certified Unix-second time, block height, historical profiles, and the V4 app's economic predicates keep their existing meanings. An occupied height-clock deployment still has no qualified generic conversion to Unix-second deadlines.

Each contract commits an immutable compressed binary Patricia tree of its nonzero 256-bit words. Empty and nonempty commitments are distinct. The certified state manifest binds each contract's storage root and count and the aggregate word count. The decoder checks the declared reservations before node retrieval and verifies content commitments, canonical shape, word counts and the reconstructed state index. `native_sdk.storage_proof` and `verify_storage_proof` compose an authenticated account record with a bounded word path, including absence. They require an independently trusted native state root. They do not implement Ethereum's `eth_getProof` format.

A message can read up to 512 distinct predecessor words and apply up to 256 net changed words, with separate account, frame and EVM gas bounds. SSTORE deletion removes the leaf. There is no per-contract occupied-word ceiling in V5. Total state still consumes governed application page and byte reservations. Whole-checkpoint cold recovery still retrieves all referenced objects. The tested design supports bounded word proofs and path-local writes. Distributed page placement and an indefinitely growing operator envelope require additional qualification.

The payer authorizes the maximum gas reservation. Verified execution, including an ordinary EVM revert, settles against measured gas. A verified result that cannot be committed within the signed storage reservation settles its measured gas and retains zero application effects. A deterministic operation-limit refusal without complete execution evidence charges the signed reservation. Only the authenticated payer receives the unused amount. Deployed code retains its separate compilation charge. V5 starts COINBASE warm under [EIP-3651](https://eips.ethereum.org/EIPS/eip-3651).

## Reproduce

Use Python 3.12 or later, OpenSSL 3.5 or later with ML-DSA and SLH-DSA support, the repository's pinned runtime, and the exact reviewed Git tree. Execute from the clone root.

```sh
python -m pip install -r sovereign_compute/requirements.txt -r sovereign_compute/prague-requirements.txt -r cryptogenesis/witness-requirements.txt '.[civilization]'
python -m unittest -v tests.test_evm_storage_tree tests.test_prague_state_worker tests.test_prague_state_governance tests.test_prague_certified_time tests.test_prague_resource_governance tests.test_stellar_domain_escrow
python -I docs/evidence/state-transcendence/evidence/benchmark.py --candidate-checkout "$PWD"
python -I docs/evidence/state-transcendence/evidence/checkpoint_composition.py --candidate-checkout "$PWD"
```

The local regression suite passed all 872 executed tests. The SoftHSM custody class was unavailable because this environment lacked `libsofthsm2`. [Regression summary](evidence/state-transcendence/evidence/local-full-regression.json)

Receive a checkpoint separately from the history before trusting a replay. Pass the retained history and Geth trace to `r13-h57-readback.py --history … --geth …`. The h57 checkpoint SHA-256 is `1ff1f5422f2a531735c0314f7339fb5a1de7a41462f33b4c383d5d76219bd7c9`. The h92 checkpoint SHA-256 is `c16671e8756c8c0e348b3614f21943aed0e159a10a398a3179e9136f2b23962c`. Preserve the actual refund at h58. Any signed comparison extends the latest certified head with a new equivalent Job on the original address.

## Certified original Manager continuation

| Height | Certified result |
| --- | --- |
| 95 | The funded Job 3 assignment refused under V4. The original Manager remained at 95 words and paid 2,000,003 TEST. |
| 96 | Signed governance admitted V5. Migration reconciled 200 populated words across all existing EVM accounts and retained the funded Job. |
| 97 | The same caller, Job, calldata and gas reservation succeeded in V5. The original Manager reached 101 populated words. The receipt settled 213,863 gas and 213,866 TEST, releasing 1,786,137 TEST from the reservation. |
| 107 | Three separate Jobs were funded, assigned, submitted and paid on the original Manager. It reached 143 words. |
| 110 | Cancellation refunded exactly seven micro-units of the valueless fixture token. |
| 113–115 | Assigned-job expiry under the original 3,600-second rule refused at D−1 and D and refunded at D+1. |
| 121–123 | Stale-dispute resolution under the original 1,209,600-second rule refused at D−1 and D and completed at D+1. The Manager retained 164 words and zero outstanding escrow or bond liabilities. |

The h123 terminal checkpoint SHA-256 is `c387ee652ace74a191ab5aedfae46beeb04b2016f68c7d5a41d016a9614298ff`. The public verification contract and commands are in [VERIFY-PUBLIC.md](evidence/state-transcendence/evidence/same-instance/VERIFY-PUBLIC.md). Fresh installed-wheel replay independently verified all 123 heights and reproduced the matched migration, three payouts, exact gas accounting and terminal liabilities. This lane uses accelerated certified Unix time, sequential signed Jobs and common administrative control.

The three completion receipts record distinct completion NFTs for the employer. The complete forward extension preserved 1,000,260,544 TEST and 242,000,000 valueless token micro-units. It released 48,848,248 TEST of unused signed gas reservations and charged 11,151,842 TEST net across 30 calls. That total includes the unsuccessful V4 assignment. Simulated asset flows have zero external receipts.

The standalone same-Manager archive has SHA-256 `978ff86fc15180f84a7634d2548ae7f08c8146f6737ac5da79b54ce0c845ed1c`. It contains the h1–123 public certificate store, verifier, commitments and the source-bound local wheel. The public runtime commit `efb200adc58fe25fece518ad1a0e97bf2b8fd451` has the same Git tree as the executing checkout `ad1c1aa2cb9262182dee5054029baaf8cae14c08`.

## Genuine elapsed-time expiry

A distinct continuously retained clock experiment independently replayed 46 original native certificates from the installed product. At 17:51:14 Toronto time on December 4, 2026, the assigned Job expired 833 certified seconds after its original cutoff. The employer received 11,000,360 mock-token micro-units, consisting of 10,000,000 in escrow and 1,000,360 from the forfeited agent bond. The originally reported 150-second cold-start timeout is preserved. Instrumented recovery observed the unchanged peers become ready in 225.669 seconds.

The retained h46 anchor SHA-256 is `cd9d43aa9e33edf2ca4a3a5131a8a2c971a61968db9ad62ed6eb592180da80ae`. This result establishes physical elapsed-time expiry with one-host clock observation. The separate original one-day settlement still has 100,000,000 mock-token micro-units in escrow. The projected earliest physical-clock attempt remains December 5 at 16:40:42 Toronto time, conditional on the original monotonic schedule and valid certified timestamps.

The separate real-clock archive has SHA-256 `94f7f4652e383f8271563905fab176991ea981d4daa43f68b7ca03adf30397a8` and contains the h1–46 public history, both cold-start outcomes, verification code and clock anchor observations.

## Measured comparison

Seven local samples per shape used identical six-key additions. The native flat commitment median was 0.152 ms versus 0.625 ms for the new tree at 95 occupied words. The actual V4 operating profile refuses the projected 101-word row. The tree median was 0.983 ms versus 1.526 ms at 1,024 words, and 1.112 ms versus 6.522 ms at 4,096. The flat codec exceeded its structural limit at 12,000 words. EELS 1.17.0 rebuilt its Ethereum trie in 3.641 to 571.173 ms across these shapes. These are isolated in-process measurements of update and commitment, with different commitment constructions. Full-client throughput, storage including disk I/O, and equivalently secured complete operating cost remain unqualified.

Nine retained Geth application cases matched exact state, outcome, return data and gas in the V5 worker. The aggregate worker traffic decreased by 8.29% in those cases. The one-word control increased from 1,143 bytes to 1,212 bytes. Strict operation bounds and both unfavorable results are retained in the raw files.

The exact h97 assignment also matched a fresh Geth Prague execution from replayed h96 state. Both used 213,863 gas and produced identical return bytes, three logs and poststate. The detached comparison used the exact observed Unix timestamp. Its trace verified that the application did not read the unmapped block number or history context. The raw prestate, trace and result are in [h97-geth](evidence/state-transcendence/evidence/h97-geth).

## Reproduction en français

Installez Python 3.12 ou une version ultérieure, OpenSSL 3.5 ou une version ultérieure avec ML-DSA et SLH-DSA, puis les dépendances épinglées ci-dessus. Exécutez les commandes depuis la révision indiquée dans le dossier. Obtenez séparément une empreinte de point de contrôle de confiance avant de rejouer l’historique. Vérifiez la cohérence des hauteurs 57 et 92, y compris le remboursement à la hauteur 58. Une nouvelle qualification signée doit prolonger la tête certifiée avec une offre équivalente sur l’adresse d’origine.

V5 remplace la limite de 96 emplacements par un arbre authentifié. Un appel est borné à 512 lectures distinctes antérieures et à 256 changements nets, ainsi qu’aux réservations de gas et d’octets. Les droits existants, le code, les soldes, les mots, les nonces et l’horloge Unix certifiée sont préservés à la transition. Les contrats historiques dont les délais utilisent des hauteurs restent dans leur profil historique en l’absence d’une migration qualifiée.

L’affectation de la même offre financée a échoué à la hauteur 95, puis a réussi à la hauteur 97 après l’activation gouvernée. Le gestionnaire d’origine est passé de 95 à 101 emplacements remplis. Trois offres ont été financées, exécutées et payées. Le même contrat a ensuite exécuté une annulation, un remboursement après expiration et le règlement d’un litige arrivé à échéance. La hauteur 123 a certifié 164 emplacements et un passif nul. Cet essai utilise une horloge certifiée accélérée.

Une expérience distincte a certifié et rejoué l’expiration réelle d’une offre affectée. Le remboursement et le cautionnement acquis totalisaient 11 000 360 micro-unités du jeton d’essai. Le règlement distinct soumis au délai original d’un jour reste à qualifier.

Au contrôle de 95 emplacements, la représentation à plat est plus rapide. L’arbre réduit le coût mesuré des mises à jour pour les états plus grands. Les neuf cas Geth concordent quant à l’état, au résultat, aux données retournées et au gas. Le contrôle à un seul mot utilise davantage d’octets entre le nœud et l’exécuteur. Consultez les résultats bruts et le registre avant toute décision de mise en service.
