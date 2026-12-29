#!/bin/sh
# Private companion only. All inputs, outputs and archives stay outside Git.
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH
s="$PWD/research/restoration_trial"
archive=$1 proposal=$2 wheel=$3 dest=$4
mkdir "$dest"
dest=$(cd "$dest" && pwd)
python "$s/bind38.py" "$archive" 47258a2fc2182faea07820570e8f67e20b2a2d982a6f2f91009ec9a59d5a9ede "$dest/matrix.json" > "$dest/pins"
python - "$proposal" "$wheel" <<'PY'
import hashlib,sys
from pathlib import Path
for name,pin in zip(sys.argv[1:],("31013c49e980b29e99586d317f2ee9263d7c807fc742047a1118a7a488bb45f9",
                                 "0b0b7397d30015f102b3ff05196baa829aa8e094719d6e7a9c33c5cd34ae05c3"),strict=True):
    if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=pin:
        raise ValueError("wrong design PDF or base wheel")
PY
python -m zipfile -e "$wheel" "$dest/site"
cp "$s/aurarchy.py" "$s/aur_cases.py" "$dest/site/"
export PYTHONPATH="$dest/site:$s"
python -P "$s/test_aur_cases.py"
python -P "$s/aur_run.py" run "$wheel" "$dest/history" > "$dest/run.json"
python -P "$s/aur_run.py" replay "$wheel" "$dest/history" > "$dest/replay.json"
cd "$dest"
unset PYTHONPATH
pin=$(python -c 'import json; print(json.load(open("history/trust"))["origin"])')
python -I "$s/aur_audit.py" "$pin" > audit.json
cat audit.json
python -I "$s/aur_view.py" "$dest"
