# Warming the Prague beneficiary · isolated TEST

An optional sibling experiment for [the direct-call study](../README.md). At equal execution budgets the original v3 revert uses 2,500 more gas than Prague Anvil with a zero beneficiary. This study tests one change to the EVM environment. Following EIP-3651, the isolated worker starts with the block beneficiary in its set of warm addresses. The beneficiary is fixed at zero in this fixture. The ordinary v3 worker remains byte-identical.

The disposable clone registers `eels-prague-call3m-warm-test-v1` as a direct successor of v3 under a distinct source, specification and registration proof. The activation needs the fixture's review and governance approvals. The candidate includes a separately bound worker and the same process isolation, creation ceiling, state bounds and fee basis as the parent experiment. An operator cannot enable it by changing a gas limit in a production node.

## Reproduce

Review the patches and authenticate the enclosing source first. Follow the [parent instructions](../README.md#reproduce-the-exact-source) through the build in a new disposable checkout. Keep LAB pointing to the absolute parent `research/prague_direct` directory outside that checkout. Leave the Python environment active and Anvil 1.3.1 on PATH. The extension itself performs no network reads. It checks both manifests, the four contract artifacts and the exact Git objects. The Anvil comparison uses a separate loopback instance with no accounts.

```bash
set -euo pipefail
cd "$work/source"
export PYTHONPATH="$PWD"
bash "$LAB/warm/extend.sh"
python warm/boundary_checks.py
```

| Identity | Git SHA-1 |
|---|---|
| Input from the parent experiment | `a697dce09cce5a0539d406af9fe4c4a29bc56248` |
| Reconstructed tree | `f87cb2bc362cf4e0c1c5f65be719e327653ba0ba` |
| Reconstructed commit | `809ca4b4b092e01410d3121939ed624806cd18a2` |

For an existing warm trial set ROOT to its public native history directory and PIN to the independently authenticated SHA-256 of its pin.json. Do not import wallets, secrets, field origins or endpoints. The temporary checkpoint witness is local to this test.

```bash
python warm/run.py "$ROOT" --pin "$PIN"
python warm/reference.py "$ROOT/report.json"
python warm/checkpoint.py "$ROOT" "$PIN"
```

For a new unrelated valueless trial use a fresh output directory and record the printed digest separately before running the preceding checks. New fixture keys produce different origin and receipt identities.

```bash
ROOT="$work/H17"
python warm/run.py "$ROOT" --fresh
sha256sum "$ROOT/pin.json"
```

## Checks and limits

The three calls use identical caller, Factory, calldata and zero value. The runner checks nonce, signed scope, native debit, receipt inclusion, active profile and fixed supply. Anvil runs the same contract bytes, checks statuses, ordered logs and state, and adds 21,800 intrinsic gas to each direct call's execution budget. The gas deltas below subtract this intrinsic gas from the reference receipt first.

| Height | Profile and budget | Result | Native execution gas | Anvil minus native | TEST debit |
|---|---|---|---:|---:|---:|
| 9 | v3 at 2M | Revert | 1,972,167 | −2,500 | 2,000,003 |
| 11 | Warm at 2M | Revert | 1,969,667 | 0 | 2,000,003 |
| 12 | Warm at 3M | Pair created | 2,502,304 | 0 | 3,000,003 |

At height 10 the fixture changes profiles. Both failed calls leave the factory empty with no logs and retain their original receipts. The successful call creates one Pair. The terminal checks at height 17 cover 13 receipts, 9,000 LP units, 1,000 input for 906 output, reserves of 11,000 and 9,094 and 200,260,000 conserved native units. Separate worker checks measure BALANCE on the beneficiary, a precompile and a cold address.

This trial keeps the v3 discrepancy visible. Run the original height-16 trial in its own unmodified parent clone. This patch supplies no migration between the two experimental leaves. The one-operator fixture demonstrates neither independent governance nor consensus rollout. Journal rollover, validator capacity, public deployment and general Ethereum transaction or fee parity remain unqualified.

## En français

Essai TEST local et facultatif. Le même appel à la fabrique échoue deux fois avec une limite de deux millions d’unités de gaz. Après le vote simulé, le profil distinct applique la règle EIP-3651 et reproduit le coût observé sur Anvil. Avec trois millions d’unités, il crée la paire. Les deux échecs et leurs frais restent vérifiables. Aucune autorité réelle ni mise en service publique.
