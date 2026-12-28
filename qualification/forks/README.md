# Governed Prague and Osaka message execution · TEST

[Developer quickstart](../prague/developer/README.md) • [Earlier profile](../prague/assets/MATRIX.md) • [Osaka reference setup](../osaka_candidate/README.md)

The only new path starts with an already admitted sparse Prague v2 ledger. Each step needs its own governance quorum, capability review, current parent, commitment and next height. The opt-in successors retain the sparse account schema, one Compute envelope per block, native accounting, both signature families, native seals and independent receipt proofs. A software merge alone activates neither step.

| Step | Supported scope | Explicit limits |
|---|---|---|
| eels-prague-sparse-message-v2 | Historical worker and runtime commitments unchanged | Original cold beneficiary and 12 CPU seconds remain for replay |
| eels-prague-warm-test-v1 | Pinned EELS 2.20.0 Prague, [EIP-3651](https://eips.ethereum.org/EIPS/eip-3651) beneficiary included in the initial warm set | Native chain context and zero beneficiary address. Old population remains at the same addresses |
| eels-osaka-warm-test-v1 | EELS Osaka, CLZ, P256VERIFY and changed ModExp pricing. Refuse activation over a populated P256 address | [Fusaka](https://eips.ethereum.org/EIPS/eip-7607) networking, blob propagation, Ethereum envelopes, block construction, fee market and later forks are outside this message profile |

These steps do not migrate the resource, certified-time or authenticated-storage branches. Existing applications that use signatures still have their own trust model. P256VERIFY verifies classical signatures. It cannot authorize a native debit. The chain must be TEST and the client must sign the active runtime. A downgrade or a direct v2 to Osaka jump is rejected.

## Reproduce from a clean tree

Linux x86-64, CPython 3.12, libseccomp, OpenSSL 3.5, libsodium, Node 24. Keep the main pinned environment for historical execution. Install the second dependency set into a fresh private directory. The launcher uses isolated Python with site processing disabled and verifies the dedicated file set before loading third-party code. Keep it read-only to the service account in any retained installation. A different build, extra bytecode, missing files or changed dependencies can make a worker unavailable. The path below assumes an activated dedicated virtual environment.

```bash
set -eu
python -m pip install -r sovereign_compute/prague-requirements.txt
target="$(python -c 'import sys; print(sys.prefix)')/sovereign-forks-v1"
test ! -e "$target"
python -m pip install --only-binary=:all: --require-hashes --no-compile --target="$target" -r sovereign_compute/fork-requirements.txt
python -m unittest -v tests.test_governed_forks
work=$(mktemp -d)
python -m qualification.forks.governed "$work/chain"
cp "$work/chain/pin.json" "$work/independent-pin.json"
python -m qualification.forks.governed "$work/chain" --pin "$work/independent-pin.json" > "$work/replay.json"
npm ci --ignore-scripts --no-audit --prefix qualification/forks
npm ci --ignore-scripts --no-audit --prefix qualification/prague/differential
npm ci --ignore-scripts --no-audit --prefix qualification/osaka_candidate
curl -fsSL https://github.com/ethereum/execution-spec-tests/releases/download/v4.5.0/fixtures_develop.tar.gz -o "$work/eest.tar.gz"
python -m qualification.forks.vectors "$work/eest.tar.gz" --full > "$work/prague.jsonl"
python -m qualification.forks.coverage "$work/eest.tar.gz" "$work/prague.jsonl"
python -m qualification.forks.vectors "$work/eest.tar.gz" --osaka > "$work/common.jsonl"
python -m qualification.forks.osaka "$GETH_EVM" > "$work/osaka.json"
```

Set GETH_EVM to the authenticated evm binary described in the Osaka setup. Keep the pin outside the export for an independent trust anchor. A copied pin only checks consistency. The governance journey deploys two contracts before succession. It checks the original 2,600 versus 100 gas measurement, CLZ rejection before Osaka, CLZ execution afterward and separate replay. Run the seven-client journey with `bash qualification/prague/developer/qualify.sh --osaka` after installing the developer prerequisites.

## What to count

The default regression set includes two long BLAKE2 calls, one BLS pairing and eight warm-beneficiary cases. Both profiles compare these common semantics to the Prague reference. The full run projects 1,391 upstream cases with repeated inputs onto 1,238 distinct messages. It uses the destination code, storage, balance, nonce and calldata, a funded native alias, zero value, native chain context, block one and two million gas. Compare the entire result with EthereumJS including gas, logs, return bytes, outcome and effects. The independent reference initializes KZG, warms the beneficiary and applies transaction cleanup to new contracts destroyed within the transaction. No original Ethereum transaction root or signature is tested by this projection. The separate 13 Osaka comparisons use EthereumJS Osaka for effects and Geth for gas, return bytes and outcome.

Each new worker has 36 CPU seconds, 55 seconds of parent deadline and 512 MiB address space. These are availability bounds, separate from signed execution gas. A failed worker cannot produce a success receipt. Measure validator latency under concurrent workloads and verify installation identity before considering field admission. The old profiles retain their original bounds. The activation and replay here use one operator and disposable keys. No public signer, public endpoint, real SOV or live adoption is implied.

## Exécution et vérification en français

Utiliser un environnement Python privé et la séquence ci-dessus. Le profil Prague existant conserve son code et ses limites pour relire les anciens blocs. Le premier vote active le bénéficiaire préchauffé et le second active le moteur Osaka. Les deux exigent le quorum et une preuve de révision. Le programme vérifie les contrats déployés avant la transition, le coût du gaz, les refus, les signatures, les soldes et les certificats. Conserver le point de contrôle séparément et relire les blocs sans les clés.

La commande `bash qualification/prague/developer/qualify.sh --osaka` exécute le parcours de développement avec les deux transitions. Le signataire du laboratoire est strictement temporaire. Seul le contrôleur désigné peut procéder aux essais sur le réseau constitutionnel après vérification de la version, du profil de départ et des protections opérationnelles.
