# CONTINUUM · Frontier Event 001 mathematical scope

Keep ML-DSA-65 and SLH-DSA-SHA2-128f. The published large-degree ML-DSA-like statement has an explicit minimum ring degree of (2^{30}). FIPS 204 fixes the ring degree at 256 and specifies a 6 × 5 public matrix for ML-DSA-65. Our Lean certificate checks that the explicit degree condition fails and that the corresponding large-degree premise alone supplies no logical consequence at degree 256. CIRG separately assesses the estimated cost at standardized parameters as far above the best previously known methods. [Pinned source](https://github.com/anthropics/formal-math/tree/487d55985d80f85f6b749248c513ec43eae38336/lattices) · [FIPS 204, §§2.2 and 6](https://doi.org/10.6028/NIST.FIPS.204) · [CIRG assessment](https://cirg.org/statements/1/)

| Test | Status | Evidence |
| --- | --- | --- |
| Source and coverage reconciliation | VERIFIED | Git commit `487d55985d80f85f6b749248c513ec43eae38336`, lattice tree `99e0a309c52d080a579c0915974a52f658759209`. The reviewer reconciled 185, 137 and 63 ordered theorem identities across the three Comparator configurations and their Challenge declarations. All 385 appear in the publisher's axiom inventory script. All four paper digests and the dependency commits are recorded. |
| Independent local scope certificate | VERIFIED | Official Lean 4.34.1 on Linux x86-64 checked two axiom-free theorems and rejected a false degree condition. A network-denial probe passed before the check. The source and toolchain were mounted read-only, with an address-space cap of 4 GiB, CPU cap of 20 seconds and wall cap of 30 seconds per command. |
| Anthropic proof replay in Lean and nanoda | BLOCKED | Publisher instructions estimate 21 GB of disk and 12 GB of RAM for the Lake build, with up to 14 GB of RAM for Comparator. The executor had about 4.9 GiB of free workspace disk and 9.7 GiB of total memory without swap at preflight. The upstream proof replay remains unverified independently. |
| Transfer to deployed parameters | PARTIALLY VERIFIED | The explicit scheme-level degree premise excludes the deployed parameter. The formal goals and running-time statements use an idealized computation model. The publisher's departures document records changes in how cost and program correspondence are stated. A practical cost assessment is a separate scientific claim. [Statement differences](https://github.com/anthropics/formal-math/blob/487d55985d80f85f6b749248c513ec43eae38336/lattices/docs/departures.md) |

## Reproduce the checks

Use an existing local copy of the pinned upstream Git commit. An optional `--lean-root` runs the independent local certificate. The recorded run verified the original x86-64 Linux release archive with SHA-256 `47bf4bbd78f70c2e9670598ab7124d92b6efb7330ff33e5fbb4030f6fd72e4e4` before exposing its Lean executable and runtime to the sandbox. Reproduction requires the trusted official runtime, `bwrap`, `prlimit`, and `libseccomp`. [Official Lean release](https://github.com/leanprover/lean4/releases/tag/v4.34.1) · [Recorded evidence](../evidence/continuum-math-scope.json)

```sh
python -m qualification.frontier_math_scope \
  --snapshot /path/to/formal-math \
  --lean-root /path/to/lean-4.34.1-linux
```

The published proof gate requires a dedicated worker with the documented storage and memory, a staged pinned toolchain and dependency cache, and sandboxing that captures outcomes from Lean and the separately pinned nanoda kernel. An axiom allowlist in a configuration is evidence of intended checking behavior. Kernel acceptance logs are the evidence of an executed check. [Publisher's qualification procedures](https://github.com/anthropics/formal-math/blob/487d55985d80f85f6b749248c513ec43eae38336/lattices/README.md#how-to-check-it)
