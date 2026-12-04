# SOVEREIGN Ω · Comparative qualification

**Research evidence for the first comparative increment.** The frozen [qualification contract](../qualification/superiority/contract.json) sets exact semantics, trust boundaries and component margins. The [Atlas extension profile](../qualification/superiority/atlas-profile.json) fixes the extra workload, link and partition parameters. The independent programs preserve unfavorable results. They require Python 3.12+ and the existing pinned Prague environment where indicated.

| Question | Result and scope |
| --- | --- |
| Does the original Atlas reproduce? | A Python implementation recomputes all 684 four-region aggregate cases, compares 15,048 report fields, and independently reconciles 36 owner-run summaries covering 9,999,000 modeled intents. The original Node driver retains its separate full materialized state checks through one million participants. |
| Does the extended workload remain stable? | The 168 extra exact cases include 90% machine participation, 10¹⁵ and 10²⁰ logical populations, heterogeneous regional demand and a correlated 30 AU outage. The report exposes explicit refusals, in-flight work, pending effects and acknowledgments. The rates and link budgets remain assumptions. |
| Is the eight-shard observer layout superior? | Both layouts produced the same sparse root and exact proof bytes for each case, including after snapshot recovery. Eight shards did not meet the registered complete-component cost margin at 1,024 or 4,096 rows. One shard used less time to write both measured populations. |
| Do the measured Prague effects match the Ethereum references? | The native adapter and EthereumJS agreed on 56 bare messages, including Solidity/Vyper application effects. OpenPGP-verified Geth v1.17.11 independently replays 45 original Ethereum state-test roots on the shared Prague fork. Full Fusaka compatibility, complete Ethereum receipts, global settlement performance and commercial superiority remain separate. |
| Does the research result authorize deployment? | The deterministic readiness report checks the supplied evidence and refuses the unsupported eight-shard cost claim. It abstains on operational and financial promotion. |

