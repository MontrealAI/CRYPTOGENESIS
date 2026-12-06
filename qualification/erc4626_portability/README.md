# Signed ERC-4626 engine comparison

The [registered fixture](https://github.com/MontrealAI/CRYPTOGENESIS/tree/16e573a0e6b27df6156c424a1bf393824dde49e7/qualification/erc4626_portability) supplies the same 14 application operations for stock EELS, supervised EELS, controlled REVM execution and a live local Geth Prague reference. It executes the original OpenZeppelin Contracts 5.6.1 vault with the ordinary and wide-value TEST fixtures. Each native producer uses signed dual-PQ admission and quorum-certified blocks. The same REVM-produced archive is then replayed keylessly through each native engine, alternating their order between repetitions.

The native comparison checks full EVM receipts, gas, ordered logs, refusal bytes, native fees and audited application state. The Geth arm checks the comparable application effects and keyless accounting with its own signed Ethereum transactions. Native message gas and Geth receipt gas have different accounting boundaries. Timings distinguish native signing, certification, writing public seals, application readback and end-to-end replay. The worker exchange intervals include IPC and worker startup and overlap the other native timing phases. The test uses one administration and valueless assets. Production engine admission and distributed throughput are separate decisions.

The [earlier RC.11 results](https://github.com/MontrealAI/CRYPTOGENESIS/issues/75#issuecomment-7448704533) are retained, including 179.427 s stock, 17.997 s supervised and 0.545 s for Geth 1.17.11 on the earlier ordinary workload. The exact fixture, earlier signature boundaries and raw receipts govern any comparison. The [signed UUPS qualification](https://github.com/MontrealAI/CRYPTOGENESIS/pull/96) supplies the previously attested REVM 43.0.3 worker. It also records the three-engine verification of a separate 16-certificate UUPS history.

## Replay the hosted evidence

The [qualification workflow](../../.github/workflows/revm-vault-comparison.yml) publishes the archive and signed GitHub provenance. After authenticating a downloaded archive, install the [immutable RC.12 wheel](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) and its hash-pinned `prague-python-lock.txt` in a fresh Linux x86-64 CPython 3.12 environment. Set `vault_python` to that environment’s Python executable and `vault_libcrypto` to the verified OpenSSL 3.5+ library. The installed runtime is used for native cryptographic and consensus behavior. The staged driver supplies the separate qualification code.

```sh
launch='import sys,runpy,qualification; qualification.__path__=[sys.argv.pop(1),*qualification.__path__]; runpy.run_module("qualification.erc4626_portability.comparison",run_name="__main__")'
"$vault_python" -I -B -c "$launch" "$PWD/driver/qualification" \
  --wheel "$vault_wheel" --worker "$PWD/worker" --libcrypto "$vault_libcrypto" \
  verify --production-sha256 "$trusted_production_sha256" \
  --result "$PWD/fresh-replay" "$PWD/production"
```

Select the report pin from authenticated evidence. For fresh production, the workflow downloads the pinned Geth binary and OpenZeppelin source, then compiles both fixtures and signs the three native lanes. It refuses an altered report pin before opening the replay archive.

## Français

Le scénario d’origine exerce les mêmes 14 opérations ERC-4626 sur EELS de référence, EELS supervisé, REVM et Geth Prague. Le rejeu utilise les mêmes certificats natifs dans les trois moteurs et s’exécute sans clé de signature. Les mesures séparent la signature, la certification, l’écriture des preuves, les lectures applicatives et le rejeu. Les unités d’essai sont sans valeur. Les résultats de Geth couvrent un réseau local avec ses propres signatures et règles de gaz. [Qualification signée UUPS](https://github.com/MontrealAI/CRYPTOGENESIS/pull/96) · [Mesures antérieures](https://github.com/MontrealAI/CRYPTOGENESIS/issues/75#issuecomment-7448704533)
