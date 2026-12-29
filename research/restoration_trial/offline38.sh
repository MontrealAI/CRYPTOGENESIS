#!/bin/sh
# Private only. Run from the checkout root with absolute input paths.
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH
s=research/restoration_trial
base=$1 archive=$2 pin=$3 dest=$4
mkdir "$dest"
python "$s/bind38.py" "$archive" "$pin" "$dest/matrix.json" > "$dest/pins"
python "$s/build.py" --review38 "$base" research/r2_restoration/opening.patch "$archive" "$dest/build" "$pin" > "$dest/build.txt"
set -- "$dest"/build/*.whl
test "$#" = 1
python -m zipfile -e "$1" "$dest/site"
export PYTHONPATH="$dest/site"
python "$s/checks36.py"
python "$s/q18.py" run "$1" "$dest/history" > "$dest/run.json"
python "$s/q18.py" replay "$1" "$dest/history" > "$dest/replay.json"
python - "$dest" <<'PY'
from pathlib import Path
import json, sys
d = Path(sys.argv[1])
a = json.loads((d/"run.json").read_text())["observation"]
b = json.loads((d/"replay.json").read_text())["observation"]
if a["result"] != b:
    raise ValueError("cold replay mismatch")
print(b, len(a["refusals"]))
PY
script="$PWD/$s/crosscheck38.py"
(
    cd "$dest"
    origin=$(python -c 'import json; print(json.load(open("history/trust"))["origin"])')
    python "$script" "$origin" > crosscheck.json
)
