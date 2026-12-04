# Osaka bounded message qualification

This isolated candidate executes one disposable message on pinned EELS Osaka 2.20.0. It uses the existing contract-state format and syscall sandbox, a separate dependency environment, a 2,000,000 gas limit, at most 16 contract records and one explicit fixture sender. The checked-in Prague profile and its dependency lock are unchanged. This candidate has no path into consensus, native signing or governance activation. The worker's output is a proposed receipt and bounded post-state for comparison.

The contract fixes 13 cases and four controls. All cases compare outcome, return bytes and execution gas against Geth 1.17.11 and EthereumJS 10.1.3. EthereumJS also compares the addressed contract, ordered events, balance, nonce, code and the exercised storage slot. The controls check an unexpected code commitment, excessive input records, value above the supplied balance, and static store refusal with preservation of the contract state. The suite covers CLZ, P256VERIFY, ModExp gas repricing, storage changes, revert, events and contract creation. Full state conformance, Ethereum transaction envelopes, engine APIs, blobs, and authorized native Osaka admission have separate qualification boundaries.

The archived P256 fixture member was taken byte-for-byte from the Execution Specs `tests@v21.0.3` release (commit `391d8a05d5cb182542ac7e7330c858b6ee03f990`) and pinned in the contract. Obtain the signed Geth Linux distribution from its official release and verify the independently published Go Ethereum Linux Builder fingerprint `FDE5A1A044FA13D2F7ADA019A61A13569BA28146`. The replay checks the extracted executable digest as well. [Execution Specs fixtures](https://github.com/ethereum/execution-specs/releases/tag/tests%40v21.0.3) · [Go Ethereum builder keys](https://geth.ethereum.org/downloads#openpgp-signatures)

## Reproduce on Linux x86-64 with CPython 3.12

```bash
python3.12 -m venv /path/to/osaka-env
/path/to/osaka-env/bin/python -m pip install --require-hashes \
  -r qualification/osaka_candidate/linux-x86_64-cp312.lock.txt
npm ci --ignore-scripts --no-audit --no-fund --prefix qualification/osaka_candidate
/path/to/osaka-env/bin/python -m qualification.osaka_candidate.compare \
  --geth /path/to/authenticated/evm --out /path/to/fresh-result
```

The Linux environment requires `libseccomp.so.2`. The preserved failed trial had 12 of 13 matching cases. The valid P-256 case reached a lazy import after the syscall filter denied new filesystem operations. The pinned provider is now initialized with no trial input before applying the same filter. No syscall permission changed. A prior harness launch also recorded that this exact Geth binary may emit its trace summary on stderr. The current harness saves both streams.

The `SOVEREIGN Osaka message candidate` GitHub workflow builds and installs a wheel from the exact reviewed source. It checks the reference archive digest, verifies its detached signature against the pinned builder fingerprint, and checks the extracted executable digest. The workflow uploads raw comparison receipts and the source and wheel identities. It runs in a disposable Linux runner with read-only repository access.

## Français

Ce candidat isolé compare un message Osaka à Geth et à EthereumJS. Le registre fixe 13 cas et quatre contrôles, avec comparaison des résultats, du gaz, des journaux et des effets d’état visés. Les commandes ci-dessus reproduisent le test avec des dépendances épinglées. Le profil Prague admis et ses historiques restent inchangés. Ce test ne constitue aucune admission du profil Osaka, aucune qualification de Fusaka complète et aucune autorisation monétaire.
