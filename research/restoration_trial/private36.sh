#!/bin/sh
# Run from repository root. Requires the pinned RC9 wheel, private archive and out-of-band digest.
set -eu
export PYTHONDONTWRITEBYTECODE=1
umask 077
s=research/restoration_trial
base=$1
archive=$2
pin=$3
dest=$4
mkdir "$dest"
python "$s/bind36.py" "$archive" "$pin" "$dest/matrix.json" > "$dest/target"
for mode in review forward; do
    python "$s/build.py" "--${mode}36" "$base" research/r2_restoration/opening.patch "$archive" "$dest/$mode" "$pin"
    python -m pip install --no-index --no-deps --no-compile --target "$dest/$mode/site" "$dest/$mode"/*.whl
done
PYTHONPATH="$dest/review/site:$PWD" R31_OUT="$dest/public" python "$s/trial.py" >"$dest/receipt"
PYTHONPATH="$dest/review/site" python "$s/verify.py" "$dest/public" "$dest/receipt" "$dest/target"
PYTHONPATH="$dest/forward/site:$PWD" FORWARD_OUT="$dest" python "$s/forward_trial.py" >"$dest/forward-receipt"
PYTHONPATH="$dest/forward/site" python "$s/forward_verify.py" --review36 "$dest" "$dest/forward-receipt" "$dest/target"
PYTHONPATH="$dest/review/site:$PWD" python "$s/native35.py" --review36 run "$dest/native" >"$dest/native.log"
PYTHONPATH="$dest/review/site" python "$s/native35.py" --review36 replay "$dest/native" >"$dest/replay.json"
PYTHONPATH="$dest/review/site:$PWD" python "$s/queue35.py" --review36 "$dest/queue" >"$dest/queue.json"
PYTHONPATH="$dest/review/site" python "$s/read35.py" --review36 "$dest/queue" "$dest/queue.json"
python "$s/ordering34.py" >"$dest/model.json"
PYTHONPATH="$dest/review/site:$PWD" python "$s/carry36.py" run "$dest/carry" >"$dest/carry.json"
PYTHONPATH="$dest/review/site" python "$s/carry36.py" replay "$dest/carry" >"$dest/cold.json"
PYTHONPATH="$PWD" python "$s/checks36.py" "$dest/learning" >"$dest/a24.json"
python "$s/audit36.py" "$dest" "$archive" >"$dest/installed.json"
