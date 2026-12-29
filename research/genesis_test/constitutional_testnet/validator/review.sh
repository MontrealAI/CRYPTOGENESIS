#!/bin/bash
# Disposable RC9 TEST only. No existing home or signing input is accepted.
set -euo pipefail
umask 077
ulimit -c 0
test "$#" -eq 4 || test "$#" -eq 5
kit=$(realpath "$1")
pin=$2
source=$3
out=$4
[[ "$pin" =~ ^[0-9a-f]{64}$ && "$source" =~ ^[0-9a-f]{40}$ ]]
[[ "$(id -u)" != 0 && "$(uname -m)" == x86_64 ]]
test ! -e "$out"
mkdir -m 700 "$out"
out=$(realpath "$out")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
name="SOVEREIGN-NODE-RC9-${source:0:12}-TEST"
wheel=cryptogenesis_omega_constitutional_test-8.8.8rc9-py3-none-any.whl
cp "$kit" "$work/kit.zip"
(cd "$work" && printf '%s  kit.zip\n' "$pin" | sha256sum --check --strict -)
python3 -IB -m zipfile -e "$work/kit.zip" "$work"
cd "$work/$name"
test "$(cat SOURCE)" = "$source"
sha256sum --check --strict SHA256SUMS
test "$(sha256sum "$wheel" | cut -d' ' -f1)" = 785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa
args=(--run-disposable-test)
if test "$#" -eq 5; then
  [[ "$5" =~ ^[0-9a-f]{64}$ && "$5" != "$(printf '%064d' 0)" ]]
  args=(--verify "$5")
  # READBACK contains only a public proof received by a different host.
  : "${READBACK:?Provide an absolute path to the received public proof}"
  [[ "$READBACK" = /* ]]
  mkdir -p "$out/proof/history"
  for file in genesis policy checkpoint anchor 1 2 3 4 consents renewal; do
    install -m 0400 "$READBACK/history/$file.json" "$out/proof/history/"
  done
fi
docker build --quiet --iidfile "$work/id" - < Dockerfile.validator
image=$(cat "$work/id")
# Only the runtime sees the private in-memory /tmp. The two mounted paths
# contain the verified kit and fresh public outputs respectively.
docker run --rm --network=none --read-only --user "$(id -u):$(id -g)" \
  --cap-drop=ALL --security-opt=no-new-privileges --ulimit core=0 \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777 \
  --mount "type=bind,src=$PWD,dst=/kit,readonly" \
  --mount "type=bind,src=$out,dst=/out" \
  "$image" /kit /kit/"$wheel" /out/proof "${args[@]}" > "$out/verified.json"
python3 -IB - "$out" "${5:-}" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys
out, expected = Path(sys.argv[1]), sys.argv[2]
report = json.loads((out/"verified.json").read_bytes())
actual = sha256((out/"proof/history/anchor.json").read_bytes()).hexdigest()
if (report["anchor_sha256"] != actual or (expected and expected != actual)
        or report["authority"] != "NONE" or report["cold"]["height"] != 4
        or report["cold"]["signing"] or not report["cold"]["restored"]
        or report["supply_atoms"] != 10**18 or report["payments"]["1"]["id"] != report["cold"]["first_payment"]):
    raise SystemExit("HOLD · public verifier disagreement")
print(json.dumps(report, sort_keys=True))
PY
cp SOURCE TREE "$out/"
