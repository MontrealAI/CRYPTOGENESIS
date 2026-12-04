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
python -I qualification/state_transcendence/evidence/benchmark.py --candidate-checkout "$PWD"
python -I qualification/state_transcendence/evidence/checkpoint_composition.py --candidate-checkout "$PWD"
```

Receive a checkpoint separately from the history before trusting a replay. Pass the retained history and Geth trace to `r13-h57-readback.py --history … --geth …`. The h57 checkpoint SHA-256 is `1ff1f5422f2a531735c0314f7339fb5a1de7a41462f33b4c383d5d76219bd7c9`. The h92 checkpoint SHA-256 is `c16671e8756c8c0e348b3614f21943aed0e159a10a398a3179e9136f2b23962c`. Preserve the actual refund at h58. Any signed comparison extends the latest certified head with a new equivalent Job on the original address.

## Measured comparison

Seven local samples per shape used identical six-key additions. The native flat commitment median was 0.152 ms versus 0.625 ms for the new tree at 95 occupied words. The actual V4 operating profile refuses the projected 101-word row. The tree median was 0.983 ms versus 1.526 ms at 1,024 words, and 1.112 ms versus 6.522 ms at 4,096. The flat codec exceeded its structural limit at 12,000 words. EELS 1.17.0 rebuilt its Ethereum trie in 3.641 to 571.173 ms across these shapes. These are isolated in-process measurements of update and commitment, with different commitment constructions. Full-client throughput, storage including disk I/O, and equivalently secured complete operating cost remain unqualified.

Nine retained Geth application cases matched exact state, outcome, return data and gas in the V5 worker. The aggregate worker traffic decreased by 8.29% in those cases. The one-word control increased from 1,143 bytes to 1,212 bytes. Strict operation bounds and both unfavorable results are retained in the raw files.

## Reproduction en français

Installez Python 3.12 ou une version ultérieure, OpenSSL 3.5 ou une version ultérieure avec ML-DSA et SLH-DSA, puis les dépendances épinglées ci-dessus. Exécutez les commandes depuis la révision indiquée dans le dossier. Obtenez séparément une empreinte de point de contrôle de confiance avant de rejouer l’historique. Vérifiez la cohérence des hauteurs 57 et 92, y compris le remboursement à la hauteur 58. Une nouvelle qualification signée doit prolonger la tête certifiée avec une offre équivalente sur l’adresse d’origine.

V5 remplace la limite de 96 emplacements par un arbre authentifié. Un appel est borné à 512 lectures distinctes antérieures et à 256 changements nets, ainsi qu’aux réservations de gas et d’octets. Les droits existants, le code, les soldes, les mots, les nonces et l’horloge Unix certifiée sont préservés à la transition. Les contrats historiques dont les délais utilisent des hauteurs restent dans leur profil historique en l’absence d’une migration qualifiée.

Au contrôle de 95 emplacements, la représentation à plat est plus rapide. L’arbre réduit le coût mesuré des mises à jour pour les états plus grands. Les neuf cas Geth concordent quant à l’état, au résultat, aux données retournées et au gas. Le contrôle à un seul mot utilise davantage d’octets entre le nœud et l’exécuteur. Consultez les résultats bruts et le registre avant toute décision de mise en service.
