#!/usr/bin/env bash
# Build only. No node or signer is started, and history stays outside the image.
set -euo pipefail
umask 077
if [[ $# != 1 ]]; then
    echo 'usage: bash build.sh /path/to/clean-426-checkout' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
cd -- "$1"
export GIT_NO_REPLACE_OBJECTS=1
pin=cf97c8d2372962af6139e35fb7949cb2ed088c83
tree=4ef7923c2f1865662c6d644d50616b1be79a043e
if [[ $(git rev-parse HEAD) != "$pin" || $(git rev-parse 'HEAD^{tree}') != "$tree" ||
      $(git rev-parse --show-toplevel) != "$(pwd -P)" || -n $(git status --porcelain) ]]; then
    echo "Expected a clean CRYPTOGENESIS checkout at $pin" >&2
    exit 1
fi
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
q=research/genesis_test/constitutional_testnet
kit=research/genesis_test/constitutional_experiment
unset PYTHONPATH PYTHONHOME
python3.12 -Im venv "$scratch/py"
py="$scratch/py/bin/python3"
"$py" -Im pip install --disable-pip-version-check --no-deps --only-binary=:all: \
    --require-hashes -r "$q/requirements-build.txt" >&2
"$py" -B "$q/build_installed.py" "$scratch/wheels" >&2
"$py" -IB "$kit/serve/stage.py" "$kit/newnet" "$scratch/context"
cp "$scratch"/wheels/*.whl "$scratch/context/"
cp -r "$q/compute" "$scratch/context/compute"
mkdir "$scratch/context/observer"
cp "$here/verify.py" "$here/checks.py" "$here/transition.py" "$scratch/context/observer/"
"$py" -IB - "$scratch/context/Dockerfile" <<'PY'
from pathlib import Path
import sys

recipe = Path(sys.argv[1])
original = recipe.read_text()
old = 'ENTRYPOINT ["/opt/runtime/bin/python3", "-B", "-s", "-m", "newnet.operate"]'
if original.count(old) != 1 or not original.rstrip().endswith(old):
    raise SystemExit("Unexpected TEST-Y entry point")
observer = '''COPY --chmod=0444 observer/verify.py observer/checks.py observer/transition.py /opt/experiment/
RUN --network=none python3 -B -s -m unittest -v checks
ENTRYPOINT ["/opt/runtime/bin/python3", "-B", "-s", "-m", "verify"]'''
recipe.write_text(original.replace(old, observer))
PY
DOCKER_BUILDKIT=1 docker build --platform=linux/amd64 --iidfile "$scratch/image" "$scratch/context" >&2
cat "$scratch/image"
