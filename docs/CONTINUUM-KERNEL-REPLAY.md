# CONTINUUM proof replay

Official Lean 4.34.1 and the independently implemented nanoda kernel checked the two local applicability statements. The first establishes that the standardized ML-DSA-65 ring degree of 256 is outside the reviewed large-degree premise. The second establishes that the large-degree premise alone supplies no consequence for a property at degree 256. The proof inventory is pinned to the same four-paper release. [Local statements](../qualification/frontier_math_scope.lean) · [Pinned upstream](https://github.com/anthropics/formal-math/tree/487d55985d80f85f6b749248c513ec43eae38336/lattices)

The exporter produced an axiom-free NDJSON environment containing both local theorems. Nanoda checked all 152 declarations in that export. Its kernel rejected an axiom-free control that supplied a proof term of the wrong type. It also rejected a separate control declaring a false inequality as an axiom. The run used a read-only approved Lean runtime and nanoda binary inside a namespace that denied IPv4, IPv6 and Unix sockets. [Measured result and tool identities](../evidence/continuum-kernel-replay.json)

| Scope | Verdict |
| --- | --- |
| Pinned source inventory | VERIFIED |
| The two local applicability statements in Lean and nanoda | VERIFIED |
| All 385 selected upstream proof statements in both kernels | BLOCKED on the measured worker |

The worker had approximately 2.97 GB free disk before staging Lean's export imports, 10.45 GB total RAM and zero swap. The publisher reports approximately 21 GB disk and 12 GB RAM for the Lake build and up to 14 GB RAM for Comparator. The pinned upstream workflow splits the workload into a Lake build and three comparator checks. It reclaims disk space from the hosted image and attempts to add swap. Standard GitHub-hosted Linux runners list 16 GB RAM and 14 GB SSD, so usable disk, memory and job time require measurement on the actual runner. No dedicated MONTREAL.AI remote executor was attached to the session. A proof worker and a validator failure domain provide different evidence. [Publisher build scope](https://github.com/anthropics/formal-math/blob/487d55985d80f85f6b749248c513ec43eae38336/lattices/README.md#how-to-check-it) · [Pinned workflow](https://github.com/anthropics/formal-math/blob/487d55985d80f85f6b749248c513ec43eae38336/.github/workflows/lean-projects.yml) · [GitHub runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

## Reproduce the two local proofs

Use Linux x86-64 with bubblewrap, prlimit, Git, libseccomp, Rust and a trusted Lean 4.34.1 installation containing Init, Lean and Std import and interpreter artifacts. The official x86-64 Lean release archive is pinned by SHA-256 `47bf4bbd78f70c2e9670598ab7124d92b6efb7330ff33e5fbb4030f6fd72e4e4`. The exporter reads the exact Git blobs of the upstream-selected source revision. Set `PROOF_STAGE` to an approved writable staging directory, `PINNED_LEAN` to the verified Lean installation, and `PROOF_SNAPSHOT` to the local pinned Anthropic Git repository. [Official Lean release](https://github.com/leanprover/lean4/releases/tag/v4.34.1)

```sh
git init -q "$PROOF_STAGE/exporter"
git -C "$PROOF_STAGE/exporter" fetch --depth=1 https://github.com/leanprover/lean4export.git 076e8e57707e813375e8f9da8bf989799ace9680
git init -q "$PROOF_STAGE/nanoda"
git -C "$PROOF_STAGE/nanoda" fetch --depth=1 https://github.com/ammkrn/nanoda_lib.git 0da9f98feadd3a0a2ef4b3dbcf52a298a6fef929
git -C "$PROOF_STAGE/nanoda" checkout --detach FETCH_HEAD
cargo fetch --locked --manifest-path "$PROOF_STAGE/nanoda/Cargo.toml"
cargo build --offline --locked --release --manifest-path "$PROOF_STAGE/nanoda/Cargo.toml"
NANODA_BINARY="$PROOF_STAGE/nanoda/target/release/nanoda_bin"
NANODA_BINARY_SHA="$(sha256sum "$NANODA_BINARY" | cut -d ' ' -f 1)"
python -m qualification.frontier_kernel_replay \
  --snapshot "$PROOF_SNAPSHOT" --lean-root "$PINNED_LEAN" \
  --exporter "$PROOF_STAGE/exporter" --nanoda-source "$PROOF_STAGE/nanoda" \
  --nanoda-bin "$NANODA_BINARY" --nanoda-sha256 "$NANODA_BINARY_SHA" \
  --workspace "$PROOF_STAGE"
```

For the larger published replay, stage and authenticate the pinned Mathlib packages, trusted runtimes and checker tools on a dedicated executor. Independently capture the full Lake build, the 385-statement axiom inventory and comparator acceptance logs for the three configurations. The upstream script re-enables nanoda and enforces a bounded axiom allowlist. [Full upstream reproducibility commands](https://github.com/anthropics/formal-math/blob/487d55985d80f85f6b749248c513ec43eae38336/lattices/README.md#how-to-check-it)

Measure the actual intended worker before starting the published replay.

```sh
python -m qualification.frontier_replay_preflight \
  --snapshot "$PROOF_SNAPSHOT" --workspace "$PROOF_STAGE" --lean-root "$PINNED_LEAN"
```

The preflight rechecks the pinned source inventory and reports a nonzero exit if measured disk or currently available memory falls below the publisher's estimates, a required tool is absent, or the x86-64 Lean binary differs from its documented pin. Exit zero records estimated headroom and tool presence. Dependency staging, sandbox policy, executor permission and actual proof acceptance still require their own evidence. It records no proof verdict from capacity alone.

## Français

Lean 4.34.1 et nanoda ont vérifié les deux énoncés locaux sur le domaine d’application. Nanoda a contrôlé les 152 déclarations transitives de l’export sans axiome et a rejeté le témoin dépendant d’un axiome fabriqué. Le rejeu intégral des 385 énoncés sélectionnés demeure bloqué sur le poste mesuré. [Résultats](../evidence/continuum-kernel-replay.json)