Fusaka is the production reference for Ethereum on December 4, 2026. Glamsterdam is undergoing testnet qualification. The same-fork Prague comparison is a common-subset experiment. A global Ethereum comparison needs matched authorization, economic finality, state availability, topology and full costs. [Ethereum roadmap](https://ethereum.org/roadmap/) · [Foundation status](https://blog.ethereum.org/2026/12/01/glamsterdam-hoodi-reschedule) · [Geth v1.17.11](https://github.com/ethereum/go-ethereum/releases/tag/v1.17.11)

## Reproduce · Reproduire

Verify the exact Git source and run from the project root. Use fresh output directories so existing measurements remain intact.

```sh
node --max-old-space-size=128 qualification/civilization_population_atlas.mjs \
  --verify docs/evidence/population-atlas/results.json
python -m qualification.superiority.atlas docs/evidence/population-atlas/results.json > atlas.json
state_dir=$(mktemp -d)
python -m qualification.superiority.storage "$state_dir/run" > storage.json
```

For the Ethereum comparisons, use the original public `fixtures_develop.tar.gz` from EEST v4.5.0, SHA-256 `58afb92a0075a2cb7c4dec1281f7cb88b21b02afbedad096b580f3f8cc14c54c`. Verify the Geth Linux builder signature using the separately sourced official fingerprint `FDE5A1A044FA13D2F7ADA019A61A13569BA28146`. The tested Geth archive `geth-alltools-linux-amd64-1.17.11-8f1cb155.tar.gz` hashes to `19e4491eb330572db19152b125360063a7dc7286684c6575831c0b356a0c3e0e`. [Original EEST release](https://github.com/ethereum/execution-spec-tests/releases/tag/v4.5.0) · [Geth builder keys](https://geth.ethereum.org/downloads#openpgp-signatures)

```sh
npm ci --ignore-scripts --no-audit --no-fund --prefix qualification/prague/differential
python -m pip install -r sovereign_compute/prague-requirements.txt
python -m qualification.prague.differential.sparse fixtures_develop.tar.gz \
  qualification/prague/differential --state-test "$(command -v ethereum-spec-evm)" > native-prague.json
python -m qualification.superiority.prague_geth fixtures_develop.tar.gz /path/to/authenticated/evm \
  --expected-evm-sha256 80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8 > geth.json
python -m qualification.superiority.readiness --atlas atlas.json --storage storage.json \
  --native-prague native-prague.json --geth geth.json
```

The storage comparison uses identical ordered fixtures, bounded commits, durable SQLite journaling and a static archive with all writers closed. A fresh instance reads the restored files with ordinary OS cache behavior. Its unavailable-shard control is applied only to the disposable restored copy. There is no network, user custody or native spend authority in this fixture.

### Certified Foundry reads on this candidate

The checkpoint view adds `eth_getTransactionCount` for certified native alias and EVM record nonces. The typed Foundry 1.3.1 call works when it supplies the expected chain ID, zero gas price and identical `input` and `data` aliases. The request still uses an enrolled native `from` alias, an admitted contract and an exact certified block. Raw transaction submission and signing remain outside this read-only interface. The archived operator guides describe their own earlier pinned runtime and retain their original bytes.

```sh
cast call "$VAULT_ADDRESS" 'deposits(address)(uint256)' "$NATIVE_ALIAS" \
  --from "$NATIVE_ALIAS" --rpc-url http://127.0.0.1:8769/ \
  --gas-limit 200000 --gas-price 0 --legacy
```

L’adaptateur de ce candidat lit le nonce certifié et accepte l’appel typé de Foundry dans le profil illustré. La chaîne indiquée doit correspondre au point de contrôle, le prix du gaz doit rester nul et les alias `input` et `data` doivent être identiques. Les guides archivés conservent le profil de leur version.

### Certified Prague checkpoint selectors · Sélecteurs de points de contrôle Prague

Use one JSON-RPC request with an ID and positional parameters. Select the pinned state with `latest`, its exact hex height, `{"blockNumber":"0x2c"}` for height 44, or an EIP-1898 `blockHash` object. Obtain the native checkpoint tuple and `projectedBlockHash` from `sovereign_getCheckpoint` and compare the tuple with the separately retained pin. The projected hash uses a separate domain and matches the event index. Both boolean values of `requireCanonical` select the same certified state. A different well-formed block hash returns `-32001` even when the event index can serve that block’s logs. `safe` and `finalized` remain unsupported. Verify proofs with the native verifier and the separately retained pin. [EIP-1898](https://eips.ethereum.org/EIPS/eip-1898)

The pinned checkpoint serves code, balance, storage, nonce and static `eth_call` requests. `eth_getLogs` and `sovereign_getNativeReceipt` read from the retained event interval. Use `cast rpc` or the generic HTTP provider in Hardhat 3.0.0 with the explicit block object. Encode `inspect(uint64,int64)` using the compiled ABI and supply the call object and block selector to `eth_call`. State changes go through the review of fees, custody and code commitments in the SOVEREIGN wallet. Standard Ethereum block headers and raw transaction submission remain outside this read-only service.

Utiliser une requête JSON-RPC avec identifiant et paramètres positionnels. Sélectionner ce point de contrôle avec `latest`, sa hauteur hexadécimale exacte, `{"blockNumber":"0x2c"}` pour la hauteur 44 ou un objet `blockHash` selon EIP-1898. `sovereign_getCheckpoint` fournit les engagements natifs et `projectedBlockHash`. Comparer les engagements au point de contrôle conservé séparément. L’empreinte dérive de l’identifiant natif et correspond à celle de l’index des événements. Les deux valeurs booléennes de `requireCanonical` sélectionnent le même état certifié. Toute autre empreinte bien formée est refusée avec `-32001`, même si l’index peut servir les journaux du bloc. Les sélecteurs `safe` et `finalized` restent exclus. Pour vérifier une preuve, utiliser le vérificateur natif et le point de contrôle conservé séparément.

Encoder `inspect(uint64,int64)` avec l’ABI du programme puis transmettre l’objet de l’appel et le sélecteur de bloc à `eth_call`. Toute modification de l’état applicatif passe par la revue des frais, de la garde et du code dans le portefeuille SOVEREIGN.

Run `python -m qualification.prague.checkpoint_selectors --help` for the registered comparison against Geth and Anvil. La même commande décrit l’exécution de la comparaison enregistrée sur Geth et Anvil. [Comparison contract · Contrat de comparaison](../qualification/prague/checkpoint-selectors.json)

### Durable research assessment · Évaluation durable des preuves

The local Linux assessment service uses the same deterministic evaluator and a transactional SQLite queue. A campaign manifest uses `schema` value `sovereign.research-campaign.v1`, an `evaluator` object from the `identity` command, and a `receipts` object with the exact SHA-256 of `atlas`, `storage`, `geth` and `native_prague`. An evaluator or receipt change requires a new manifest. Preserve the campaign digest through a channel separate from the queue before submission. The service accepts data and executes its installed evaluator. Its receipts carry no network, signing, operational or financial authority. The exact registered criteria live in the [service profile](../qualification/superiority/campaign-service-profile.json).

```sh
state_dir=/path/to/private-research-state
python -m qualification.superiority.campaigns --state "$state_dir" init
python -m qualification.superiority.campaigns --state "$state_dir" identity
python -m qualification.superiority.campaigns --state "$state_dir" submit manifest.json "$RETAINED_SHA256" \
  --atlas atlas.json --storage storage.json --geth geth.json --native-prague native-prague.json
python -m qualification.superiority.campaigns --state "$state_dir" work --max-jobs 4
python -m qualification.superiority.campaigns --state "$state_dir" verify "$RETAINED_SHA256"
```

`serve` polls the same local queue until interrupted. `pause` and `resume` survive restart. `cancel` preserves a terminal record for queued work. A crash during assessment rolls back its transaction and leaves the job pending. A crash after commit preserves the result even if the worker had not printed it. Reopening and submitting the identical manifest returns the durable disposition. Keep the exact manifest and input bytes for independent reassessment. For recovery, initialize a fresh queue and resubmit against the separately retained digest. Local process separation does not establish independent administration.

Le service Linux conserve les évaluations de recherche dans une file SQLite transactionnelle. Conservez l’empreinte du manifeste par un canal distinct, puis soumettez les quatre reçus exacts. Les commandes `pause`, `resume`, `status`, `cancel` et `verify` conservent ou contrôlent le résultat. Après interruption, le service reprend les demandes dont la transaction était en attente. Ces reçus ne portent aucune autorisation de déploiement, de signature ou de paiement.

## Français

Les programmes reproduisent les 684 scénarios originaux avec un second calcul entier, puis exécutent 168 cas additionnels. La comparaison de stockage conserve la même racine et exactement les mêmes preuves dans les deux configurations, avant et après restauration. Le profil à huit partitions ne respecte pas le seuil comparatif fixé à l’avance. Les essais Prague comparent les effets d’exécution dans le périmètre déclaré. La qualification Fusaka et la supériorité opérationnelle demandent une preuve distincte. Les commandes ci-dessus produisent les reçus et une décision explicite pour les résultats de recherche. L’adoption opérationnelle et financière reste soumise aux procédures d’autorisation et de qualification correspondantes.
