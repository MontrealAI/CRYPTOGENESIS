# Reproduce #184 W1 and the C1 arithmetic

Use Linux x86-64 with Python 3.12.16, the system OpenSSL 3.5.10 library and command, libsodium and a disposable working directory. Use only existing authorized resources. The offline check needs no signer, chain or network once dependencies are installed.

## Verify existing data

From the repository root, use a fresh virtual environment. Install from the pinned package list or an existing local wheelhouse.

```bash
set -eu
ROOT="$PWD"
D="$ROOT/research/workload184"
OUT=$(mktemp -d)
umask 077
python3 -m venv "$OUT/env"
. "$OUT/env/bin/activate"
python3 -m pip install -r "$D/requirements.txt"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
echo "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab  $CRYPTOGENESIS_BUNDLED_LIBCRYPTO" | sha256sum -c -
bash "$D/verify.sh"
```

The script checks file hashes and reproduces W1, W1-B, the historical tables, the economic controls and the prospective schedule digests. The signed TEST certificates and transaction proofs are verifiable. The deposited timing and operating measurements remain local observations. The separate fault receipts and profile inputs are checksum-checked. See [profile reproduction](PERFORMANCE.md), [contract and proof tests](EQUIVALENCE.md) and [Ethereum controls](ETHEREUM.md) to repeat those exercises. Raw operator and signing stores are excluded.

The test path needs both the repository root and the script directory. Two standalone Ethereum test modules failed to import on the first combined invocation without the latter. The corrected invocation passed. The controlled checks below cover 44 benchmark, transport and reference controls plus five C1 tests. The six Py-EVM differential and proof tests require the additional dependencies in EQUIVALENCE.md.

```bash
PYTHONPATH="$ROOT:$D" python3 -m unittest research.workload184.{eth_chain_test,eth_gate_test,repro_test,repro_eth_test,equiv_match_test,scorecard_test} tests.test_coalesced_live tests.test_agijobmanager_transcendence tests.test_agijob_transcendence_native_adapter -v
```

## Rebuild the native arms

Use a full Git checkout including both commits. In the active environment install setuptools 84.2.1 and wheel 0.48.0. The provider digest above and the Wasmtime 51.0.0 x86-64 wheel digest `cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c` were common to both arms.

```bash
python3 -m pip install setuptools==84.2.1 wheel==0.48.0
export SOURCE_DATE_EPOCH=1797000000
for arm in baseline candidate
do
    rev=55d8691a3b3eac7fdc893663ed95960fa90479b8
    if test "$arm" = candidate
    then
        rev=7ff2aa2e855d64d684f04d153d5cd5edee211284
    fi
    build="$OUT/build-$arm"
    mkdir "$build"
    git archive "$rev" cryptogenesis qualification sovereign_compute docs/WALLET-LICENCE.md pyproject.toml README.md | tar -x -C "$build"
    (cd "$build" && python3 -m pip wheel --no-index --no-build-isolation --no-deps -w . .)
    sha256sum "$build"/*.whl
    python3 -m pip install --no-index --no-deps --target "$OUT/$arm" "$build"/*.whl
done
```

Both rebuilt wheels were compared byte for byte. The driver also verifies installed files against the specified wheel before each W1 run.

| Arm | Wheel SHA-256 |
|---|---|
| Stock | `ec447044f2d52266fec00bec36da96ec6883fe86e890be6014714f3a46559c1c` |
| Combined reads | `631c9ba48fb34a0e30162525a3634aa2253ef16999d66dd6eebbd5458fbe70ef` |

## Fresh private Ethereum runs

Work entirely inside one isolated loopback network namespace for the stack and driver. Set B to the directory of verified executables and mainnet.yaml described in [ETHEREUM.md](ETHEREUM.md). Use the same local assets, no public RPC, and do not use a working wallet or an operator key. The disposable credentials directory must stay private.

```bash
export PYTHONPATH="$ROOT:$D"
python3 "$D/private_run.py" "$OUT/actors"
FUND="$OUT/actors/fund.json"
RUN="$OUT/private-chain"
```

Run the launcher and gate in ETHEREUM.md in this shell, keeping the process and its EXIT trap active. Check the pinned genesis and advancing safe checkpoint. Before the post-run readback, run the four seeded workloads.

```bash
DRIVER_PY="$OUT/env/bin/python3"
taskset -c 4-7 "$DRIVER_PY" "$D/private_run.py" "$RUN" --keys "$OUT/actors/test-keys.json" --out "$OUT/ethereum"
```

Follow the readback and recovery instructions there using OUT set to the Ethereum result directory in the launch shell. Save and restore the original OUT when switching between these two paths. Each deployment gets a fresh address. Preserve failures, including reorgs, reordered split batches or pruned proof data. An incomplete run earns no claim. Capture state proofs promptly. Default Geth state retention is finite. The submitted trace uses 1 gwei priority and 3 gwei maximum fee, 21,000 transfer gas, 350,000 gas limit per Job call and 1.6 million for deployment.

## Fresh native runs

Use a separate isolated namespace on the same host. The paired order for stock and combined reads is AB, BA, BA, AB. Each instance creates a disposable valueless genesis and exporter. The single-host diagnostic binds ephemeral loopback ports for four validators. The second loop only repeats the separate payment-only W1-B probe. Allow space for temporary per-validator stores.

```bash
mkdir "$OUT/native" "$OUT/pairs"
cd "$OUT"
for seed in w1a9 w1b7 w1c5 w1d3
do
    order="baseline candidate"
    if test "$seed" = w1b7 || test "$seed" = w1c5
    then
        order="candidate baseline"
    fi
    for arm in $order
    do
        PYTHONPATH="$OUT/$arm" taskset -c 0-3 python3 "$D/sovereign_run.py" "$seed" "$arm" "$OUT/native/$arm-$seed" "$OUT/build-$arm"/*.whl
    done
done
for seed in w1a9 w1b7 w1c5 w1d3
do
    PYTHONPATH="$OUT/candidate" taskset -c 0-3 python3 "$D/pair_probe.py" "$OUT/pairs/$seed" --seed "$seed"
    PYTHONPATH="$OUT/baseline" python3 "$D/pair_probe.py" "$OUT/pairs/$seed"
done
PYTHONPATH="$OUT/baseline" python3 "$D/equiv_match.py" "$OUT/ethereum" "$OUT/ethereum/readback.json" "$OUT"/native/*/
```

Fresh keys and signatures mean new traces have new hashes. Compare verified outcomes and measurements. Replay the included traces for exact hash checks. Never export the disposable network directory, secrets or signing journals. The trusted-witness requirement for C1 cannot be replaced by this exercise.
