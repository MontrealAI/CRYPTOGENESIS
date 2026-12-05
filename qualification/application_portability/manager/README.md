# AGIJobManager v1.20.2 offline constructor proposal

The tool accepts the exact Solidity bytes at release commit `5d5670df9dbbc79da115e0a44b71989f34df58c1`. It inserts one chain-and-token condition before the existing fallback. Every preceding and following byte stays identical, including the existing Ethereum and development-chain rules, the token-code check, the six-decimal check and the fallback for unsupported chains. The proposal records the insertion offset, both unchanged byte-range digests and the resulting source digest.

This is an offline source gate. The build-input approval carries no native signing, deployment, funding or governance authority. A separately authenticated reviewer policy must identify a reviewer under different administration from the proposer. The tool verifies the pinned policy and the reviewer’s detached Ed25519 signature. Authenticated native checkpoint and public account proof verification, code behavior, and verification of administrative independence remain separate reviewer checks.

## Prepare and verify

Use the public `contracts/AGIJobManager.sol` bytes from the verified release. In a clean directory, provide one file with this exact shape and replace the example values with separately retained fixture pins. Derive the numeric chain from the first 16 hexadecimal digits of the full native chain identity. Use canonical lowercase hexadecimal for the mock-token address and digests. The original Ethereum and development-chain IDs are excluded because their policies already exist in the release.

```json
{
  "schema": "sovereign.agijobmanager.isolated-constructor-scope.v1",
  "environment": "isolated-valueless",
  "native_chain_id": "<native chain commitment>",
  "numeric_chain_id": "<canonical decimal projection>",
  "genesis_state_root": "<genesis state commitment>",
  "proposer_controller": "<enrolled proposer controller ID>",
  "governor_address": "<exact nonzero native governor address>",
  "governor_policy_sha256": "<SHA-256 of canonical public native governor policy JSON>",
  "comparison_freeze_sha256": "<SHA-256 of frozen comparison bytes>",
  "sovereign_revision": "<exact 40-hex SOVEREIGN implementation commit>",
  "token": {
    "address": "<lowercase 20-byte mock-token address>",
    "decimals": 6,
    "runtime_sha256": "<SHA-256 of decoded mock-token runtime bytes>",
    "deployment_checkpoint": {
      "height": 7,
      "block_id": "<retained deployment commitment>",
      "state_root": "<retained deployment state root>"
    },
    "deployment_evidence_sha256": "<SHA-256 of exact mock deployment readback>"
  }
}
```

The governor public account record has exactly `native_chain_id`, `genesis_state_root`, `compute_id` and `policy`. The public policy has native `version`, `threshold` and `keys`. The canonical policy digest uses sorted, compact ASCII JSON without a terminal newline. The account ID determines the native address. The mock deployment readback has exactly `native_chain_id`, `checkpoint`, `address`, `decimals` and `runtime_hex`. Its checkpoint matches the independently retained deployment commitment. The runtime string is lowercase hex without a prefix. Use readbacks obtained from authenticated fixture evidence. The offline gate compares and binds those inputs and leaves native certificate authentication to the reviewer.

```sh
python3 -B manager_constructor_audit.py propose \
  --source /path/to/AGIJobManager.sol \
  --source-sha256 3c0cfc462cc815bd8a432243c221eb6fd210880ec6178509a489265db18f7962 \
  --pins pins.json \
  --governor-public-record governor.json \
  --comparison-freeze comparison-freeze.json \
  --mock-deployment-readback token-deployment.json \
  --output proposal.json
```

The independent reviewer checks the exact release bytes, fixture isolation, genesis pin, governor policy and mock deployment evidence, comparison freeze and implementation revision. Obtain the policy SHA-256 independently from the policy file supplied to the tool. The policy has the following exact fields.

```json
{
  "schema": "sovereign.agijobmanager.isolated-constructor-review-policy.v1",
  "proposer_controller": "<same enrolled proposer controller ID>",
  "reviewer_controller": "<separately administered reviewer controller ID>",
  "reviewer_key_sha256": "<reviewer public Ed25519 key digest>"
}
```

Use `review-message` with the same source, pins and retained evidence inputs, plus `--proposal proposal.json`, `--review-policy-sha256` and `--output review-message.bin`. The reviewer may return a detached signature over those exact binary bytes through the existing independent review process. Verification uses the reviewer’s DER public key and detached signature. Keep private keys in reviewer custody.

Run `audit-approval` with the same common inputs, `--proposal`, `--review-policy-sha256`, `--review-policy policy.json`, `--reviewer-key reviewer.der` and `--approval-signature approval.sig`. If it passes, `export-approved-source` can reuse those arguments and add `--output AGIJobManager.isolated.sol`. Export repeats the checks and refuses to overwrite an existing file. The audit records the full isolated fixture scope. The disposition carries no deployment or signed execution authority and no native governance credit.

The historical R12 Geth readback `r12/app/geth-latest-native-target/RESULT.json` has SHA-256 `d3f52f02ff34b56b899925e0b1cf8272c9ee808f28a9031876f4bdd331a1ce30`. It retains wrong-chain, wrong-token and zero-governor refusals for its own historical fixture. The new source proof preserves the released refusal branch. A later approved build must retain its own separate original-constructor refusal and compare the adapted executable ABI and runtime for the new fixture.

Run the standalone checks with `AGIJOBMANAGER_RELEASE_SOURCE=/path/to/AGIJobManager.sol python3 -B -m unittest -v test_manager_constructor_audit`. They exercise the exact released Solidity and temporary test-only approval keys. They include changes to the source, chain, mock token, governor policy, deployment checkpoint, comparison freeze and implementation revision. They also exercise policy rotation, same-controller rejection, wrong keys, invalid signatures, substituted proposals and output protection. The suite runs no Solidity build or EVM execution.

## Vérification en français

Vérifiez les octets du contrat de la version v1.20.2 et fournissez les engagements de la chaîne d’essai isolée, la politique publique du gouverneur, le point de contrôle du jeton sans valeur, la comparaison figée et la révision du système. La proposition ajoute une seule condition dans le constructeur et préserve le refus d’origine pour les autres chaînes. L’export des sources exige une politique épinglée par un canal indépendant et une signature Ed25519 d’un réviseur relevant d’une autre administration. Cette vérification autorise uniquement l’entrée de compilation isolée. Le déploiement, la signature d’une opération native et le financement exigent leurs propres autorisations.
