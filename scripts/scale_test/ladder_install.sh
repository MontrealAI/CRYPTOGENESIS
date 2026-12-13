#!/usr/bin/env bash
# Run exclusively on the registered standard VM. Keep the application byte-identical.
set -euo pipefail
umask 022
git config --global --add safe.directory "$GITHUB_WORKSPACE"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
anchor=9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e
# Later serial rungs can be farther from the application pin than the checkout depth.
if ! git cat-file -e "$anchor^{commit}" 2>/dev/null; then
    git fetch --no-tags --depth=1 origin "$anchor"
fi
git diff --exit-code "$anchor" HEAD -- . ':!scripts/scale_test/' ':!tests/' ':!.github/workflows/docket-184-host-ladder.yml'
echo "60bb051518af2d12a374e8defa3996743b8ae21640eaaec0ff6d631aa5f294a6  scripts/scale_test/stage-plan.json" | sha256sum --check -
echo "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab  $CRYPTOGENESIS_BUNDLED_LIBCRYPTO" | sha256sum --check -
mkdir -p scale-public
git show -s --format='%H %T' HEAD | tee scale-public/source-tree.txt
python -B -m unittest tests.test_block_writes tests.test_route_meter tests.test_replay_meter tests.test_transfer_admission tests.test_measured_successor tests.test_attempt_clock tests.test_recover250 tests.test_exact_artifact_groups tests.test_route_gate tests.test_host_ladder tests.test_successor_capacity tests.test_exact_ladder tests.test_exact_duty tests.test_exact_ordinal_window tests.test_legacy_cutover tests.test_exact_local_evidence tests.test_exact_public_segments tests.test_subset_evidence tests.test_paid_seven tests.test_committee_evidence tests.test_node_security tests.test_unified_round_policy tests.test_receipt_bridge tests.test_federation_capacity tests.test_component_transport tests.test_component_directory tests.test_proof_components tests.test_shared_test_proof_layout tests.test_committee_campaign_sizing tests.test_ethereum_stack_cost tests.test_public_retention_profile tests.test_rotation_preflight tests.test_scale_window_checks tests.test_scale_stack_cost
python -m venv "$RUNNER_TEMP/scale-env"
engine="$RUNNER_TEMP/scale-env/bin/python"
SOURCE_DATE_EPOCH=1797021921 "$engine" -I -m pip wheel --no-deps -w scale-public .
sha256sum scale-public/*.whl | tee scale-public/installed-wheel.sha256
echo "db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc  $(echo scale-public/*.whl)" | sha256sum --check -
sha256sum /usr/lib/x86_64-linux-gnu/libcrypto.so.3 > scale-public/provider.sha256
"$engine" -I -m pip install --no-deps --no-index scale-public/*.whl
"$engine" -I - <<'PY'
from hashlib import sha256
import json
from pathlib import Path
from sysconfig import get_path
from zipfile import ZipFile

# All application files must match the verified TEST package. Also check
# installed bytes so a stale import cannot qualify a different wheel.
root = Path(get_path("purelib"))
with ZipFile(next(Path("scale-public").glob("*.whl"))) as wheel:
    rows = []
    for name in sorted(wheel.namelist()):
        if ".dist-info/" in name:
            continue
        content = wheel.read(name)
        if content != (root / name).read_bytes() or content != Path(name).read_bytes():
            raise ValueError(f"installed file does not match source: {name}")
        rows.append((name, sha256(content).hexdigest()))
identity = sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
if identity != "1e650daef6e9227c3a8984dd3fbf4a4502fc935879ac813a2b0097ff7cbfbd67":
    raise ValueError("installed application differs from the TEST handoff candidate")
Path("scale-public/installed-files.json").write_text(json.dumps(rows))
PY
"$engine" -IB scripts/scale_test/subset_evidence.py --help > /dev/null
"$engine" -IB scripts/scale_test/receipt_bridge.py --help > /dev/null
test "$(git status --porcelain --untracked-files=no)" = ""
