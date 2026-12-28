#!/usr/bin/env bash
# Disposable Linux acceptance. Install only locally built, verified TEST wheels.
set -euo pipefail
wheel=${1:?absolute wheel path}
sha=${2:?expected SHA256}
v=${3:?new absolute virtual environment path}
test -f "$wheel" && [[ "$wheel" = /* && "$v" = /* ]] && test ! -e "$v" || exit 2
[[ "$sha" =~ ^[0-9a-f]{64}$ ]] || exit 2
printf '%s  %s\n' "$sha" "$wheel" | sha256sum -c -
python3.12 -I -m venv "$v"
p=$v/bin/python
site=$("$p" -I -c 'import sysconfig;print(sysconfig.get_path("purelib"))')
"$p" -I -m pip install --no-deps --no-index "$wheel"
"$p" -I -m pip install --only-binary=:all: --target="$v/legacy" -r "$site/sovereign_compute/prague-requirements.txt"
"$p" -I -m pip install --only-binary=:all: --require-hashes --no-compile --target="$v/sovereign-forks-v1" -r "$site/sovereign_compute/fork-requirements.txt"
test ! -e "$site/ethereum"
printf '%s\n' "$v/legacy" > "$site/prague-legacy.pth"
"$p" -I -c 'from ethereum.prague import state;from sovereign_compute import forks;print(forks.__file__)'
