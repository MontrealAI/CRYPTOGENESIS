# SOVEREIGN Ω contract and performance qualification

[Français](#français) · [Machine-readable receipts](evidence/contract-performance/) · [REVM adapter](../qualification/revm_prague_reader/) · [Native operator change](https://github.com/MontrealAI/CRYPTOGENESIS/pull/86) · [RC.11 public packages](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.11)

## Certified wide-value vault

Two supervised and two stock validators ran the installed peer over authenticated loopback transport. The OpenZeppelin 5.6.1 vault workload exercised funding of 128 × 10¹⁸ whole mock tokens, a signed delegated withdrawal of 15 × 10¹⁵ mock tokens, an allowance refusal and the terminal redemptions. The four processes certified all 14 application effects and five governed preparation blocks. The native test asset conserved 150,260,000 atomic units. The PSS sampled across the cohort after certified blocks reached 319,528 KiB.

A disposable supervisor stopped before block 13. Its peer used the stock worker, reopened its signing and ledger state at block 14 after a controlled restart, and reached the common block-19 checkpoint. The stock verifier replayed the same history. This test used one host and one administrator. Two initial attempts ended after a peer received SIGKILL. The completed run retained those adverse observations and used the same wheel.

## Cold recovery comparison

| Prague launch | PQ verification | Median wall time |
|---|---|---:|
| Stock | OpenSSL subprocesses | 77.845 s |
| Supervised | OpenSSL subprocesses | 9.697 s |
| Stock | In-process OpenSSL | 66.258 s |
| Supervised | In-process OpenSSL | 5.002 s |

The four arms ran twice in separate processes in rotated order on the same 19 signed seals. Each run included a fresh disk-backed keyless restore and reopened at the exact retained state root. The combined path was 15.56 times faster than the stock path on this workload. Linux peer supervision is opt-in. In-process verification is measured here as a recovery arm.

The earlier comparable local vault execution measurements remain available. Geth 1.17.11 took 0.545 s for the registered lifecycle. Supervised SOVEREIGN took 17.997 s on the local qualification path. The recovery results above compare two SOVEREIGN implementations on one certified archive. Complete independent distributed service comparisons remain open. [Retained local scorecard](https://github.com/MontrealAI/CRYPTOGENESIS/blob/7ed002a3259bc457d2e30864cbb7699b3adf37fc/qualification/erc4626_portability/PERFORMANCE.md)

## Contract coverage

The OpenZeppelin v5.7.0 reference tests used the GitHub-verified commit `cab19933c33c2ad1d4c7a84864a3601dddfd16f3`, solc 0.8.35 and the upstream Hardhat Osaka environment. The completed reference scopes passed 1,017 cases, including the UUPS proxy suite. The governor and smart-account builds stopped in the compiler. The timelock and access-manager test runs stopped before a terminal verdict. The execution register tracks native coverage against separately certified workloads.

## REVM static execution candidate

REVM 43.0.3 returned the same outcomes, output bytes and gas as EELS for all 14 vault reads at the certified block-19 state. Three rotated runs per arm measured 13,031.986 ms with the stock EELS launcher, 1,332.882 ms with the supervised EELS launcher and 54.533 ms with REVM. Each sample includes the authenticated broker exchange and worker lifecycle. The candidate rejected mutation, nonzero native value and an invalid runtime commitment before requesting state. Signed settlement continues through the existing EELS engine. Generalized signed write effects, exact production isolation and complete distributed comparisons remain open. [REVM v120](https://github.com/bluealloy/revm/releases/tag/v120)

## REVM signed-call comparison

The locked REVM 43.0.3 build matched EELS for all 12 signed zero-native-value calls to existing contracts in the retained ERC-4626 history. The worker returned the same per-call output, gas, ordered logs and authenticated storage changes. The denied allowance withdrawal also matched. EELS continued to apply all state changes and recovered the exact block-19 checkpoint. The two contract deployments were outside the comparison. All 14 earlier static cases passed with the same build, along with three admission controls. The initial clean rebuild hit the runner's memory limit. The completed build used the same lockfile and the previously qualified per-crate optimization settings.

This branch contains the Rust worker, the signed replay comparison and the machine-readable results. Native settlement, contract creation and production activation remain separate qualification work. [Signed-call receipt](evidence/contract-performance/revm-write-shadow.json) · [Static regression](evidence/contract-performance/revm-write-shadow-static-regression.json) · [Admission controls](evidence/contract-performance/revm-write-shadow-controls.json)

## Français

Quatre validateurs installés, dont deux avec superviseur, ont certifié les quatorze effets du coffre et les dix-neuf blocs de l’essai. Après l’arrêt d’un superviseur, le validateur concerné a utilisé le lanceur standard, puis a redémarré au même point de contrôle au bloc 14. L’essai se déroulait sur une seule machine.

La médiane de restauration d’un même historique est passée de 77,845 s à 5,002 s avec le superviseur et la vérification OpenSSL en mémoire. Les huit restaurations ont retrouvé le même état certifié sans clé de signature. Les résultats des essais OpenZeppelin de référence et les effets certifiés nativement sont consignés séparément.

REVM 43.0.3 a reproduit les résultats et le gaz des quatorze lectures du coffre. La médiane est de 54,533 ms sur l’ensemble des lectures contre 1 332,882 ms avec EELS supervisé. Le règlement signé continue d’utiliser EELS.

Sur l’historique certifié du coffre ERC-4626, REVM 43.0.3 a reproduit la sortie, le gaz, l’ordre des journaux et les modifications de stockage authentifiées des douze appels signés sans transfert natif. EELS a appliqué les effets et restauré l’état exact au bloc 19. Les quatorze lectures de contrôle ont également réussi avec la même compilation. Le déploiement de contrats, le règlement natif et l’activation demeurent à qualifier.
