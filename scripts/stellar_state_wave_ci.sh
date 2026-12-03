#!/usr/bin/env bash
# Build a fresh installed wheel, then exercise it from a directory outside the source checkout.
set -euo pipefail

if [[ $# != 4 ]]; then
  echo 'usage: stellar_state_wave_ci.sh CHECKOUT EXPECTED_COMMIT NEW_OUTPUT small|full' >&2
  exit 2
fi
checkout=$(realpath "$1")
expected=$2
output=$(realpath -m "$3")
profile=$4
[[ "$expected" =~ ^[a-f0-9]{40}$ ]]
[[ "$(git -C "$checkout" rev-parse HEAD)" == "$expected" ]]
[[ ! -e "$output" && "$output" != "$checkout" && "$output" != "$checkout/"* ]]
case "$profile" in
  small) options=(--small) ;;
  full) options=() ;;
  *) exit 2 ;;
esac
mkdir -p "$output"/{build,run,receipts,pins}
interpreter="$output/environment/bin/python"
crypto=${CRYPTOGENESIS_LIBCRYPTO:-/lib/x86_64-linux-gnu/libcrypto.so.3}
git_metadata=$(git -C "$checkout" rev-parse --absolute-git-dir)
epoch=$(git -C "$checkout" log -1 --format=%ct)
python -m venv "$output/environment"
SOURCE_DATE_EPOCH="$epoch" "$interpreter" -I -m pip wheel --no-deps --wheel-dir "$output/build" "$checkout"
"$interpreter" -I -m pip install --only-binary=:all: --no-deps -r "$checkout/sovereign_compute/requirements.txt" "$output"/build/*.whl
"$interpreter" -I -m pip check
cd "$output/run"
"$interpreter" -I -c 'from pathlib import Path; import sys, qualification.stellar_state_waves as run; assert Path(run.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())'

if [[ "$profile" == small ]]; then
  installed_root=$("$interpreter" -I -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
  "$interpreter" -I "$checkout/scripts/stellar_domain_source_profile.py" --repo "$checkout" "$expected" \
    --wheel "$output"/build/*.whl --installed-root "$installed_root" > "$output/receipts/installed-source-profile.json"
  evidence="$checkout/docs/evidence/stellar-state-waves"
  (
    cd "$evidence"
    sha256sum -c manifest.sha256
    sha256sum -c <<'HISTORICAL'
788a9518786441798f0b508da46594397fcdfa0f43ed8663ec35c3787376a68e  proofs.zip
8885dd3d88918d20f4acdfe2ddaeaf0fc1c5b350c74ce30c51d8d129264ecbb7  proof-pins.json
3214170f6bbe308f80a7a2ac89031c4036953cace951649ecdac5af3059a6f37  head.json
f8e4d20ce58061ca1aded08ed61abf825cf0bf2a24a1ec033ff9fd54e00b46e7  selective-readback.json
HISTORICAL
  )
  "$interpreter" -I -m zipfile -e "$evidence/proofs.zip" "$output/run/committed"
  "$interpreter" -I -m qualification.stellar_state_wave_proofs verify "$output/run/committed" \
    --pins "$evidence/proof-pins.json" --libcrypto "$crypto" > "$output/receipts/original-49152-selective.json"
  cmp "$output/receipts/original-49152-selective.json" "$evidence/selective-readback.json"

  domain="$checkout/docs/evidence/stellar-domain-escrow"
  (cd "$domain" && sha256sum -c manifest.sha256)
  "$interpreter" -I -m zipfile -e "$domain/history.zip" "$output/run/committed-domain"
  "$interpreter" -I -m qualification.stellar_domain_campaign verify "$output/run/committed-domain" \
    --source ae5d545bee21252937edf42cbe92ed00aa8cbf03 --head "$domain/head.json" \
    --authority-pin "$domain/authority-pin.json" --trace-pin "$domain/trace-pin.json" --libcrypto "$crypto" \
    > "$output/receipts/original-domain.json"
  "$interpreter" -I - "$output/receipts/original-domain.json" "$domain/cold-readback.json" <<'PY'
import json
from pathlib import Path
import sys

observed, expected = (json.loads(Path(path).read_bytes()) for path in sys.argv[1:])
if min(observed.pop("cold_elapsed_ns"), expected.pop("cold_elapsed_ns")) <= 0 or observed != expected:
    raise ValueError("historical domain readback differs from the fixed receipt")
PY
  for test_module in test_stellar_domain_escrow test_stellar_state_wave_source test_frontier_capture test_ordinary_job_archive; do
    "$interpreter" -I -m unittest discover -s "$checkout/tests" -p "$test_module.py" -v \
      > "$output/receipts/$test_module.log" 2>&1 || { cat "$output/receipts/$test_module.log" >&2; exit 1; }
  done
fi

# The producer loads Python only from the wheel. Its Git calls read the explicitly chosen commit and
# compare each installed protocol file byte-for-byte with that commit before disposable keys exist.
GIT_DIR="$git_metadata" GIT_WORK_TREE="$checkout" "$interpreter" -I -m qualification.stellar_state_waves \
  certify "$output/history" "${options[@]}" --libcrypto "$crypto"
cp "$output/history/head.json" "$output/pins/fresh-head.json"
"$interpreter" -I -m qualification.stellar_state_waves verify "$output/history" "${options[@]}" \
  --head "$output/pins/fresh-head.json" --source "$expected" --libcrypto "$crypto" > "$output/receipts/fresh-native-cold.json"
