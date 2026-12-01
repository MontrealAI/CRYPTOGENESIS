# Independent lattice proof replay

The machine-model job compared 63 selected theorems against their pinned challenge declarations. Its two export lists contained the expected names in order. Lean and nanoda each accepted the solution export. The recorded receipt covers that job alone. A complete receipt requires a full Lake build with a 385-name axiom report and all three Comparator jobs covering 185, 137 and 63 names. [Machine receipt](../evidence/emergence-proof-machine.json) · [Independent run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46557498246) · [Publisher source](https://github.com/anthropics/formal-math/tree/487d55985d80f85f6b749248c513ec43eae38336/lattices)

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
  --harness "$proof_harness" --part machine
```

Omit `--part machine` to require all four jobs. The command exits unsuccessfully if any expected artifact or successful job is missing. It verifies each GitHub artifact ID, repository, run, attempt, job, commit, archive digest, byte count and file manifest. The full verification compares the 385 raw axiom reports with the approved names and axiom set. For each Comparator configuration it reconciles the named challenge and solution exports and reads both kernels' acceptance from the original log. The GitHub metadata is a trust input obtained from the API over TLS. The checker also relies on the pinned theorem definitions and the implementations of Lean, nanoda and Comparator. Mathematical and operational applicability calls for separate review.

The manual workflow and the isolated `codex/emergence-proof` push trigger start four fresh, public Ubuntu runners. Each runner records measured disk, RAM and swap before and after preparation, command resource use and raw logs. The dependency stage may fetch Mathlib's compiled cache. The selected project modules are built inside each job. [Pinned workflow](https://github.com/MontrealAI/CRYPTOGENESIS/blob/a42c284972ad45142ea942fc42c38284c8824288/.github/workflows/emergence-proof.yml)
