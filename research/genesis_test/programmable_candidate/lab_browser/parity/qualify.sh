#!/usr/bin/env bash
# Standalone private qualification only: no GitHub, AWS, key persistence or external listener.
set -euo pipefail
if [[ $# != 4 ]]; then echo "Usage: bash qualify.sh AUTHENTICATED_STOCK_ARCHIVE WASMTIME_WHEEL CHROMIUM ORIGINAL_MULTI_ASSET_WAT" >&2; exit 2; fi
src="$(cd -- "$(dirname -- "$0")" && pwd -P)"
stock="$(realpath -- "$1")"; wheel="$(realpath -- "$2")"; chromium="$(realpath -- "$3")"; asset="$(realpath -- "$4")"
printf '%s  %s\n' 4a6eae01aa42c2e1abd8017e78f0235f6a3527d4d73a2bef744b9fd25a043875 "$stock" \
  cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c "$wheel" | sha256sum -c -
root="$(mktemp -d)"
trap 'rm -rf -- "$root"' EXIT
tar -xzf "$stock" -C "$root"
unzip -q "$wheel" -d "$root/engine"
pkg="$root/SOVEREIGN-Validator-TEST"
mkdir "$root/lab"
for f in native_vector.py native_vector_control.py native_vector_assets.py native_vector_memory.py integer-meter.js test_engine.py compare.py browser.js index.html run.cjs; do cp "$src/$f" "$root/lab/$f"; done
python3 - "$pkg" "$root/lab" <<'PY'
import hashlib, json, pathlib, sys, shutil
pkg,lab=map(pathlib.Path,sys.argv[1:])
manifest=pkg/"MANIFEST.json"
assert hashlib.sha256(manifest.read_bytes()).hexdigest()=="efd549f58a6523f253d8542e4548cb6961d36061154acc6724eba74bd6369829"
files=json.loads(manifest.read_text())["files"]
seen=0
for path,pin in sorted(files.items()):
    if not path.startswith("candidate/web/"): continue
    relative=path.removeprefix("candidate/web/")
    data=(pkg/path).read_bytes()
    assert hashlib.sha256(data).hexdigest()==pin,path
    dst=lab/"stage"/relative
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(data)
    seen+=1
assert seen==16
print("16 exact stock browser files matched the pinned manifest")
PY
cd "$root/lab"
# Playwright has to be preinstalled and discoverable through NODE_PATH.
cp "$asset" multi_asset.wat
for suite in straight control assets memory; do
  vector=native_vector.py
  if [[ "$suite" == control ]]; then vector=native_vector_control.py; fi
  if [[ "$suite" == assets ]]; then vector=native_vector_assets.py; fi
  if [[ "$suite" == memory ]]; then vector=native_vector_memory.py; fi
  env LD_LIBRARY_PATH="$pkg/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH="$pkg/candidate/baseline:$root/engine" "$pkg/python/bin/python3.12" "$vector"
  sha256sum parity-history.json
  node run.cjs "$chromium" "$suite"
done
