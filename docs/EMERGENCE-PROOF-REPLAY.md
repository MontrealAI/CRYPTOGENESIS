# Independent lattice proof replay

All 385 selected theorems in the pinned Anthropic lattice release passed independent replay in Lean and nanoda on 1 December 2026. The full Lake build succeeded, and its raw axiom report contained each selected theorem exactly once. Every report listed `propext`, `Classical.choice` and `Quot.sound`. The definitions, model assumptions and connection to the papers remain matters of scientific interpretation. [Complete receipt](../evidence/emergence-proof-complete.json) · [Independent run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46557498246) · [Pinned publisher source](https://github.com/anthropics/formal-math/tree/487d55985d80f85f6b749248c513ec43eae38336/lattices)

| Job | Result | Hosted elapsed |
| --- | --- | ---: |
| Full Lake build and axiom inventory | 385 named axiom reports verified | 1 h 57 min 51 s |
| Paper 1 | 185 theorems accepted by both kernels | 2 h 03 min 39 s |
| Papers 2–4 | 137 theorems accepted by both kernels | 1 h 20 min 44 s |
| Machine model | 63 theorems accepted by both kernels | 10 min 00 s |

All four jobs ran concurrently. GitHub recorded 2 h 03 min 48 s for the workflow. The largest measured Comparator stage used 11,517,428 KiB peak resident memory on the Paper 1 runner. In each configuration the raw challenge and solution export lists contained all selected theorem names in pinned order. The complete receipt binds the six exports' target lists to three accepted comparison logs and identifies the four original GitHub archives. [Resource measurements](../evidence/emergence-proof-resources.json) · [First partial receipt](../evidence/emergence-proof-machine.json)

## Reproduce the receipt

From this repository root, use a local GitHub CLI session with read access to workflow artifacts. Download each ZIP in its original form. GitHub retains this run's hosted artifacts for seven days. An archived copy can be checked against the saved GitHub metadata afterward.

```sh
set -eu
proof_run=46557498246
proof_attempt=1
proof_harness=a42c284972ad45142ea942fc42c38284c8824288
proof_source=487d55985d80f85f6b749248c513ec43eae38336
proof_api="repos/MontrealAI/CRYPTOGENESIS/actions"
proof_dir="$(mktemp -d)"
mkdir "$proof_dir/archives"
git init -q "$proof_dir/publisher"
git -C "$proof_dir/publisher" fetch -q --depth=1 https://github.com/anthropics/formal-math.git "$proof_source"

gh api "$proof_api/runs/$proof_run/artifacts?per_page=100" > "$proof_dir/archives/github-artifacts.json"
gh api "$proof_api/runs/$proof_run/attempts/$proof_attempt/jobs?per_page=100" > "$proof_dir/archives/github-jobs.json"
for part in build paper1 papers2to4 machine; do
  name="lattice-replay-$part-$proof_run-$proof_attempt"
  id="$(jq -r --arg name "$name" '.artifacts[] | select(.name==$name) | .id' "$proof_dir/archives/github-artifacts.json")"
  if [ -n "$id" ]; then
    gh api "$proof_api/artifacts/$id/zip" > "$proof_dir/archives/$name.zip"
  fi
done
python3 -m qualification.emergence_artifact_verify --archives "$proof_dir/archives" \
  --source "$proof_dir/publisher" --run "$proof_run" --attempt "$proof_attempt" \
  --harness "$proof_harness"
```

The command requires all four jobs. To verify a single job, append `--part machine`, `--part paper1`, `--part papers2to4` or `--part build`. Such a receipt carries an explicit partial scope. The complete command exits unsuccessfully if any expected artifact or successful job is missing. It verifies each GitHub artifact ID, repository, run, attempt, job, commit, archive digest, byte count and file manifest. The full verification compares the 385 raw axiom reports with the approved names and axiom set. For each Comparator configuration it reconciles the named challenge and solution exports and reads both kernels' acceptance from the original log. The GitHub metadata is a trust input obtained from the API over TLS. The checker also relies on the pinned theorem definitions and the implementations of Lean, nanoda and Comparator. Mathematical and operational applicability calls for separate review.

The manual workflow and the isolated `codex/emergence-proof` push trigger start four fresh, public Ubuntu runners. Each runner records measured disk, RAM and swap before and after preparation, command resource use and raw logs. The dependency stage may fetch Mathlib's compiled cache. The selected project modules are built inside each job. [Pinned workflow](https://github.com/MontrealAI/CRYPTOGENESIS/blob/a42c284972ad45142ea942fc42c38284c8824288/.github/workflows/emergence-proof.yml)
