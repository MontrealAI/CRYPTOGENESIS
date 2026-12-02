# SOVEREIGN COMPUTE Ω

This separate research workstream executes signed, valueless applications against a pinned native ledger snapshot. The native ledger and wallet have no dependency on it. Financial chains are excluded from this profile. Native consensus, asset supply, and financial activation retain their existing rules.

## Run and replay

Use Python 3.12 or later, OpenSSL 3.5 or later and libsodium. Use Node.js 22 or later to include the public FRONTIER record.

```sh
python -m pip install -r sovereign_compute/benchmark-requirements.txt
python -m sovereign_compute.benchmark compare.json
python -m sovereign_compute.demonstrate execute run-compute
python -m sovereign_compute.demonstrate replay run-compute \
  --chain-id "$TRUSTED_CHAIN" --native-tip "$TRUSTED_TIP" --app-root "$TRUSTED_APP_ROOT"
```

Record the three pins from a trusted channel before independently replaying transferred evidence. The fixture output supplies a reproducibility check under the same administration. `native-seal.json` binds the actual native round proof. `app-intents.jsonl` contains the signed inputs and `app-receipts.jsonl` records their results. `app-state.json` is the complete bounded state proof, whose `sovereign-compute-state-v1` dual digest must equal the independently supplied state root. The detached replay checks the native certificate, all application receipts and the terminal snapshot.

To use the actual public FRONTIER catalogue, pass `--frontier-source` with a clean checkout at `b82fba472ba58ac0a5618550fa33a5bf7e93920c` of MontrealAI's AGI Alpha Invention Flywheel repository. The program retrieves **Carry checked guarantees through software change**, captures the exact returned bytes and automatically imports a separately scoped, disposable local extension envelope. The source hash, signed envelope and receipt remain distinct files. This exercises public discovery and a no-copy-paste handoff. The protected member route still uses its existing membership, OAuth and paired HARNESS controls. The local run does not exercise those protections, an independently administered reviewer, or beneficiary acceptance.

`python -m sovereign_compute.contribution CAMPAIGN DOCKET TRUST_PINS PRIOR_REVIEW OUTPUT` invokes the existing local Jobs verifier using the stored trust digests. It replays the application and checks the FRONTIER handoff. It emits content-addressed graph links with explicit scope and the preserved pending Contribution 0001 acceptance status. Local technical verification cannot trigger settlement.

## Execution profile v1

- Wasmtime 51.0.0 validates core modules. Network, clocks, model inference and filesystem access have no host imports. The `sovereign` interface exposes `read`, `write`, `emit`, `call`, `owner` and `account`. The two entry points accept five `i64` parameters for sender, operation and three operands. Results are `i64`. Host values use the native signed 63-bit magnitude profile. Wasm arithmetic follows the pinned engine's core semantics and NaNs are canonicalized. Threads, SIMD, relaxed SIMD, multiple memories and memory64 are disabled.
- Applications have bounded module bytes, live instances, table elements, storage words, memory, call depth, events and fuel. Queries cannot modify state or emit events. A child call consumes the parent's fuel budget and takes a separate contract identity. A trap, resource exhaustion or negative execution result rolls back all staged writes and events and charges the bounded call limit in compute units. The nonce advances on an authorized reverted invocation. Compute accounting has no native monetary transfer.
- Every accepted action binds the native genesis, certified tip, app state root and exact per-actor nonce. The actor signs the canonical transcript using its enrolled native policy. A contract upgrade requires the enrolled owner and exact previous code hash, preserves storage and increments the code epoch. This profile uses a pinned native snapshot. It needs a separate qualified migration rule before taking new native epochs or admission into consensus.
- The reference fungible token supports bounded issuance, transfers, compare-and-set allowances and decrementing delegated transfers. The reference collection supports transfer of ordinary items, and issue and revocation of nontransferable credentials. Ownership of either is represented as an application state fact. A legal claim over an external object or intellectual property requires separate evidence and authority.

## Comparison and admission

`benchmark-plan.json` freezes the cases and repetitions. The same debit/credit and insufficient-funds cases run through Wasmtime, Py-EVM Cancun and a direct Python rule. It measures warm engine boundaries with exact integer values and includes both accepted and rejected cases. The direct rule is the strong specialized comparator. The benchmark does not select a production platform across developer accessibility, complex state, lifecycle and ecosystem workloads. Wasm is the candidate here because its host boundary supports general programs while leaving native PQ authorization in the ledger, as does the actual detached replay path. EVM compatibility needs a separate analysis of address rules, precompiles, gas and fork semantics. [Wasmtime determinism](https://docs.wasmtime.dev/examples-deterministic-wasm-execution.html) · [Ethereum Virtual Machine](https://ethereum.org/developers/docs/evm/)

Remaining engineering includes native application transaction admission and authenticated state roots, keeper and fee rules, multi-asset and escrow standards, complete wallet and explorer interfaces, revocable agent policy and model adapters, and a production-neutral Jobs and graph lifecycle. Further qualification requires independent cross-architecture execution, security review, separately administered reviewer acceptance, a real protected FRONTIER member journey, and an externally authorized valueless settlement campaign. No result from this profile authorizes a financial launch.

## Français

Ce volet séparé exécute des applications signées sur un état natif épinglé et sans valeur financière. La chaîne et le portefeuille continuent de fonctionner indépendamment. Exécutez `python -m sovereign_compute.demonstrate execute run-compute` pour obtenir les demandes signées, les reçus et le point de contrôle applicatif. Confirmez les trois empreintes par un canal de confiance, puis relancez la commande `replay` avec ces empreintes. La réserve d’exécution, la profondeur des appels et les accès hôtes sont bornés. En cas d’échec, les écritures et événements applicatifs sont annulés.

Le parcours de référence lit automatiquement le catalogue public de FRONTIER Ω, transmet l’empreinte de la possibilité et rejoue le dossier technique conservé avec le vérificateur AGI Jobs existant. L’acceptation externe de la Contribution 0001 demeure en attente et le règlement est bloqué. Les mécanismes d’accès membre et le jumelage du compagnon HARNESS restent inchangés. Les contrats de référence créent des actifs applicatifs sans modifier l’offre native.
