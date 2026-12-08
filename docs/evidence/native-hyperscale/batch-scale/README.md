# SOVEREIGN Ω concurrent native TEST Job batching

Both arms used the coalesced conditional transport on one host under one administrator. They certified the same funded Job workload under single-action and batched execution respectively. Four roles formed each committee. The committees held separate TEST supplies.

| Committees | Arm | Settled Jobs | Native blocks | Wall seconds | Jobs per second | Loopback RX bytes |
|---:|---|---:|---:|---:|---:|---:|
| 12 | batch | 48 | 60 | 18.874 | 2.5432 | 867,686,328 |
| 12 | single | 48 | 240 | 45.560 | 1.0536 | 2,347,678,659 |
| 25 | batch | 100 | 125 | 54.250 | 1.8433 | 2,088,846,267 |
| 25 | single | 100 | 500 | 116.684 | 0.8570 | 5,173,548,875 |

Quote rates as the outcomes from one observed run per arm. Wall time includes starting and stopping the native workers, while common key provisioning occurred before the two arms. Separate keyless verification confirmed matching settlement records and account balances in every pair of histories, plus zero terminal escrow. All counts and proofs are specific to the included TEST fixtures.

From the extracted archive directory run `sha256sum -c SHA256SUMS`. Use a clean checkout of `de7ee661e00b6fc880d2b3a8f914f07e10fac126`, tree `61e1b0a85bd9d3f57a8c2fdebcc016a912d8f718`. Use Python 3.12, Wasmtime 51.0.0 and OpenSSL 3.5.9. Holdouts used `batched_domain_holdout.py run` with `--domains 12` and `--domains 25` in separate invocations.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/absolute/libcrypto.so.3
export PYTHONPATH="$PWD"
python -B /absolute/batched_domain_holdout.py run /absolute/fresh-run \
  --libcrypto "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" --domains 25
python -B /absolute/batched_domain_holdout.py replay /absolute/fresh-run
```

For verifying the delivered evidence, copy the desired run's `evidence/` directory and retain its delivered `independent-readback.json` separately. The replay command creates a fresh readback file in the supplied directory. The scripts and all public certificate histories are part of this evidence.

The initial 25-committee single-action control on a RAM-backed peer journal volume received SIGKILL. Its separate reader verified 416 retained native blocks. The recovery moved only the matching disposable peer stores to protected disk and repeated the complete paired workload with peers explicitly on an ext4 volume. The volume move reclaimed 2,701,852,672 bytes of RAM-backed filesystem capacity. Use `--node-volume /absolute/existing-disk-directory` to reproduce the ext4 trial. Kernel kill attribution remained unavailable.
