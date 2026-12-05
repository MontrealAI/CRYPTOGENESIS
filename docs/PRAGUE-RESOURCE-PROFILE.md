# Governed Prague creation resources · Ressources Prague gouvernées

`eels-prague-resource-message-v3` is a separate executable profile. Admission requires the exact sparse predecessor `eels-prague-sparse-message-v2`, the successor specification and dependency lock, the existing governor quorum, the enrolled EVM reviewer, and a motion bound to the exact parent, state root and activation height. The existing v1 and v2 execution modules retain their historical bytes. A signed message names its exact runtime and can execute only as an individual creation or call.

Top-level creation can reserve up to 8,000,000 gas. Ordinary calls retain their 2,000,000-gas limit. The native fee schedule still collects the declared gas reservation, base fee and applicable initialization byte fee. The loader retains the prior initcode/runtime bounds, accessed-address bound, account and storage row limits, application reservation and worker isolation. A local worker deadline or invalid worker response remains an availability error. An EVM revert remains a deterministic execution outcome. The profile sets the EVM `GASLIMIT` environment to the creation envelope and has no Ethereum consensus, public-chain identity, transaction submission or fee-market equivalence claim.

After successful persistent top-level creation, the native receipt records address, execution gas, logs, the existing native runtime commitment and exact runtime byte length. The parent checks the caller-derived CREATE address and the installed state delta before accepting those effects. The returned runtime bytes remain retrievable from the proof-authenticated application record. The successful CREATE receipt carries an empty `output` field. Call and reverted output retain their previous bounded semantics. Replays preserve historical receipt shapes at their original admissions.

Use the pinned Universal Programmability environment including OpenSSL 3.5+ and `sovereign_compute/prague-requirements.txt`. Run the exact associated tests and obtain checkpoint commitments independently.

```sh
python -B -m unittest -v tests.test_prague_resource_execution tests.test_prague_resource_governance
```

For a receipt at a retained checkpoint, use `python -m sovereign_compute.native_cli proof` with `--section receipts` and the transaction ID. Use the same command with `--section evm` and the receipt's contract address for the installed record. Verify both proofs at the separately retained state root, recompute the code commitment with `sovereign_compute.evm.code_commitment`, and check the byte length. The CLI’s `query-evm` path and the checkpoint RPC dispatch static reads using the admitted profile.

## Français

Le profil `eels-prague-resource-message-v3` exige l’admission gouvernée depuis le profil clairsemé précédent, la validation du réviseur EVM et un quorum de gouverneurs. Le message signé précise le profil et la limite de gaz. Une création peut réserver jusqu’à 8 000 000 de gaz, tandis qu’un appel conserve sa limite de 2 000 000. Les limites déterministes de stockage, l’isolation des processus et les frais natifs demeurent appliqués.

Le reçu compact d’une création réussie lie l’adresse calculée, la longueur du code et son engagement. Le code intégral est disponible dans l’enregistrement authentifié. Une preuve du reçu et une preuve du contrat doivent être vérifiées au même point de contrôle de confiance. Les reçus historiques conservent leur format. La commande ci-dessus reproduit les tests du profil et de l’admission.
