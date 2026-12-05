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

Register and assess matched finalized services using the [paired measurement procedure / procédure de mesure par paires](COMPETITIVE-MEASUREMENT.md).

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

## Français

Les programmes reproduisent les 684 scénarios originaux avec un second calcul entier, puis exécutent 168 cas additionnels. La comparaison de stockage conserve la même racine et exactement les mêmes preuves dans les deux configurations, avant et après restauration. Le profil à huit partitions ne respecte pas le seuil comparatif fixé à l’avance. Les essais Prague comparent les effets d’exécution dans le périmètre déclaré. La qualification Fusaka et la supériorité opérationnelle demandent une preuve distincte. Les commandes ci-dessus produisent les reçus et une décision explicite pour les résultats de recherche. L’adoption opérationnelle et financière reste soumise aux procédures d’autorisation et de qualification correspondantes.
